"""LangGraph workflow for one payment case.

validate -> screen -> [investigate loop] -> assess -> human_approval (loop) -> execute

* Reasoning loop : `investigate` calls one tool per pass and loops until the agent says DONE
                   or the step budget is used.
* Approval gate  : `human_approval` pauses the graph with interrupt() and resumes with the
                   approver's decision. High-risk payments loop back for a second approver.
"""
import operator
from datetime import datetime, timezone
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import ledger, llm, risk as riskmod, tools as toolmod
from .config import settings


class CaseState(TypedDict, total=False):
    case_id: str
    payment: dict
    risk: dict
    evidence: list
    steps: int
    investigation_done: bool
    summary: str
    approvals: list
    required_approvals: int
    status: str
    txn_id: str
    outcome_reason: str
    audit: Annotated[list, operator.add]   # every node appends events; never overwritten


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def event(node: str, message: str, actor: str = "system") -> dict:
    return {"ts": _now(), "node": node, "actor": actor, "message": message}


# ---------------------------------------------------------------- nodes
def validate(state: CaseState):
    errors = riskmod.validate_payment(state["payment"])
    if errors:
        return {"status": "REJECTED", "outcome_reason": "; ".join(errors),
                "audit": [event("validate", "Validation failed: " + "; ".join(errors))]}
    return {"status": "PROCESSING", "audit": [event("validate", "Payment details validated")]}


def screen(state: CaseState):
    r = riskmod.score(state["payment"])
    return {"risk": r, "required_approvals": r["required_approvals"],
            "audit": [event("screen", f"Risk score {r['score']}/100, level {r['level']}")]}


def investigate(state: CaseState):
    """One pass of the reasoning loop: think, pick a tool, run it, record the observation."""
    evidence = list(state.get("evidence", []))
    used = [e["tool"] for e in evidence]
    choice = llm.choose_tool(state["payment"], state["risk"], evidence, toolmod.describe(), used)
    if choice["tool"] == "DONE":
        return {"investigation_done": True,
                "audit": [event("investigate", f"Enough evidence gathered. {choice['reason']}", "ai")]}
    result = toolmod.run(choice["tool"], state["payment"])
    entry = {"step": len(evidence) + 1, "tool": choice["tool"], "thought": choice["reason"], "result": result}
    return {"evidence": evidence + [entry], "steps": state.get("steps", 0) + 1,
            "audit": [event("investigate", f"Step {entry['step']}: {choice['tool']}. {choice['reason']}", "ai")]}


def assess(state: CaseState):
    r = riskmod.apply_evidence(state["risk"], state.get("evidence", []))
    summary = llm.summarize(state["payment"], r, state.get("evidence", []))
    return {"risk": r, "required_approvals": r["required_approvals"], "summary": summary,
            "audit": [event("assess", f"Final risk {r['score']}/100 ({r['level']}). "
                                      f"{r['required_approvals']} approval(s) required", "ai")]}


def human_approval(state: CaseState):
    approvals = list(state.get("approvals", []))
    needed = state["required_approvals"]
    got = sum(1 for a in approvals if a["decision"] == "approve")

    # Execution stops here until the API resumes the graph with Command(resume=...).
    # On resume this node re-runs from the top and interrupt() returns the decision,
    # so keep side effects AFTER this line.
    decision = interrupt({"type": "approval_request", "case_id": state["case_id"],
                          "approvals_needed": needed - got, "risk_level": state["risk"]["level"]})

    who, name = decision["approver_id"], decision.get("approver_name", decision["approver_id"])
    if who == state["payment"]["requested_by"] or any(a["approver_id"] == who for a in approvals):
        return {"audit": [event("human_approval", f"Ignored decision from {name}: maker-checker or duplicate approver")]}

    entry = {"approver_id": who, "approver_name": name, "decision": decision["decision"],
             "comment": decision.get("comment", ""), "at": _now()}
    verb = "approved" if entry["decision"] == "approve" else "rejected"
    note = f" - {entry['comment']}" if entry["comment"] else ""
    return {"approvals": approvals + [entry], "audit": [event("human_approval", f"{name} {verb} the payment{note}", name)]}


def execute(state: CaseState):
    txn = ledger.post_payment(state["payment"], state["case_id"])
    how = "Auto-approved by policy (low risk)" if state["required_approvals"] == 0 else "Approved by human reviewers"
    return {"status": "PAID", "txn_id": txn["id"],
            "audit": [event("execute", f"{how}. Payment released, reference {txn['id']}")]}


def blocked(state: CaseState):
    reasons = "; ".join(r["detail"] for r in state["risk"]["reasons"] if r["points"] >= 50) or "Policy block"
    return {"status": "BLOCKED", "outcome_reason": reasons,
            "audit": [event("blocked", f"Payment blocked. {reasons}")]}


def rejected(state: CaseState):
    last = [a for a in state.get("approvals", []) if a["decision"] == "reject"][-1]
    reason = last["comment"] or "Rejected by approver"
    return {"status": "REJECTED", "outcome_reason": f"{last['approver_name']}: {reason}",
            "audit": [event("rejected", f"Payment rejected by {last['approver_name']}")]}


# ---------------------------------------------------------------- routers
def after_validate(state: CaseState) -> str:
    return "end" if state.get("status") == "REJECTED" else "screen"


def after_screen(state: CaseState) -> str:
    level = state["risk"]["level"]
    return {"BLOCKED": "blocked", "LOW": "execute"}.get(level, "investigate")


def after_investigate(state: CaseState) -> str:
    done = (state.get("investigation_done")
            or state.get("steps", 0) >= settings.max_investigation_steps
            or len(state.get("evidence", [])) >= len(toolmod.TOOLS))
    return "assess" if done else "investigate"


def after_assess(state: CaseState) -> str:
    return "blocked" if state["risk"]["level"] == "BLOCKED" else "human_approval"


def after_approval(state: CaseState) -> str:
    approvals = state.get("approvals", [])
    if any(a["decision"] == "reject" for a in approvals):
        return "rejected"
    if sum(1 for a in approvals if a["decision"] == "approve") >= state["required_approvals"]:
        return "execute"
    return "human_approval"          # four-eyes: wait for the next approver


def build_graph(checkpointer=None):
    g = StateGraph(CaseState)
    for name, fn in [("validate", validate), ("screen", screen), ("investigate", investigate), ("assess", assess),
                     ("human_approval", human_approval), ("execute", execute), ("blocked", blocked), ("rejected", rejected)]:
        g.add_node(name, fn)
    g.add_edge(START, "validate")
    g.add_conditional_edges("validate", after_validate, {"screen": "screen", "end": END})
    g.add_conditional_edges("screen", after_screen, {"blocked": "blocked", "execute": "execute", "investigate": "investigate"})
    g.add_conditional_edges("investigate", after_investigate, {"investigate": "investigate", "assess": "assess"})
    g.add_conditional_edges("assess", after_assess, {"blocked": "blocked", "human_approval": "human_approval"})
    g.add_conditional_edges("human_approval", after_approval,
                            {"human_approval": "human_approval", "execute": "execute", "rejected": "rejected"})
    for end_node in ("execute", "blocked", "rejected"):
        g.add_edge(end_node, END)
    # MemorySaver keeps state in RAM. For production use a durable checkpointer (SQLite/Postgres).
    return g.compile(checkpointer=checkpointer or MemorySaver())

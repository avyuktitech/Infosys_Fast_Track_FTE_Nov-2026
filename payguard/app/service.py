"""Case orchestration: runs the graph in background threads and builds API views."""
import threading
from datetime import datetime, timezone

from langgraph.types import Command

from . import ledger
from .config import USER_BY_ID
from .graph import build_graph, event


class CaseService:
    def __init__(self):
        self.graph = build_graph()
        self.cases: dict = {}
        self._lock = threading.Lock()
        self._seq = 1000

    # ------------------------------------------------------------ commands
    def create_case(self, payment: dict, requested_by: str) -> str:
        user = USER_BY_ID.get(requested_by)
        if not user:
            raise ValueError("Unknown user")
        with self._lock:
            self._seq += 1
            case_id = f"PAY-{self._seq}"
        pay = {**payment, "currency": payment.get("currency", "INR").upper(),
               "requested_by": user["id"], "requested_by_name": user["name"]}
        self.cases[case_id] = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "requested_by": user["id"], "busy": True, "error": None, "payment": pay}
        initial = {"case_id": case_id, "payment": pay, "evidence": [], "steps": 0, "approvals": [],
                   "status": "PROCESSING",
                   "audit": [event("intake", f"Payment requested by {user['name']}", user["name"])]}
        self._spawn(case_id, initial)
        return case_id

    def decide(self, case_id: str, approver_id: str, decision: str, comment: str) -> None:
        meta = self.cases.get(case_id)
        if not meta:
            raise LookupError("Case not found")
        approver = USER_BY_ID.get(approver_id)
        if not approver or not approver["can_approve"]:
            raise PermissionError("This user is not allowed to approve payments")
        view = self.view(case_id, detail=True)
        if view["status"] != "AWAITING_APPROVAL" or meta["busy"]:
            raise RuntimeError("Case is not waiting for approval")
        if approver_id == meta["requested_by"]:
            raise PermissionError("Maker-checker: you cannot approve your own request")
        if any(a["approver_id"] == approver_id for a in view["approvals"]):
            raise PermissionError("You have already reviewed this case")
        meta["busy"] = True
        resume = Command(resume={"approver_id": approver_id, "approver_name": approver["name"],
                                 "decision": decision, "comment": comment.strip()})
        self._spawn(case_id, resume)

    def reset(self) -> None:
        self.cases.clear()
        self.graph = build_graph()
        ledger.reset()

    # ------------------------------------------------------------ internals
    def _spawn(self, case_id: str, graph_input) -> None:
        threading.Thread(target=self._run, args=(case_id, graph_input), daemon=True).start()

    def _run(self, case_id: str, graph_input) -> None:
        meta = self.cases[case_id]
        cfg = {"configurable": {"thread_id": case_id}}
        try:
            for _ in self.graph.stream(graph_input, cfg, stream_mode="updates"):
                pass                     # state (including the audit trail) is read from the checkpoint
        except Exception as exc:         # surface unexpected failures in the UI instead of hanging
            meta["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            meta["busy"] = False

    # ------------------------------------------------------------ queries
    def view(self, case_id: str, detail: bool = False) -> dict:
        meta = self.cases[case_id]
        snap = self.graph.get_state({"configurable": {"thread_id": case_id}})
        v = snap.values or {}
        if meta["error"]:
            status = "ERROR"
        elif meta["busy"]:
            status = "PROCESSING"
        elif snap.next:
            status = "AWAITING_APPROVAL"
        else:
            status = v.get("status", "PROCESSING")
        out = {"id": case_id, "created_at": meta["created_at"], "status": status, "payment": meta["payment"],
               "risk": v.get("risk"), "required_approvals": v.get("required_approvals", 0),
               "approvals": v.get("approvals", []), "txn_id": v.get("txn_id"),
               "outcome_reason": v.get("outcome_reason"), "error": meta["error"]}
        if detail:
            out.update({"evidence": v.get("evidence", []), "summary": v.get("summary"), "audit": v.get("audit", [])})
        return out

    def list(self) -> list:
        ids = sorted(self.cases, key=lambda c: self.cases[c]["created_at"] + c, reverse=True)
        return [self.view(c) for c in ids]

    def stats(self) -> dict:
        rows = self.list()
        paid = [r for r in rows if r["status"] == "PAID"]
        return {"total": len(rows),
                "awaiting": sum(r["status"] == "AWAITING_APPROVAL" for r in rows),
                "paid_count": len(paid),
                "paid_inr": round(sum(r["payment"]["amount"] * ledger.FX[r["payment"]["currency"]] for r in paid)),
                "stopped": sum(r["status"] in ("BLOCKED", "REJECTED") for r in rows)}

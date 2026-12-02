# PayGuard: AI payment approvals with LangGraph and FastAPI

A mini project for **Day 7: Human-in-the-Loop and Reasoning Loops** (Module 3, Topics 3.5 and 3.6, Lab 3 Part 3).

A user types a payment instruction in plain English. An AI workflow scores the risk, investigates suspicious
payments with tools, and pauses for a human approval before any money moves. Everything is shown in a
professional web console.

## What it demonstrates

| Day 7 topic | Where in the code |
|---|---|
| 3.5 Interruptions and approvals | `human_approval` node uses `interrupt()`; the API resumes it with `Command(resume=...)` |
| Approval gates | Risk level sets the approvals needed: LOW 0, MEDIUM 1, HIGH 2 (four-eyes) |
| Maker-checker | The requester cannot approve their own payment; one approver cannot approve twice |
| 3.6 Reasoning loop | `investigate` node loops: think, pick a tool, observe, repeat, with a step budget |
| 3.6 Task decomposition | `planner.py` splits one instruction into separate cases; each case runs a multi-step graph |
| Multi-agent, end to end | Planner, investigator and briefing writer (LLM) plus rule engine plus humans |
| Audit trail | Every node appends to a state list with a reducer, shown in the UI |

## Workflow

```mermaid
flowchart LR
  A[validate] --> B[screen]
  B -- LOW --> G[execute]
  B -- BLOCKED --> X[blocked]
  B -- MEDIUM/HIGH --> C[investigate]
  C -- next tool --> C
  C -- DONE or budget used --> D[assess]
  D -- BLOCKED --> X
  D --> E[human_approval]
  E -- need more approvers --> E
  E -- approved enough --> G
  E -- rejected --> R[rejected]
```

The LLM never decides money movement. Risk scoring and approval counts are deterministic rules in `risk.py`.
The LLM chooses which investigation tool to run next, writes the briefing, and parses free-text instructions.
If Azure OpenAI is not configured, or a call fails, rule-based fallbacks keep everything working.

## Run it

Use Python 3.11 or 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then fill in your Azure OpenAI values (or set PAYGUARD_OFFLINE=1)
uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000. API docs are at http://127.0.0.1:8000/docs.
Do not use `--reload` during the demo: cases live in memory and a reload would clear them.

## Demo script (about 10 minutes)

Use the example buttons in the console.

1. **Low risk, auto-paid.** Known vendor, ₹45,000. Goes straight to payment, no human needed.
2. **High risk, two approvers.** Globex ₹750,000. The AI investigation finds the invoice expects ₹700,000, so risk rises to HIGH.
   Switch user to Asha, approve. The case stays "awaiting approval" for a second person. Switch to Rahul, approve. Payment is released.
   Try approving as the requester to show the maker-checker block.
3. **Medium risk.** Initech $12,000, one approver. Reject it with a comment and show the audit trail.
4. **Blocked after investigation.** "Crimson Holding Co" is not on the list exactly. The fuzzy sanctions tool catches it and blocks the payment.
5. **Multi-payment instruction.** One sentence becomes two cases.

## Layout

```
app/config.py    settings, demo users, limits
app/ledger.py    demo vendors, invoices, sanctions list, posted payments
app/risk.py      rule engine (scores, levels, approvals needed)
app/tools.py     investigation tools used by the reasoning loop
app/llm.py       Azure OpenAI helper with offline fallbacks
app/planner.py   instruction to payments (task decomposition)
app/graph.py     the LangGraph workflow
app/service.py   runs graphs in background threads, builds API views
app/main.py      FastAPI routes
static/index.html  the web console
tests/           rule tests and end-to-end flow tests
```

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/instructions` | Free-text instruction, creates one case per payment |
| POST | `/api/cases` | Create one case from structured fields |
| GET | `/api/cases` | List cases and KPIs |
| GET | `/api/cases/{id}` | Case detail: risk, evidence, audit trail |
| POST | `/api/cases/{id}/decision` | Approve or reject, resumes the paused graph |
| POST | `/api/reset` | Clear demo data |

## Tests

```powershell
pytest -q
```

`tests/test_flow.py` runs the full graph offline: auto-pay, two-approver flow, maker-checker, rejection and fuzzy sanctions block.

## Before this goes near real money

This is a teaching project. For production you would add:

- Real authentication and roles (the console has a demo user switcher only)
- A durable checkpointer (SQLite or Postgres) instead of `MemorySaver`, and a database for cases and the ledger
- Idempotency keys so a payment cannot be released twice
- Approval timeouts and escalation, and notifications to approvers
- Tamper-proof audit storage and real sanctions screening

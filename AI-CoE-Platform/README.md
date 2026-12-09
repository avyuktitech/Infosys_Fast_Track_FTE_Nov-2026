# AI Center of Excellence Platform

A teaching and demo project for **Module 6: Create AI Center of Excellence (CoE)**.
PowerShell drives the live demo in the VS Code terminal. Python provides a stdlib-only
engine, REST API and live dashboard. Both read and write the same JSON data.

| Topic | What the demo shows |
|---|---|
| 6.1 CoE structures and steering committee | 12 people, roles, scores, steering seats, RACI, add people live |
| 6.2 Project intake, feasibility and ROI | 8 sample projects, weighted feasibility score, value-vs-feasibility quadrant, ROI, payback, decision |
| 6.3 Chargebacks and token budgets | Token budget formula, 60 days of simulated usage, 50/80/100% alerts, team chargeback |
| 6.4 Risk, legal and ethics reviews | Risk tiers, review depth, 4-function sign-offs, risk checklist |

## Quick start (VS Code)

1. Open this folder in VS Code (install the **PowerShell** and **Python** extensions).
2. Open a terminal (Ctrl+`) and run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\Run-Demo.ps1            # interactive menu
.\Run-Demo.ps1 -All -Pause   # full classroom flow, Enter between sections
```

Or press **Ctrl+Shift+B** to run the default build task (full demo).
Other tasks are under **Terminal > Run Task > CoE: ...** (tests, API, reset).

Python 3.9+ is optional for the PowerShell demo, but needed for the API (section 7) and for
regenerating usage data. No `pip install` is required.

## Project layout

```
AI-CoE-Platform/
  Run-Demo.ps1               menu / -All / -Section N launcher
  config/coe-config.json     weights, thresholds, model prices, alert levels
  data/
    members.json             12 people (roles, skills, ratings, steering flag)
    projects.json            8 projects (ratings, costs, token profile, status)
    usage.csv                simulated daily token usage per project
    seed/                    pristine copies used by Reset-CoEData.ps1
  modules/
    CoE.Common.psm1          paths, JSON IO, console helpers, rounding
    CoE.People.psm1          members, roles, steering, RACI
    CoE.Intake.psm1          scoring, quadrant, ROI, decisions, add project
    CoE.Chargeback.psm1      token budgets, alerts, team chargeback
    CoE.Governance.psm1      risk tiers, reviews, checklist
    CoE.Report.psm1          HTML dashboard + CSV exports
    CoE.Api.psm1             starts the Python API and calls it
  python/
    cli.py                   seed | score | budget | reviews | report | add-member | serve
    coe/                     scoring, usage, budget, governance, charts, report, server
  scripts/                   Reset-CoEData.ps1, Invoke-ApiDemo.ps1
  tests/                     Run-Tests.ps1 (PowerShell) and py/ (unittest)
  output/                    generated dashboards and CSVs
```

## How scoring works

```
score = ( value x 0.30 + data_readiness x 0.25
        + (6 - complexity) x 0.15 + (6 - risk) x 0.15 + (6 - effort) x 0.15 ) x 20

feasibility = (data_readiness + (6 - complexity) + (6 - effort)) / 3
quadrant    : value and feasibility both >= 3.5 -> Quick Win; only value -> Strategic Bet;
              only feasibility -> Fill-in; neither -> Deprioritize
risk tier   : risk 4-5 High, 3 Medium, 1-2 Low
decision    : >= 70 Approve (High risk: with conditions) | 55-69 Approve with conditions
              | < 55 Reject | High risk and < 70 -> Defer
ROI (Y1)    = (benefit - (build + run)) / (build + run)
payback     = build / ((benefit - run) / 12)
```

Token budget per month = `requests/day x tokens/request x 30 x (1 + 25% buffer) x blended price`,
with blended price = 70% input + 30% output price of the project's model tier.
All numbers live in `config/coe-config.json`; prices are illustrative.

## Python CLI

```bash
python python/cli.py seed              # regenerate usage.csv (60 days ending today)
python python/cli.py score             # feasibility / ROI table
python python/cli.py budget            # chargeback with alerts
python python/cli.py reviews           # sign-offs
python python/cli.py report --open     # static HTML dashboard
python python/cli.py add-member --name "Asha Rao" --role "ML Engineer" --skills "Python,Evals"
python python/cli.py serve --port 8080 # REST API + live dashboard at /
```

REST endpoints: `GET /health`, `GET|POST /api/members`, `GET|POST /api/projects`,
`GET /api/budget`, `GET /api/reviews`.

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/budget
Invoke-RestMethod http://127.0.0.1:8080/api/members -Method Post -ContentType application/json `
  -Body '{"name":"Asha Rao","role":"ML Engineer","skills":["Python"]}'
```

## Tests

```powershell
.\tests\Run-Tests.ps1                       # PowerShell modules + parity with Python
python -m unittest discover -s tests/py -v  # Python engine and API
```

Tests run against a temporary copy of the data (`COE_ROOT`), so your sample data is not changed.

## Suggested 60-minute teaching flow

1. `Run-Demo.ps1 -Section 1`: structure, roles, RACI (15 min)
2. Section 2: add yourself to the CoE live
3. Section 3: walk the feasibility matrix; submit a new project; discuss the quadrant
4. Section 4: the budget formula, then the alert table (Code Review Assistant is in breach on purpose)
5. Section 5: why Contract Review Copilot is deferred and what each reviewer asks for
6. Sections 6 and 7: dashboard and the Python API

All people, projects and costs are fictional sample data for training.

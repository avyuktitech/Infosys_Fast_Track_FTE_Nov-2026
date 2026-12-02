"""FastAPI entry point.  Run:  uvicorn app.main:app --port 8000"""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ledger, llm, planner
from .config import USERS, settings
from .service import CaseService

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI(title="PayGuard", description="AI payment operations with human approval (LangGraph)", version="1.0.0")
service = CaseService()


class PaymentIn(BaseModel):
    beneficiary: str = Field(min_length=1)
    amount: float = Field(gt=0)
    currency: Literal["INR", "USD", "EUR"] = "INR"
    purpose: str = ""
    reference: str = ""
    country: str = "IN"
    requested_by: str


class InstructionIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    requested_by: str


class DecisionIn(BaseModel):
    approver_id: str
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=500)


@app.get("/api/config")
def get_config():
    return {"mode": llm.mode(), "users": USERS, "max_investigation_steps": settings.max_investigation_steps,
            "daily_limit_inr": settings.daily_limit_inr}


@app.post("/api/instructions", status_code=202)
def submit_instruction(body: InstructionIn):
    plan = planner.plan_instruction(body.text)
    if not plan["payments"]:
        raise HTTPException(422, "Could not find any payment in that instruction. Try: Pay 45,000 INR to Acme Supplies for INV-1021")
    try:
        ids = [service.create_case(p, body.requested_by) for p in plan["payments"]]
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"case_ids": ids, "method": plan["method"]}


@app.post("/api/cases", status_code=202)
def create_case(body: PaymentIn):
    data = body.model_dump()
    requested_by = data.pop("requested_by")
    try:
        return {"case_id": service.create_case(data, requested_by)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/cases")
def list_cases():
    return {"cases": service.list(), "stats": service.stats()}


@app.get("/api/cases/{case_id}")
def get_case(case_id: str):
    if case_id not in service.cases:
        raise HTTPException(404, "Case not found")
    return service.view(case_id, detail=True)


@app.post("/api/cases/{case_id}/decision", status_code=202)
def decide(case_id: str, body: DecisionIn):
    try:
        service.decide(case_id, body.approver_id, body.decision, body.comment)
    except LookupError as exc:
        raise HTTPException(404, str(exc))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    return {"ok": True}


@app.get("/api/transactions")
def transactions():
    return {"transactions": ledger.recent_transactions()}


@app.post("/api/reset")
def reset():
    service.reset()
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")

"""Deterministic token-usage simulator and CSV reader."""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from .common import data_path, load_config, load_projects

FIELDS = ["date", "team", "project_id", "project", "model",
          "requests", "input_tokens", "output_tokens", "cost"]


def simulate(end: date | None = None, days: int = 60, seed: int = 42,
             out: Path | None = None) -> Path:
    """Write days of per-project usage ending on `end` (default today)."""
    cfg = load_config()
    projects = load_projects()
    end = end or date.today()
    out = Path(out) if out else data_path("usage.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    share = cfg["input_share"]
    rows = []
    for offset in range(days - 1, -1, -1):
        d = end - timedelta(days=offset)
        weekday_factor = 1.0 if d.weekday() < 5 else 0.35
        for p in projects:
            if p["status"] not in cfg["usage_statuses"]:
                continue
            price = cfg["models"][p["model"]]
            requests = int(p["requests_per_day"] * p.get("usage_bias", 1.0)
                           * weekday_factor * rng.uniform(0.85, 1.15))
            tokens_each = p["tokens_per_request"] * rng.uniform(0.9, 1.1)
            tin = int(requests * tokens_each * share)
            tout = int(requests * tokens_each * (1 - share))
            cost = tin / 1e6 * price["price_per_1m_input"] + tout / 1e6 * price["price_per_1m_output"]
            rows.append({
                "date": d.isoformat(), "team": p["team"], "project_id": p["id"],
                "project": p["name"], "model": p["model"], "requests": requests,
                "input_tokens": tin, "output_tokens": tout, "cost": round(cost, 2),
            })
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return out


def read_usage(path: Path | None = None) -> list[dict]:
    path = Path(path) if path else data_path("usage.csv")
    if not path.exists():
        return []
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r["requests"] = int(r["requests"])
            r["input_tokens"] = int(r["input_tokens"])
            r["output_tokens"] = int(r["output_tokens"])
            r["cost"] = float(r["cost"])
            rows.append(r)
    return rows

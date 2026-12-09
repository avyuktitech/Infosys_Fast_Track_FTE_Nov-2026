"""Shared helpers: paths, JSON IO, rounding, formatting."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[2]

PALETTE = [
    "#2563eb", "#7c3aed", "#db2777", "#ea580c", "#059669",
    "#0891b2", "#ca8a04", "#4f46e5", "#be123c", "#0d9488",
]


def root() -> Path:
    """Project root. Override with the COE_ROOT environment variable (used by tests)."""
    return Path(os.environ.get("COE_ROOT") or DEFAULT_ROOT)


def data_path(name: str) -> Path:
    return root() / "data" / name


def output_dir() -> Path:
    p = root() / "output"
    p.mkdir(parents=True, exist_ok=True)
    return p


def load_json(path: Path):
    # utf-8-sig so files saved by Windows PowerShell 5.1 (BOM) load fine
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_config() -> dict:
    return load_json(root() / "config" / "coe-config.json")


def load_members() -> list[dict]:
    return load_json(data_path("members.json"))


def save_members(members: list[dict]) -> None:
    save_json(data_path("members.json"), members)


def load_projects() -> list[dict]:
    return load_json(data_path("projects.json"))


def save_projects(projects: list[dict]) -> None:
    save_json(data_path("projects.json"), projects)


def round_half_up(x: float) -> int:
    """Round half away from zero (matches the PowerShell side)."""
    return int(math.floor(x + 0.5))


def money(n: float) -> str:
    return f"{n:,.0f}"


def initials(name: str) -> str:
    parts = [p for p in name.split() if p]
    return "".join(p[0].upper() for p in parts[:2])


def member_color(member_id: int) -> str:
    return PALETTE[(int(member_id) - 1) % len(PALETTE)]


def member_score(m: dict) -> int:
    return round_half_up((m["expertise"] + m["delivery"] + m["collaboration"]) / 3 * 20)

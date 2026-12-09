"""Dependency-free inline SVG: avatars, bar chart, line chart, value-vs-feasibility 2x2."""
from __future__ import annotations

from html import escape

from .common import initials, member_color

FONT = "Segoe UI,Arial,sans-serif"


def avatar_svg(member: dict, size: int = 72) -> str:
    color = member_color(member["id"])
    cid = f"av{member['id']}"
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 72 72" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="{escape(member["name"])}">'
        f'<defs><clipPath id="{cid}"><circle cx="36" cy="36" r="36"/></clipPath></defs>'
        f'<circle cx="36" cy="36" r="36" fill="{color}"/>'
        f'<g clip-path="url(#{cid})"><circle cx="36" cy="28" r="12" fill="#fff" fill-opacity=".9"/>'
        f'<ellipse cx="36" cy="68" rx="24" ry="22" fill="#fff" fill-opacity=".9"/></g>'
        f'<rect x="38" y="48" width="34" height="22" rx="11" fill="#111827" fill-opacity=".85"/>'
        f'<text x="55" y="63" font-family="{FONT}" font-size="13" font-weight="700" fill="#fff" '
        f'text-anchor="middle">{escape(initials(member["name"]))}</text></svg>'
    )


def bar_svg(items: list[tuple[str, float, str]], width: int = 560, row_h: int = 28,
            max_value: float | None = None, value_fmt=lambda v: f"{v:,.0f}") -> str:
    """Horizontal bars. items = (label, value, colour)."""
    if not items:
        return ""
    mx = max_value or max(v for _, v, _ in items) or 1
    label_w, pad = 170, 70
    h = row_h * len(items) + 10
    bar_w = width - label_w - pad
    parts = [f'<svg viewBox="0 0 {width} {h}" xmlns="http://www.w3.org/2000/svg" class="chart">']
    for i, (label, value, color) in enumerate(items):
        y = 5 + i * row_h
        w = max(2, bar_w * value / mx)
        parts.append(
            f'<text x="0" y="{y + 17}" font-size="12" fill="currentColor" font-family="{FONT}">{escape(label)}</text>'
            f'<rect x="{label_w}" y="{y + 4}" width="{w:.1f}" height="{row_h - 10}" rx="4" fill="{color}"/>'
            f'<text x="{label_w + w + 6:.1f}" y="{y + 17}" font-size="12" fill="currentColor" font-family="{FONT}">{value_fmt(value)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def line_svg(points: list[tuple[str, float]], width: int = 560, height: int = 220,
             color: str = "#2563eb") -> str:
    if len(points) < 2:
        return ""
    left, right, top, bottom = 56, 16, 16, 30
    mx = max(v for _, v in points) or 1
    n = len(points)
    xs = [left + (width - left - right) * i / (n - 1) for i in range(n)]
    ys = [top + (height - top - bottom) * (1 - v / mx) for _, v in points]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{left},{height - bottom} {path} {xs[-1]:.1f},{height - bottom}"
    grid = "".join(
        f'<line x1="{left}" x2="{width - right}" y1="{top + (height - top - bottom) * g:.1f}" '
        f'y2="{top + (height - top - bottom) * g:.1f}" stroke="#cbd5e1" stroke-opacity=".5"/>'
        for g in (0, 0.5, 1)
    )
    return (
        f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" class="chart">{grid}'
        f'<polygon points="{area}" fill="{color}" fill-opacity=".15"/>'
        f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'
        f'<text x="{left - 6}" y="{top + 4}" font-size="11" text-anchor="end" fill="currentColor" font-family="{FONT}">{mx:,.0f}</text>'
        f'<text x="{left - 6}" y="{height - bottom + 4}" font-size="11" text-anchor="end" fill="currentColor" font-family="{FONT}">0</text>'
        f'<text x="{left}" y="{height - 8}" font-size="11" fill="currentColor" font-family="{FONT}">{escape(points[0][0])}</text>'
        f'<text x="{width - right}" y="{height - 8}" font-size="11" text-anchor="end" fill="currentColor" font-family="{FONT}">{escape(points[-1][0])}</text>'
        f"</svg>"
    )


def quadrant_svg(projects: list[dict], threshold: float = 3.5) -> str:
    x0, y0, w, h = 50, 40, 420, 270
    qx = x0 + (threshold - 1) / 4 * w
    qy = y0 + h - (threshold - 1) / 4 * h
    risk_color = {"High": "#dc2626", "Medium": "#d97706", "Low": "#059669"}
    dots = []
    for p in projects:
        cx = x0 + (p["feasibility"] - 1) / 4 * w
        cy = y0 + h - (p["value"] - 1) / 4 * h
        dots.append(
            f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="10" fill="{risk_color[p["risk_tier"]]}" fill-opacity=".85" stroke="#fff" stroke-width="2"/>'
            f'<text x="{cx + 14:.0f}" y="{cy + 4:.0f}" font-size="11" fill="#111827" font-family="{FONT}">{escape(p["name"])}</text>'
        )
    return (
        f'<svg viewBox="0 0 640 360" xmlns="http://www.w3.org/2000/svg" class="chart">'
        f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#f8fafc" stroke="#cbd5e1"/>'
        f'<rect x="{qx:.0f}" y="{y0}" width="{x0 + w - qx:.0f}" height="{qy - y0:.0f}" fill="#dcfce7"/>'
        f'<rect x="{x0}" y="{y0}" width="{qx - x0:.0f}" height="{qy - y0:.0f}" fill="#fef9c3"/>'
        f'<rect x="{qx:.0f}" y="{qy:.0f}" width="{x0 + w - qx:.0f}" height="{y0 + h - qy:.0f}" fill="#dbeafe"/>'
        f'<rect x="{x0}" y="{qy:.0f}" width="{qx - x0:.0f}" height="{y0 + h - qy:.0f}" fill="#f1f5f9"/>'
        f'<text x="{qx + 8:.0f}" y="58" font-size="12" font-weight="700" fill="#166534" font-family="{FONT}">QUICK WIN</text>'
        f'<text x="58" y="58" font-size="12" font-weight="700" fill="#854d0e" font-family="{FONT}">STRATEGIC BET</text>'
        f'<text x="{qx + 8:.0f}" y="{qy + 18:.0f}" font-size="12" font-weight="700" fill="#1e40af" font-family="{FONT}">FILL-IN</text>'
        f'<text x="58" y="{qy + 18:.0f}" font-size="12" font-weight="700" fill="#475569" font-family="{FONT}">DEPRIORITIZE</text>'
        + "".join(dots)
        + f'<text x="260" y="345" font-size="12" fill="#334155" font-family="{FONT}">Feasibility (low to high)</text>'
        f'<text x="14" y="190" font-size="12" fill="#334155" font-family="{FONT}" transform="rotate(-90 14 190)">Business value</text>'
        f"</svg>"
    )

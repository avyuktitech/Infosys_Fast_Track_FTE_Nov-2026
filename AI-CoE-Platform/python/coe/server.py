"""Tiny stdlib REST API + live dashboard.

GET  /              live HTML dashboard
GET  /health        liveness probe
GET  /api/members   list members (with score)
POST /api/members   add a member  {"name","role","dept","skills":[],"steering":false,...}
GET  /api/projects  scored projects
POST /api/projects  submit a project through intake (returns the scored project)
GET  /api/budget    30-day budget / chargeback report
GET  /api/reviews   review sign-offs per project
"""
from __future__ import annotations

import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import budget, governance, report, scoring, usage
from .common import (load_config, load_members, load_projects, member_score,
                     save_members, save_projects)


class Handler(BaseHTTPRequestHandler):
    server_version = "CoE/1.0"

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    # ---- helpers ----
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, indent=2).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8-sig") or "{}")

    # ---- routes ----
    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0].rstrip("/") or "/"
        try:
            cfg = load_config()
            if path == "/":
                self._send(200, report.build_html().encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/health":
                self._json(200, {"status": "ok", "date": date.today().isoformat()})
            elif path == "/api/members":
                self._json(200, [dict(m, score=member_score(m)) for m in load_members()])
            elif path == "/api/projects":
                self._json(200, scoring.enrich_all(load_projects(), cfg))
            elif path == "/api/budget":
                projects = scoring.enrich_all(load_projects(), cfg)
                self._json(200, budget.build_report(cfg, projects, usage.read_usage()))
            elif path == "/api/reviews":
                projects = scoring.enrich_all(load_projects(), cfg)
                out = []
                for p in projects:
                    reviews = governance.build_reviews(p)
                    out.append({"project": p["name"], "risk_tier": p["risk_tier"],
                                "depth": governance.REVIEW_DEPTH[p["risk_tier"]],
                                "sign_off": governance.sign_off_status(reviews), "reviews": reviews})
                self._json(200, out)
            else:
                self._json(404, {"error": "not found"})
        except Exception as exc:  # pragma: no cover
            self._json(500, {"error": str(exc)})

    def do_POST(self):  # noqa: N802
        path = self.path.split("?")[0].rstrip("/")
        try:
            data = self._body()
            if path == "/api/members":
                members = load_members()
                member = {
                    "id": max((m["id"] for m in members), default=0) + 1,
                    "name": str(data.get("name", "")).strip(), "role": str(data.get("role", "")).strip(),
                    "dept": data.get("dept", "AI CoE"), "skills": list(data.get("skills", [])),
                    "steering": bool(data.get("steering", False)),
                    "expertise": data.get("expertise", 4), "delivery": data.get("delivery", 4),
                    "collaboration": data.get("collaboration", 4), "joined": date.today().isoformat(),
                }
                scoring.validate_member(member)
                if any(m["name"].lower() == member["name"].lower() for m in members):
                    return self._json(409, {"error": f"{member['name']} already exists"})
                members.append(member)
                save_members(members)
                self._json(201, dict(member, score=member_score(member)))
            elif path == "/api/projects":
                projects = load_projects()
                n = max((int(p["id"].split("-")[1]) for p in projects), default=0) + 1
                project = {"id": f"P-{n:03d}", "status": "Intake", "model": "small", "usage_bias": 1.0, **data}
                project["id"] = f"P-{n:03d}"
                scoring.validate_project(project)
                projects.append(project)
                save_projects(projects)
                self._json(201, scoring.enrich(project, load_config()))
            else:
                self._json(404, {"error": "not found"})
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})
        except Exception as exc:  # pragma: no cover
            self._json(500, {"error": str(exc)})


def make_server(host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def serve(host: str = "127.0.0.1", port: int = 8080) -> None:
    srv = make_server(host, port)
    print(f"AI CoE API + dashboard on http://{host}:{port}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        srv.server_close()

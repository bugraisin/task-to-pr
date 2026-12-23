"""Local task console or optional read-only timeline."""

import argparse
import json
import re
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PAGE = Path(__file__).parent / "web" / "index.html"
KEY = re.compile(r"[A-Z][A-Z0-9_]*-[1-9][0-9]{0,11}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
STAGES = {
    "INTAKE": "analyst",
    "ROUTING": "planner",
    "PLANNED": "planner",
    "QUESTIONS": "analyst",
    "PREPARING": "engineer",
    "EDITING": "engineer",
    "PATCHED": "engineer",
    "TESTING": "verifier",
    "FAILED": "verifier",
    "BLOCKED": "reviewer",
    "REVIEWED": "author",
    "COMMITTING": "author",
    "COMMITTED": "author",
    "PUBLISHING": "author",
    "AWAITING_HUMAN_REVIEW": "author",
    "STOPPED": "",
    "ERROR": "",
}
ROLES = ("analyst", "planner", "engineer", "verifier", "reviewer", "author")
WAITING = (
    "PLANNED",
    "QUESTIONS",
    "PATCHED",
    "FAILED",
    "BLOCKED",
    "REVIEWED",
    "COMMITTED",
    "AWAITING_HUMAN_REVIEW",
    "STOPPED",
    "ERROR",
)


def emit(folder, stage, repos=(), attempt=0, repo=None, role=None):
    event = dict(
        at=datetime.now(timezone.utc).isoformat(),
        stage=stage,
        role=role or STAGES.get(stage, ""),
        repos=list(repos),
        repo=repo,
        attempt=attempt,
    )
    try:
        with (folder / "office.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(event, ensure_ascii=True) + "\n")
    except OSError:
        pass


def clean_event(event):
    stage = event.get("stage")
    if not isinstance(stage, str) or stage not in (*STAGES, "AGENT"):
        return None
    role = event.get("role", STAGES.get(stage, ""))
    repo = event.get("repo")
    return dict(
        at=datetime.fromisoformat(event["at"]).isoformat(),
        stage=stage,
        role=role if role in ROLES else "",
        repo=repo if isinstance(repo, str) and NAME.fullmatch(repo) else None,
        repos=[v for v in event.get("repos", []) if isinstance(v, str) and NAME.fullmatch(v)][
            :64
        ],
        attempt=int(event.get("attempt", 0)),
    )


def timeline(folder):
    path = folder / "office.jsonl"
    events = []
    if path.is_file() and not path.is_symlink():
        with path.open(encoding="utf8") as f:
            for line in deque(f, maxlen=300):
                try:
                    row = clean_event(json.loads(line))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if row:
                    events.append(row)
    else:
        state = folder / "state.json"
        if not state.is_file() or state.is_symlink():
            return []
        s = json.loads(state.read_text(encoding="utf8"))
        for item in s.get("events", [])[-300:]:
            row = clean_event(
                {"stage": item["stage"], "at": item["at"], "repos": list(s.get("routing", {}))}
            )
            if row:
                events.append(row)
    return events


def tasks(base):
    rows = []
    if not base.is_dir():
        return rows
    for folder in base.iterdir():
        if not KEY.fullmatch(folder.name) or folder.is_symlink() or not folder.is_dir():
            continue
        try:
            events = timeline(folder)
            if events:
                latest = events[-1]
                rows.append(
                    dict(
                        key=folder.name,
                        events=events,
                        active=(folder / "run.lock").is_file()
                        and latest["stage"] not in WAITING,
                    )
                )
        except (OSError, TypeError, ValueError, KeyError, AttributeError):
            continue
    return sorted(rows, key=lambda t: t["events"][-1]["at"], reverse=True)[:100]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") not in {
            f"{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")
        }:
            self.send_error(403)
            return
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            body = PAGE.read_bytes()
            content = "text/html"
        elif path == "/api/tasks":
            body = json.dumps(tasks(self.server.base)).encode()
            content = "application/json"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; connect-src 'self'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, default=Path("repos.local.json"))
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--watch", action="store_true", help="Read-only observer")
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    if not a.watch:
        from .panel import serve

        return serve(a.config.resolve(), a.port, not a.no_browser)
    with ThreadingHTTPServer(("127.0.0.1", a.port), Handler) as server:
        server.base = a.config.resolve().parent / ".local/tasks"
        print(f"http://127.0.0.1:{server.server_port}  ·  {server.base}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

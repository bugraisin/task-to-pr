"""Single-operator work queue. Every submission authorizes one bound transition."""

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

from . import services
from .catalog import inventory, load, route
from .engine import Run
from .office import KEY, timeline
from .services import check, key_ok
from .workspace import digest, write


def human_error(exc):
    if isinstance(exc, KeyError):
        return "Eksik ayar veya alan: " + str(exc)[:64]
    if type(exc) is ValueError and not any(
        v in str(exc).lower()
        for v in ("http://", "https://", "bearer", "ssh://", "password", "token=")
    ):
        return str(exc)[:260]
    return type(exc).__name__ + " · Envanter, bağlantı ve çalışma dizinini kontrol et."


def revision(state):
    return digest(state)


def suite_summary(state):
    return {
        n: {k: v["code"] for k, v in results.items()}
        for n, results in state.get("results", {}).items()
    }


class Board:
    def __init__(self, config):
        self.path = Path(config).resolve()
        self.base = self.path.parent / ".local/tasks"
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="office")
        self.jobs = {}
        self.errors = {}
        self.catalog = load(self.path)
        self.fingerprint = digest(self.catalog.model_dump())
        self.inv = inventory(self.catalog)
        self.cards = {}
        if self.base.is_dir():
            for p in self.base.iterdir():
                if KEY.fullmatch(p.name) and p.is_dir() and not p.is_symlink():
                    try:
                        if (p / "card.json").is_file():
                            self.cards[p.name] = json.loads(
                                (p / "card.json").read_text(encoding="utf8")
                            )
                        elif (p / "state.json").is_file():
                            run = self.run(p.name)
                            if "issue" in run.state:
                                self.cards[p.name] = self.card(run.state["issue"])
                    except (OSError, ValueError, KeyError):
                        continue

    def run(self, key):
        key_ok(key)
        folder = self.base / key
        check(
            not folder.is_symlink() and folder.resolve().parent == self.base.resolve(),
            "Invalid task directory",
        )
        return Run(self.catalog, self.base, key)

    def card(self, issue):
        try:
            suggestions = route(issue, self.catalog, self.inv)
        except ValueError:
            suggestions = {}
        return {"issue": issue, "suggestions": suggestions}

    def search(self, start=0):
        if self.catalog.synthetic:
            return {"items": [self.run("DEMO-42").issue()], "more": False}
        check(type(start) is int and 0 <= start <= 2000, "Invalid offset")
        q = urlencode(
            {
                "jql": "assignee = currentUser() AND resolution = Unresolved ORDER BY updated DESC",
                "startAt": start,
                "maxResults": 40,
                "fields": "summary,status",
            }
        )
        page = services.api("JIRA", "/rest/api/2/search?" + q)
        items = [
            {
                "key": key_ok(row["key"]),
                "summary": row["fields"]["summary"],
                "status": (row["fields"].get("status") or {}).get("name", ""),
            }
            for row in page["issues"]
        ]
        return {"items": items, "more": bool(items) and start + len(items) < page["total"]}

    def add(self, keys):
        check(isinstance(keys, list) and 0 < len(keys) <= 15, "Select 1–15 issues")
        staged = {}
        for key in dict.fromkeys(keys):
            run = self.run(key)
            if key in self.cards and run.state["stage"] not in ("NEW", "PLANNED", "QUESTIONS"):
                continue
            staged[key] = self.card(run.issue())
        with self.lock:
            for key, card in staged.items():
                if key not in self.jobs:
                    write(self.base / key / "card.json", card)
                    self.cards[key] = card
                    self.errors.pop(key, None)
        return {"ok": True}

    def summary(self):
        with self.lock:
            result = []
            for key, card in list(self.cards.items()):
                try:
                    run = self.run(key)
                    s = run.state
                    last = timeline(run.dir)[-1:]
                    result.append(
                        dict(
                            key=key,
                            summary=card["issue"]["summary"],
                            issueRevision=digest(card["issue"]),
                            stage=s["stage"],
                            job=self.jobs.get(key),
                            error=self.errors.get(key),
                            event=last[0] if last else None,
                            revision=revision(s),
                            scope=s.get("scope") or list(s.get("routing", {})),
                        )
                    )
                except (ValueError, KeyError, OSError):
                    result.append(
                        dict(
                            key=key,
                            summary="Kaydı doğrulamak gerekiyor",
                            stage="ERROR",
                            error="Kayıt okunamadı.",
                        )
                    )
            return {
                "tasks": result,
                "repos": {
                    n: {
                        "base": r.base,
                        "project": r.project,
                        "slug": r.slug,
                        "tests": r.tests,
                        "deps": self.inv[n]["deps"],
                    }
                    for n, r in self.catalog.repos.items()
                },
                "driver": self.catalog.driver,
                "pilot": self.catalog.synthetic,
                "limit": self.catalog.max_rounds,
            }

    def detail(self, key):
        with self.lock:
            check(key in self.cards, "Unknown task")
            run = self.run(key)
            s = run.state
            result = {
                k: s[k]
                for k in (
                    "stage",
                    "questions",
                    "dialogue",
                    "delegated",
                    "scope",
                    "intent",
                    "plan",
                    "bases",
                    "round",
                    "revisions",
                    "commits",
                    "prs",
                )
                if k in s
            }
            result["questions"] = result.get("questions", [])[:1]
            result.update(self.cards[key])
            result.update(
                key=key,
                issueChanged=s.get("issue", result["issue"]) != result["issue"],
                revision=revision(s),
                job=self.jobs.get(key),
                error=self.errors.get(key),
                events=timeline(run.dir),
            )
            if s["stage"] in (
                "REVIEWED",
                "COMMITTING",
                "COMMITTED",
                "PUBLISHING",
                "AWAITING_HUMAN_REVIEW",
            ):
                result["drafts"] = s["drafts"]
            if s["stage"] in (
                "BLOCKED",
                "REVIEWED",
                "COMMITTING",
                "COMMITTED",
                "PUBLISHING",
                "AWAITING_HUMAN_REVIEW",
            ):
                result["reviews"] = s["reviews"]
            if s["stage"] not in ("EDITING", "PATCHED"):
                result["tests"] = suite_summary(s)
                result["matrix"] = s.get("matrix", [])
            result["diffs"] = {n: v["diff"] for n, v in s.get("snap", {}).items()}
            if s["stage"] == "FAILED":
                result["failures"] = self.log_tails(run)
            return result

    def log_tails(self, run):
        result = {}
        for n, group in suite_summary(run.state).items():
            for name, code in group.items():
                if not code:
                    continue
                path = run.dir / "logs" / str(run.state["round"]) / n / (name + ".log")
                if (
                    not path.is_file()
                    or path.is_symlink()
                    or not path.resolve().is_relative_to(run.dir)
                ):
                    continue
                with path.open("rb") as stream:
                    stream.seek(max(0, path.stat().st_size - 3000))
                    result[n + " / " + name] = stream.read(3000).decode("utf8", "replace")
        return result

    def submit(self, request):
        key = key_ok(request["key"])
        action = request["action"]
        with self.lock:
            check(key in self.cards and key not in self.jobs, "Task unavailable or busy")
            run = self.run(key)
            s = run.state
            check(request["revision"] == revision(s), "Stale page. Refresh before approving.")
            valid = {
                "plan": ("NEW", "QUESTIONS", "PLANNED"),
                "implement": ("PLANNED", "PREPARING"),
                "verify": ("PATCHED",),
                "refresh": ("EDITING", "PATCHED", "FAILED", "BLOCKED", "REVIEWED"),
                "repair": ("FAILED", "BLOCKED"),
                "revise": ("REVIEWED", "PATCHED"),
                "commit": ("REVIEWED", "COMMITTING"),
                "publish": ("COMMITTED", "PUBLISHING"),
            }
            check(action in valid and s["stage"] in valid[action], "Invalid transition")
            params = {"feedback": request.get("feedback", "")}
            check(
                isinstance(params["feedback"], str) and len(params["feedback"]) <= 5000,
                "Invalid feedback",
            )
            if action == "plan":
                scope = request["scope"]
                check(
                    isinstance(scope, list)
                    and scope
                    and len(set(scope)) == len(scope)
                    and set(scope) <= self.catalog.repos.keys(),
                    "Choose at least one registered repository",
                )
                questions = s.get("questions", [])
                answers = request.get("answers", [])
                check(
                    isinstance(answers, list)
                    and len(answers) <= len(questions)
                    and all(isinstance(a, str) and len(a) <= 3000 for a in answers),
                    "Invalid optional answers",
                )
                issue = self.cards[key]["issue"]
                check(
                    request.get("issueRevision") == digest(issue),
                    "Jira card changed. Reload the task.",
                )
                params.update(
                    scope=scope,
                    answers=dict(zip(questions, answers)),
                    delegate=request.get("delegate") is True,
                    issue_digest=digest(issue),
                )
            if action == "implement":
                check(self.cards[key]["issue"] == s["issue"], "Jira changed. Re-plan first.")
            if action == "publish":
                check(not self.catalog.synthetic, "Synthetic input cannot publish")
                check(
                    request.get("confirmation") == "PUBLISH " + key,
                    "Type the full publication confirmation",
                )
            if action in ("commit", "verify", "implement", "publish", "refresh"):
                check(request.get("confirm") is True, "Explicit confirmation required")
            if action in ("repair", "revise"):
                check(params["feedback"].strip(), "Enter feedback")
            lock = run.dir / "run.lock"
            with lock.open("x") as f:
                f.write(str(os.getpid()))
            self.jobs[key] = {"action": action, "pending": True}
            self.errors.pop(key, None)
            try:
                self.pool.submit(self.execute, key, action, params, request["revision"], lock)
            except Exception:
                self.jobs.pop(key, None)
                lock.unlink(missing_ok=True)
                raise
            return {"ok": True}

    def execute(self, key, action, params, version, lock):
        try:
            with self.lock:
                self.jobs[key]["pending"] = False
            check(
                digest(load(self.path).model_dump()) == self.fingerprint,
                "Configuration changed. Restart the office.",
            )
            run = self.run(key)
            check(version == revision(run.state), "Task changed during queue wait")
            if action == "plan":
                run.plan(**params)
            elif action in ("revise", "repair"):
                getattr(run, action)(params["feedback"])
            elif action == "refresh":
                run.refresh()
            elif action == "publish":
                run.publish(
                    run.state["approval"],
                    lambda current, commits: current == key and version == revision(run.state),
                )
            else:
                getattr(run, action)(run.state["approval"])
        except Exception as exc:
            with self.lock:
                self.errors[key] = human_error(exc)
        finally:
            with self.lock:
                lock.unlink(missing_ok=True)
                self.jobs.pop(key, None)

    def api(self, payload):
        op = payload["op"]
        if op == "list":
            return self.summary()
        if op == "detail":
            result = self.detail(payload["key"])
            result["issueRevision"] = digest(result["issue"])
            return result
        if op == "add":
            return self.add(payload["keys"])
        if op == "search":
            return self.search(payload.get("start", 0))
        if op == "act":
            return self.submit(payload)
        if op == "remove":
            key = key_ok(payload["key"])
            with self.lock:
                check(
                    key not in self.jobs and self.run(key).state["stage"] == "NEW",
                    "Only unstarted tasks can be removed",
                )
                (self.base / key / "card.json").unlink(missing_ok=True)
                self.cards.pop(key, None)
                return {"ok": True}
        raise ValueError("Unknown operation")

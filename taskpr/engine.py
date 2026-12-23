"""Persistent, version-bound transitions. The CLI and the demo use the same engine."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import services
from .agents import Team
from .catalog import context, git, inventory, order, route
from .office import emit
from .services import check
from .workspace import (
    apply,
    branch,
    check_branch,
    digest,
    patched,
    publish_ref,
    read_files,
    snapshot,
    test_repo,
    validate_plan,
    write,
)


def handoff_note(text):
    """Only an operator's standalone sentence can end clarification."""
    parts = re.split(r"(?<=[.!?;:,])\s+|\n+", text.strip())
    kept = []
    delegated = False
    for part in parts:
        command = " ".join(
            part.casefold()
            .replace("ı", "i")
            .replace("ö", "o")
            .replace("ş", "s")
            .replace("\u0307", "")
            .strip(" .!?,:;")
            .split()
        )
        if command in {
            "takil kafana gore",
            "kafana gore takil",
            "kalanini sen tamamla",
            "kafana gore devam et",
            "sen karar ver",
        }:
            delegated = True
        elif part:
            kept.append(part)
    return "\n".join(kept).strip(), delegated


class Run:
    def __init__(self, cfg, folder, key):
        self.key = services.key_ok(key)
        self.branch = "feature/" + key
        self.cfg = cfg
        self.dir = folder.resolve() / key
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "state.json"
        self.team = Team(cfg.driver)
        self.state = (
            json.loads(self.file.read_text(encoding="utf8"))
            if self.file.exists()
            else {"stage": "NEW", "events": []}
        )
        s = self.state
        if self.file.exists():
            recorded = s.pop("integrity", None)
            check(recorded == digest(s), "State file changed outside the runner")
        check(s.get("key", key) == key, "Mismatched run key")
        self.fingerprint = digest(cfg.model_dump())
        check(
            s.get("config", self.fingerprint) == self.fingerprint,
            "Registry changed. Start a new run after inspection.",
        )

        self.candidates = []
        self.team.observe = self.observe

    def observe(self, stage, role=None, repo=None, repos=None):
        if role == "analyst":
            repos = self.candidates
        if repos is None:
            repos = (
                list(self.changes())
                if self.state.get("plan")
                else list(self.state.get("routing", {}))
            )
        emit(self.dir, stage, repos, self.state.get("round", 0), repo=repo, role=role)

    def save(self, stage, **updates):
        s = self.state
        s.update(updates, stage=stage, key=self.key, config=self.fingerprint)
        s["events"].append(
            {
                "stage": stage,
                "at": datetime.now(timezone.utc).isoformat(),
                "model_calls": self.team.metrics.copy(),
            }
        )
        self.team.metrics.clear()
        write(self.file, {**s, "integrity": digest(s)})
        if stage == "FAILED":
            self.observe(stage, repo=s["failed"][0])
        elif stage == "PREPARING":
            remaining = [n for n in self.changes() if n not in s["prepared"]]
            if remaining:
                self.observe(stage, repo=remaining[0])
        elif stage not in ("COMMITTING", "PUBLISHING"):
            self.observe(stage)
        calls = [m for e in s["events"] for m in e["model_calls"]]
        write(
            self.dir / "metrics.json",
            dict(
                stage=stage,
                rounds=s.get("round", 0),
                model_calls=len(calls),
                invalid_retries=sum(int(m["retry"]) for m in calls),
                model_seconds=round(sum(m["seconds"] for m in calls), 2),
                reported_tokens=sum(m["tokens"] or 0 for m in calls),
                calls_without_usage=sum(m["tokens"] is None for m in calls),
                failed_checks=sum(e["stage"] == "FAILED" for e in s["events"]),
                blocked_reviews=sum(e["stage"] == "BLOCKED" for e in s["events"]),
            ),
        )

    def valid(self, *stages):
        check(
            self.state["stage"] in stages,
            "Expected " + ", ".join(stages) + ", got " + self.state["stage"],
        )

    def issue(self):
        if self.cfg.synthetic:
            check(self.key == "DEMO-42", "Only DEMO-42 is permitted in pilot mode")
            raw = json.loads(
                (Path(__file__).resolve().parents[1] / "issue.json").read_text(encoding="utf8")
            )
            return services.issue_view(raw, self.key, None)
        field = self.cfg.acceptance_field
        return services.issue_view(services.jira(self.key, field), self.key, field)

    def plan(self, feedback="", *, scope=None, answers=None, issue_digest=None, delegate=False):
        self.valid("NEW", "QUESTIONS", "PLANNED")
        self.observe("INTAKE", repos=[])
        issue = self.issue()
        if issue_digest:
            check(
                issue_digest == digest(issue), "Jira changed. Reload the task before planning."
            )
        if scope is None:
            scope = self.state.get("scope")
        if scope is not None:
            check(
                scope and len(set(scope)) == len(scope) and set(scope) <= self.cfg.repos.keys(),
                "Select registered repositories",
            )
            narrowed = self.cfg.model_copy(deep=True)
            narrowed.repos = {n: r for n, r in narrowed.repos.items() if n in scope}
            for r in narrowed.repos.values():
                r.depends_on = [d for d in r.depends_on if d in scope]
            inv = inventory(narrowed)
            why = {n: ["operator selection"] for n in order(inv)}
        else:
            inv = inventory(self.cfg)
            why = route(issue, self.cfg, inv)
        dialogue = list(self.state.get("dialogue", []))
        feedback, command = handoff_note(feedback)
        delegated = bool(self.state.get("delegated") or delegate or command)
        for q, a in (answers or {}).items():
            a, command = handoff_note(a)
            delegated = delegated or command
            if a.strip():
                dialogue.append({"question": q, "answer": a.strip()})
        if feedback.strip():
            dialogue.append({"question": "Operatör notu", "answer": feedback.strip()})
        feedback = "\n".join(row["question"] + " → " + row["answer"] for row in dialogue)
        check(len(feedback) < 24000, "Clarifications too long")
        self.candidates = list(why)
        self.observe("ROUTING", repos=self.candidates)
        ctx = context(issue, self.cfg, inv, why)
        check(
            all(v["sources"] for v in ctx.values()),
            "A selected repo has no allowed source files",
        )
        # A follow-up needs new operator input. It never starts automatically.
        can_ask = not delegated and (
            self.state["stage"] == "NEW" or len(dialogue) > len(self.state.get("dialogue", []))
        )
        prior = {row["question"].strip().casefold() for row in dialogue}
        intent = self.team.ask(
            "analyst",
            issue=issue,
            context=ctx,
            clarifications=feedback,
            question_budget=int(can_ask),
            finish_with_assumptions=delegated,
        )
        optional = intent.pop("questions")
        if not can_ask or any(q.strip().casefold() in prior for q in optional):
            optional = []

        if not intent["acceptance"]:
            intent["acceptance"] = [{"id": "AC-1", "behavior": intent["goal"]}]
            intent["assumptions"].append("İlk hedef temel kabul kriteri olarak alındı.")
        write(
            self.dir / "intent.md",
            f"# {self.key} · {issue['summary']}\n\n"
            + intent["goal"]
            + "\n\n"
            + "\n".join("- " + a["id"] + " " + a["behavior"] for a in intent["acceptance"])
            + "\n\n"
            + "\n".join("- " + c for c in intent["constraints"])
            + "\n\n## Varsayımlar\n"
            + "\n".join("- " + c for c in intent["assumptions"]),
        )
        info = {
            "synthetic": self.cfg.synthetic,
            "issue": issue,
            "intent": intent,
            "feedback": feedback,
            "dialogue": dialogue,
            "delegated": delegated,
            "scope": scope,
            "routing": why,
        }
        # A question is advisory. Only an absence of actionable changes
        # justifies another attempt before returning control to the operator.
        data = dict(
            issue=issue,
            intent=intent,
            context=ctx,
            clarifications=feedback,
            finish_with_assumptions=delegated,
        )
        plan = self.team.ask("planner", **data)
        if not plan["changes"]:
            plan = self.team.ask(
                "planner",
                **data,
                retry="Infer the smallest change from available evidence. Do not wait for answers. Never invent files or evidence.",
                previous_notes=plan["questions"],
            )
        if not plan["changes"]:
            self.save(
                "QUESTIONS",
                **info,
                plan=None,
                questions=optional,
                approval=None,
            )
            return
        plan["questions"] = []
        validate_plan(intent, plan, ctx, self.cfg)
        plan["changes"].sort(key=lambda c: list(why).index(c["repo"]))
        bases = {n: inv[n]["sha"] for n in why}
        info.update(plan=plan, bases=bases)
        lines = [
            "# " + self.key,
            "",
            intent["goal"],
            "",
            "## Routing",
            json.dumps(why, ensure_ascii=False),
        ]
        for c in plan["changes"]:
            r = self.cfg.repos[c["repo"]]
            lines.extend(
                [
                    "",
                    "## " + c["repo"] + " @ " + bases[c["repo"]],
                    c["rationale"],
                    "Evidence: " + c["evidence"],
                    "Conventions: " + json.dumps(r.conventions, ensure_ascii=False),
                    "Files: " + ", ".join(c["files"]),
                    "Checks: " + json.dumps(c["checks"]),
                    "Commands: " + json.dumps(r.tests),
                ]
            )
        lines.extend(["", "## Risks", *plan["risks"]])
        lines.extend(["", "## Varsayımlar", *intent["assumptions"], *plan["assumptions"]])
        if optional:
            lines.extend(["", "## İsteğe bağlı netleştirme", *optional])
        write(self.dir / "plan.md", "\n".join(lines))
        self.save(
            "PLANNED",
            **info,
            questions=optional,
            round=0,
            approval=digest([self.fingerprint, info]),
        )

    def work(self, n):
        return self.dir / "work" / n

    def changes(self):
        return {c["repo"]: c for c in self.state["plan"]["changes"]}

    def approve(self, token):
        check(
            token and token == self.state["approval"],
            "Explicit approval for this revision required",
        )

    def snapshots(self):
        return {
            n: snapshot(self.work(n), c["files"], self.state["bases"][n], self.branch)
            for n, c in self.changes().items()
        }

    def implement(self, token):
        self.valid("PLANNED", "PREPARING")
        self.approve(token)
        s = self.state
        check(self.issue() == s["issue"], "Jira issue changed")
        if s["stage"] == "PLANNED":
            self.save("PREPARING", prepared=[])
        for n in self.changes():
            if n not in s["prepared"]:
                branch(self.work(n), self.cfg.repos[n], s["bases"][n], self.branch)
                self.save("PREPARING", prepared=s["prepared"] + [n])
        self.propose({})

    def propose(self, feedback):
        s = self.state
        check(
            s["round"] < self.cfg.max_rounds,
            "Round limit reached. Make a manual correction and refresh.",
        )
        updates = {}
        for n, c in self.changes().items():
            if feedback and n not in feedback["repos"]:
                continue
            root = self.work(n)
            check_branch(root, s["bases"][n], self.branch)
            if not feedback:
                check(
                    not git(root, "status", "--porcelain"),
                    "Unexpected changes in prepared worktree",
                )
            files = read_files(root, c["files"])
            proposal = self.team.ask(
                "engineer",
                intent=s["intent"],
                change=c,
                conventions=self.cfg.repos[n].conventions,
                files=files,
                plan=s["plan"],
                feedback=feedback.get("findings", []),
            )
            updates[n] = patched(files, proposal["edits"])
        if feedback:
            check(self.snapshots() == s["snap"], "Changed during repair. Refresh first.")
        else:
            check(
                all(not git(self.work(n), "status", "--porcelain") for n in updates),
                "Changed during generation",
            )
        revisions = list(s.get("revisions", []))
        if feedback:
            revisions.append(feedback["findings"][-1])
        self.save("EDITING", round=s["round"] + 1, approval=None, revisions=revisions)
        for n, edits in updates.items():
            apply(self.work(n), edits)
        self.refresh()

    def refresh(self):
        self.valid("EDITING", "PATCHED", "FAILED", "BLOCKED", "REVIEWED")
        snap = self.snapshots()
        write(
            self.dir / "changes.diff",
            "\n".join(f"### {n}\n{v['diff']}\n" for n, v in snap.items()),
        )
        self.save(
            "PATCHED",
            snap=snap,
            approval=digest([self.key, self.fingerprint, snap, self.state["plan"]]),
        )

    def verify(self, token):
        self.valid("PATCHED")
        self.approve(token)
        s = self.state
        check(self.snapshots() == s["snap"], "Patch changed. Refresh first.")
        results = {}
        for n in self.changes():
            self.observe("TESTING", repo=n)
            results[n] = test_repo(
                self.work(n),
                self.cfg.repos[n],
                self.cfg.test_timeout,
                self.dir / "logs" / str(s["round"]) / n,
            )
        check(
            self.snapshots() == s["snap"],
            "Tests changed files. Inspect worktree and refresh.",
        )
        codes = {n: {k: v["code"] for k, v in group.items()} for n, group in results.items()}
        matrix = [
            {
                "ac": ac,
                "repo": n,
                "suite": suite,
                "exit": codes[n][suite],
                "tree": s["snap"][n]["tree"],
            }
            for n, c in self.changes().items()
            for ac, suite in c["checks"].items()
        ]
        write(self.dir / "traceability.json", matrix)
        failed = [n for n, group in codes.items() if any(group.values())]
        if failed:
            self.save("FAILED", results=results, matrix=matrix, failed=failed, approval=None)
            return
        evidence = dict(
            intent=s["intent"],
            plan=s["plan"],
            diffs=s["snap"],
            conventions={n: self.cfg.repos[n].conventions for n in self.changes()},
            tests=codes,
            traceability=matrix,
        )
        reviews = {r: self.team.ask(r, **evidence) for r in ("verifier", "reviewer")}
        write(self.dir / "reviews.json", reviews)
        if any(f["severity"] == "blocker" for v in reviews.values() for f in v["findings"]):
            self.save(
                "BLOCKED",
                results=results,
                matrix=matrix,
                reviews=reviews,
                approval=None,
            )
            return
        drafts = {}
        for n in self.changes():
            handoff = self.team.ask("author", target=n, reviews=reviews, **evidence)
            body = handoff["overview"] + "\n\n" + self.key + " · " + n + "\n\n"
            body += "\n".join(
                f"- {a['ac']} / {a['suite']} : exit {a['exit']}"
                for a in matrix
                if a["repo"] == n
            )
            body += "\n\nManual checks\n" + "\n".join(
                "- " + v for v in handoff["manual_checks"]
            )
            body += "\n\nOrder: " + " → ".join(self.changes())
            drafts[n] = services.payload(
                self.cfg.repos[n], self.key, s["issue"]["summary"], body
            )
        write(self.dir / "pull-requests.json", drafts)
        self.save(
            "REVIEWED",
            results=results,
            matrix=matrix,
            reviews=reviews,
            drafts=drafts,
            approval=digest([self.fingerprint, s["snap"], matrix, reviews, drafts]),
        )

    def repair(self, feedback):
        self.valid("FAILED", "BLOCKED")
        s = self.state
        check(
            feedback.strip(),
            "Supply a sanitized diagnosis with --feedback. Raw test logs are never sent.",
        )
        check(self.snapshots() == s["snap"], "Patch changed. Refresh first.")
        blocked = s["stage"] == "BLOCKED"
        self.propose(
            {
                "repos": list(self.changes()) if blocked else s["failed"],
                "findings": [s["reviews"] if blocked else s["matrix"], feedback],
            }
        )

    def revise(self, feedback):
        self.valid("PATCHED", "REVIEWED")
        check(feedback.strip(), "Describe the requested change")
        check(self.snapshots() == self.state["snap"], "Patch changed. Refresh first.")
        self.propose({"repos": list(self.changes()), "findings": [feedback]})

    def commit(self, token):
        self.valid("REVIEWED", "COMMITTING")
        self.approve(token)
        s = self.state
        if s["stage"] == "REVIEWED":
            check(self.snapshots() == s["snap"], "Re-run review for changed diff")
            self.save("COMMITTING", commits={})
        for n, c in self.changes().items():
            if n in s["commits"]:
                continue
            root = self.work(n)
            check(
                snapshot(root, c["files"], s["bases"][n], self.branch) == s["snap"][n],
                "Unexpected changes",
            )
            self.observe("COMMITTING", repo=n)
            git(
                root,
                "commit",
                "-m",
                self.key + " " + s["issue"]["summary"].splitlines()[0][:150],
            )
            check(
                git(root, "rev-parse", "HEAD^{tree}") == s["snap"][n]["tree"],
                "Commit tree mismatch",
            )
            self.save(
                "COMMITTING",
                commits={**s["commits"], n: git(root, "rev-parse", "HEAD")},
            )
        self.save(
            "COMMITTED",
            prs={},
            approval=digest([s["commits"], s["drafts"], self.fingerprint]),
        )

    def publish(self, token, confirm):
        check(not self.cfg.synthetic, "Synthetic input cannot publish")
        self.valid("COMMITTED", "PUBLISHING")
        self.approve(token)
        s = self.state
        check(self.issue() == s["issue"], "Task changed. Stop publication.")
        for n, sha in s["commits"].items():
            root = self.work(n)
            check_branch(root, sha, self.branch)
            check(
                not git(root, "status", "--porcelain")
                and git(root, "rev-parse", "HEAD^{tree}") == s["snap"][n]["tree"],
                "Dirty or changed commit",
            )
        for name in self.changes():
            check(name in s["commits"], "Missing commit")
        check(confirm(self.key, s["commits"]), "Cancelled")
        services.preflight(self.cfg, s["commits"])
        self.save("PUBLISHING")
        for n, sha in s["commits"].items():
            root, r = self.work(n), self.cfg.repos[n]
            if n in s["prs"]:
                pr = services.existing(r, self.key)
                check(pr and pr["fromRef"]["latestCommit"] == sha, "Published PR drifted")
                continue
            self.observe("PUBLISHING", repo=n)
            publish_ref(root, r, sha, self.branch, s["bases"][n])
            body = s["drafts"][n].copy()
            if s["prs"]:
                body["description"] += "\n\nRelated PRs\n" + "\n".join(s["prs"].values())
            url = services.ensure_pr(r, self.key, body, sha)
            self.save("PUBLISHING", prs={**s["prs"], n: url})
        self.save("AWAITING_HUMAN_REVIEW", approval=None)

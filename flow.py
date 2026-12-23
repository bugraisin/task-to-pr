"""Thin CLI. No write or publish transitions are exposed on MCP."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from pydantic import ValidationError

from taskpr.catalog import inventory, load
from taskpr.engine import Run
from taskpr.interactive import wizard


def confirm(key, commits):
    print(json.dumps(commits, indent=2))
    return input("Type PUBLISH " + key + " to push and create PRs: ") == "PUBLISH " + key


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action",
        choices=[
            "run",
            "scan",
            "plan",
            "implement",
            "refresh",
            "verify",
            "repair",
            "commit",
            "publish",
            "status",
        ],
    )
    p.add_argument("key", nargs="?")
    p.add_argument("--config", type=Path, default=Path("repos.local.json"))
    p.add_argument("--approve")
    p.add_argument("--feedback", default="")
    a = p.parse_args()
    path = a.config.resolve()
    cfg = load(path)
    if a.action == "scan":
        for n, row in inventory(cfg).items():
            print(
                n,
                row["sha"][:12],
                "allowed:",
                len(row["files"]),
                "depends on:",
                row["deps"],
            )
        return 0
    if not a.key:
        p.error("Jira key required")
    run = Run(cfg, path.parent / ".local/tasks", a.key)
    lock = run.dir / "run.lock"
    try:
        handle = lock.open("x")
    except FileExistsError:
        raise ValueError("Run is locked. Check for an active process before removing run.lock.")
    with handle:
        handle.write(str(os.getpid()))
    try:
        run = Run(cfg, path.parent / ".local/tasks", a.key)
        action = a.action
        if action == "run":
            wizard(run, confirm)
        elif action in ("plan", "repair"):
            getattr(run, action)(a.feedback)
        elif action in ("implement", "verify", "commit"):
            getattr(run, action)(a.approve)
        elif action == "publish":
            run.publish(a.approve, confirm)
        elif action == "refresh":
            run.refresh()
        s = run.state
        stage = s["stage"]
        print(stage, run.dir)
        if stage == "QUESTIONS":
            print(*s["questions"], sep="\n")
        if stage == "FAILED":
            print(json.dumps(s["results"], indent=2))
        if stage == "BLOCKED":
            print(json.dumps(s["reviews"], ensure_ascii=False, indent=2))
        if stage == "AWAITING_HUMAN_REVIEW":
            print(s["prs"])
        options = {
            "PLANNED": ("implement", "intent.md + plan.md"),
            "PREPARING": ("implement", "plan.md"),
            "PATCHED": ("verify", "changes.diff + plan.md (test commands)"),
            "REVIEWED": (
                "commit",
                "changes.diff + reviews.json + traceability.json + pull-requests.json",
            ),
            "COMMITTING": ("commit", "state.json"),
            "COMMITTED": ("publish", "state.json + pull-requests.json"),
            "PUBLISHING": ("publish", "state.json + remote refs"),
        }
        if stage in options:
            cmd, files = options[stage]
            print("Review:", files)
            print(f"python flow.py {cmd} {a.key} --approve {s['approval']}", end="")
            print(
                f' --config "{path}"'
                if path.name != "repos.local.json" or path.parent != Path.cwd()
                else ""
            )
        return 2 if stage in ("FAILED", "BLOCKED", "QUESTIONS") else 0
    except BaseException as error:
        run.observe("STOPPED" if isinstance(error, (KeyboardInterrupt, EOFError)) else "ERROR")
        raise
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValidationError as exc:
        print("Invalid configuration:", exc.errors(include_input=False), file=sys.stderr)
        sys.exit(1)
    except (EOFError, ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        print("Stopped:", exc, file=sys.stderr)
        sys.exit(1)

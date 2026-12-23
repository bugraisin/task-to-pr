"""Operator-only, interruptible terminal workflow."""

import json


def render(value):
    # Do not print terminal control sequences from issue/model text.
    print("".join(c if c.isprintable() or c in "\n\t" else "?" for c in str(value)))


def wizard(run, confirm):
    while True:
        s = run.state
        stage = s["stage"]
        print(f"\n{run.key} · {stage} · {run.dir}")
        if stage == "NEW":
            run.plan()
            continue
        if stage == "QUESTIONS":
            render("\n".join(s["questions"]))
            text = input("Optional note (Enter to retry, /pause to stop): ").strip()
            if text == "/pause":
                return
            run.plan(text)
            continue
        if stage in ("BLOCKED", "FAILED"):
            render(
                json.dumps(
                    s["reviews"] if stage == "BLOCKED" else s["results"],
                    ensure_ascii=False,
                    indent=2,
                )
            )
            if s["round"] >= run.cfg.max_rounds:
                print("Round limit. Inspect and edit manually, then use refresh.")
                return
            text = input("Sanitized feedback for repair (Enter to pause): ").strip()
            if not text:
                return
            run.repair(text)
            continue
        if stage == "EDITING":
            print("Inspect the interrupted worktrees. Finish manually and run refresh.")
            return
        if stage == "AWAITING_HUMAN_REVIEW":
            render(s["prs"])
            return
        if stage in ("COMMITTED", "PUBLISHING"):
            if s.get("synthetic"):
                print("Synthetic pilot: remote publication disabled.")
                return
            render(s["drafts"])
            for n in s["commits"]:
                repo = run.cfg.repos[n]
                render(f"{n}: {repo.remote} -> {repo.project}/{repo.slug} @ {repo.base}")
            if (
                input("Type CONTINUE for final push confirmation (Enter to pause): ")
                != "CONTINUE"
            ):
                return
            run.publish(s["approval"], confirm)
            continue
        action, artifacts = {
            "PLANNED": ("implement", ["intent.md", "plan.md"]),
            "PREPARING": ("implement", ["intent.md", "plan.md"]),
            "PATCHED": ("verify", ["changes.diff", "plan.md"]),
            "REVIEWED": (
                "commit",
                [
                    "changes.diff",
                    "reviews.json",
                    "traceability.json",
                    "pull-requests.json",
                ],
            ),
            "COMMITTING": ("commit", ["state.json"]),
        }[stage]
        for name in artifacts:
            render((run.dir / name).read_text(encoding="utf8"))
        if input("Type " + action.upper() + " to proceed (Enter to pause): ") != action.upper():
            return
        getattr(run, action)(s["approval"])

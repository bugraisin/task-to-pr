"""Independent synthetic-task rubric. Does not run candidate code or call a model."""

import ast
import json
import sys
from pathlib import Path

from .services import check
from .workspace import write


def inspect_trial(folder):
    state = json.loads((folder / "state.json").read_text(encoding="utf8"))
    check(state["key"] == "DEMO-42", "Use the demo task")
    outcome = {
        "routing": set(state["routing"]) == {"model", "viewer"},
        "order": [c["repo"] for c in state["plan"]["changes"]] == ["model", "viewer"],
        "unrelated_untouched": not (folder / "work/billing").exists(),
        "verified": state["stage"] in ("REVIEWED", "COMMITTED", "AWAITING_HUMAN_REVIEW"),
        "suites_passed": bool(state.get("matrix"))
        and all(row["exit"] == 0 for row in state["matrix"]),
    }
    for n in ("model", "viewer"):
        path = folder / "work" / n / "status.py"
        labels = {}
        try:
            module = ast.parse(path.read_text(encoding="utf8"))
            for node in module.body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1:
                    target = node.targets[0]
                    if isinstance(target, ast.Name) and target.id == "LABELS":
                        labels = ast.literal_eval(node.value)
                    elif (
                        isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == "LABELS"
                    ):
                        labels[ast.literal_eval(target.slice)] = ast.literal_eval(node.value)
        except (OSError, ValueError, SyntaxError, TypeError):
            labels = {}
        outcome[n + "_literal_mapping"] = labels == {
            "AVAILABLE": "Hazır",
            "UNAVAILABLE": "Kapalı",
            "DEGRADED": "Kısıtlı",
        }
        outcome[n + "_regression_test"] = "DEGRADED" in "\n".join(
            line
            for block in state.get("snap", {}).get(n, {}).get("diff", "").split("diff --git")
            if "+++ b/test_status.py" in block
            for line in block.splitlines()
            if line.startswith("+") and "assert" in line
        )
    report = {"passed": sum(outcome.values()), "total": len(outcome), "checks": outcome}
    write(folder / "evaluation.json", report)
    return report


if __name__ == "__main__":
    report = inspect_trial(Path(sys.argv[1]))
    print(json.dumps(report, indent=2))
    sys.exit(int(report["passed"] != report["total"]))

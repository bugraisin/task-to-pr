"""Offline acceptance run. Only the three external HTTP boundaries are simulated."""

import argparse
import contextlib
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from taskpr import services
from taskpr.catalog import git, load
from taskpr.engine import Run
from taskpr.workspace import write

KEY = "DEMO-42"
HERE = Path(__file__).resolve().parent


def setup(root):
    repos = {}
    for name in ("model", "viewer", "billing"):
        path = root / name
        path.mkdir(parents=True)
        remote = root / (name + ".git")
        git(root, "init", "-q", "--bare", str(remote))
        git(path, "init", "-q", "-b", "develop")
        for k, v in [
            ("user.name", "Demo"),
            ("user.email", "demo@example.invalid"),
            ("commit.gpgsign", "false"),
        ]:
            git(path, "config", k, v)
        git(path, "remote", "add", "origin", str(remote))
        dep = (
            "<dependencies><dependency><groupId>example</groupId><artifactId>model</artifactId></dependency></dependencies>"
            if name == "viewer"
            else ""
        )
        write(
            path / "pom.xml",
            f"<project><groupId>example</groupId><artifactId>{name}</artifactId>{dep}</project>",
        )
        write(
            path / "status.py",
            "LABELS = {'AVAILABLE': 'Hazır', 'UNAVAILABLE': 'Kapalı'}\n",
        )
        write(
            path / "test_status.py",
            "from status import LABELS\nassert LABELS['AVAILABLE'] == 'Hazır'\nassert LABELS['UNAVAILABLE'] == 'Kapalı'\n",
        )
        git(path, "add", ".")
        git(path, "commit", "-qm", "baseline")
        git(path, "push", "-q", "origin", "develop")
        repos[name] = {
            "path": name,
            "project": "DEMO",
            "slug": name,
            "remote": str(remote),
            "components": ["Device"] if name == "model" else [],
            "keywords": [],
            "include": ["*.py"],
            "tests": {"unit": ["{python}", "-B", "test_status.py"]},
        }
    cfg = root / "repos.local.json"
    write(cfg, {"repos": repos})
    return cfg


class FakeHTTP:
    """Synthetic responses, not a model. Emulates one wrong edit and its repair."""

    def __init__(self):
        self.issue = json.loads((HERE / "issue.json").read_text(encoding="utf8"))
        self.prs = {}
        self.calls = []
        self.block = False
        self.timeout = False

    def __call__(self, service, endpoint, data=None):
        self.calls.append((service, endpoint))
        if service == "JIRA":
            assert endpoint.startswith("/rest/api/2/issue/DEMO-42?")
            return self.issue
        if service == "BITBUCKET":
            slug = endpoint.split("/repos/")[1].split("/")[0]
            if "/pull-requests" not in endpoint:
                return {"slug": slug, "project": {"key": "DEMO"}}
            if data is None:
                return {
                    "values": [self.prs[slug]] if slug in self.prs else [],
                    "isLastPage": True,
                }
            assert slug not in self.prs
            sha = git(self.root / (slug + ".git"), "rev-parse", "feature/" + KEY)
            self.prs[slug] = {
                **data,
                "state": "OPEN",
                "id": len(self.prs) + 1,
                "fromRef": {**data["fromRef"], "latestCommit": sha},
                "links": {"self": [{"href": f"https://demo.invalid/{slug}/pull-requests/1"}]},
            }
            if self.timeout:
                self.timeout = False
                raise TimeoutError("Simulated lost PR response")
            return self.prs[slug]
        assert service == "KIMI" and endpoint == "/chat/completions"
        system, user = data["messages"]
        payload = json.loads(user["content"])
        out = self.reply(system["content"], payload)
        return {
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"content": json.dumps(out, ensure_ascii=False)},
                }
            ]
        }

    def reply(self, system, data):
        if "Extract intent" in system:
            return {
                "goal": data["issue"]["summary"],
                "acceptance": [
                    {
                        "id": "AC-1",
                        "behavior": "DEGRADED maps to Kısıtlı and existing labels remain.",
                    }
                ],
                "constraints": [],
                "questions": [],
            }
        if "Design a minimal" in system:
            return {
                "changes": [
                    {
                        "repo": name,
                        "files": ["status.py", "test_status.py"],
                        "rationale": "Handle the new label",
                        "evidence": "LABELS = {",
                        "checks": {"AC-1": "unit"},
                    }
                    for name in data["context"]
                ],
                "risks": ["Dependent viewer"],
                "questions": [],
            }
        if "Propose precise" in system:
            if data["feedback"]:
                return {"edits": [{"path": "status.py", "old": "Wrong", "new": "Kısıtlı"}]}
            label = "Wrong" if data["change"]["repo"] == "viewer" else "Kısıtlı"
            return {
                "edits": [
                    {
                        "path": "status.py",
                        "old": "}",
                        "new": ", 'DEGRADED': '" + label + "'}",
                    },
                    {
                        "path": "test_status.py",
                        "old": "'Kapalı'",
                        "new": "'Kapalı'\nassert LABELS['DEGRADED'] == 'Kısıtlı'",
                    },
                ]
            }
        if "Draft the handoff" in system:
            return {
                "overview": "Map DEGRADED to Kısıtlı.",
                "manual_checks": ["Confirm the operator display"],
            }
        assert "tests" in data and data["traceability"]
        return {
            "findings": [
                {
                    "severity": "blocker",
                    "location": "status.py",
                    "reason": "demo blocker",
                }
            ]
            if self.block
            else []
        }


@contextlib.contextmanager
def scenario(root):
    import os

    fake = FakeHTTP()
    fake.root = root
    cfg = load(setup(root))
    with (
        patch.object(services, "api", fake),
        patch("taskpr.agents.api", fake),
        patch.dict(os.environ, {"KIMI_MODEL": "offline"}),
    ):
        yield Run(cfg, root / ".local/tasks", KEY), fake


def demo(root):
    with scenario(root) as (run, fake):

        def step(action, *args):
            action(*args)
            print(run.state["stage"], list(run.state.get("routing", {})), flush=True)

        def token():
            return run.state["approval"]

        step(run.plan)
        assert list(run.state["routing"]) == ["model", "viewer"]
        step(run.implement, token())
        step(run.verify, token())
        assert run.state["failed"] == ["viewer"]
        step(run.repair, "Viewer returned the wrong Turkish label.")
        step(run.verify, token())
        step(run.commit, token())
        step(run.publish, token(), lambda *_: True)
        assert len(fake.prs) == 2
        for n, sha in run.state["commits"].items():
            assert git(root / (n + ".git"), "rev-parse", "feature/" + KEY) == sha
            assert git(root / n, "branch", "--show-current") == "develop"
            assert not git(root / n, "status", "--porcelain")
        from taskpr.evaluate import inspect_trial

        score = inspect_trial(run.dir)
        assert score["passed"] == score["total"], score
        print("Synthetic checks:", score["passed"], "/", score["total"])
        print("PASS · 2 real local pushes, 2 simulated PRs, 0 merges.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--keep", action="store_true")
    p.add_argument(
        "--pilot",
        choices=["opencode", "kimi"],
        help="Create a persistent local lab for the real model",
    )
    args = p.parse_args()
    if args.pilot:
        base = HERE / ".local"
        base.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="pilot-", dir=base))
        cfg = setup(folder)
        write(
            cfg,
            {**json.loads(cfg.read_text()), "driver": args.pilot, "synthetic": True},
        )
        print(f'python flow.py run {KEY} --config "{cfg}"')
    elif args.keep:
        base = HERE / ".local"
        base.mkdir(exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="demo-", dir=base))
        print(folder)
        demo(folder)
    else:
        with tempfile.TemporaryDirectory() as d:
            demo(Path(d))

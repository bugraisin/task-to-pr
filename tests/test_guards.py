import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from demo import KEY, scenario
from taskpr.catalog import inventory, load
from taskpr.engine import Run
from taskpr.interactive import wizard
from taskpr.services import existing
from taskpr.workspace import write


class Controls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        ctx = scenario(self.root)
        self.addCleanup(ctx.__exit__, None, None, None)
        self.runflow, self.fake = ctx.__enter__()

    def test_cycle(self):
        self.runflow.cfg.repos["model"].depends_on = ["viewer"]
        with self.assertRaises(ValueError):
            inventory(self.runflow.cfg)

    def test_duplicate_repositories(self):
        file = self.root / "repos.local.json"
        cfg = json.loads(file.read_text())
        cfg["repos"]["copy"] = cfg["repos"]["model"]
        write(file, cfg)
        with self.assertRaises(ValueError):
            load(file)

    def test_escaped_edit(self):
        r = self.runflow
        r.plan()
        attack = {"edits": [{"path": "../escape.py", "old": "", "new": "X"}]}
        with patch.object(r.team, "ask", return_value=attack):
            with self.assertRaisesRegex(ValueError, "Unplanned"):
                r.implement(r.state["approval"])
        self.assertFalse((r.dir / "work" / "escape.py").exists())

    def test_config_pin(self):
        r = self.runflow
        r.plan()
        r.cfg.repos["viewer"].tests["unit"] = ["unapproved"]
        with self.assertRaisesRegex(ValueError, "Registry changed"):
            Run(r.cfg, r.dir.parent, KEY)

    def test_state_tamper(self):
        r = self.runflow
        r.plan()
        state = json.loads(r.file.read_text())
        state["stage"] = "COMMITTED"
        write(r.file, state)
        with self.assertRaisesRegex(ValueError, "State file"):
            Run(r.cfg, r.dir.parent, KEY)

    def test_no_network_for_pilot(self):
        r = self.runflow
        r.cfg.synthetic = True
        run = Run(r.cfg, r.dir.parent, KEY)
        with (
            patch(
                "builtins.input",
                side_effect=["IMPLEMENT", "VERIFY", "Fix label", "VERIFY", "COMMIT"],
            ),
            patch("builtins.print"),
        ):
            wizard(run, lambda *_: self.fail("No pilot publication"))
        self.assertEqual(run.state["stage"], "COMMITTED")
        with self.assertRaisesRegex(ValueError, "Synthetic"):
            run.publish(run.state["approval"], lambda *_: True)
        self.assertEqual(set(s for s, _ in self.fake.calls), {"KIMI"})

    def test_no_execution_on_pause(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            wizard(self.runflow, lambda *_: False)
        self.assertEqual(self.runflow.state["stage"], "PLANNED")
        self.assertFalse(self.runflow.work("viewer").exists())

    def test_pr_pages(self):
        pages = [
            {"values": [], "isLastPage": False, "nextPageStart": 10},
            {"values": [], "isLastPage": True},
        ]
        with patch("taskpr.services.api", side_effect=pages) as call:
            self.assertIsNone(existing(self.runflow.cfg.repos["viewer"], KEY))
            self.assertIn("start=10", call.call_args.args[1])

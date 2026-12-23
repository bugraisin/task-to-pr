import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from demo import KEY, scenario
from taskpr.settings import PUBLIC, SERVICES, Console


class Settings(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for k in (*PUBLIC, *(s + "_TOKEN" for s in SERVICES)):
            os.environ.pop(k, None)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.path = self.root / "repos.local.json"

    def console(self):
        controller = Console(self.path)
        self.addCleanup(lambda: controller.board and controller.board.pool.shutdown())
        return controller

    def test_new_profile_without_secrets(self):
        c = self.console()
        self.assertTrue(c.api({"op": "list"})["setup"])
        values = {"JIRA_URL": "https://jira.example.invalid"}
        c.api(
            dict(
                op="configure",
                values=values,
                tokens={"JIRA": "offline-placeholder"},
                revision=c.describe()["revision"],
            )
        )
        self.assertTrue(c.describe()["present"]["JIRA"])
        self.assertNotIn("offline-placeholder", json.dumps(c.describe()))
        self.assertNotIn("offline-placeholder", c.options.read_text())
        c.api(
            dict(
                op="configure",
                values={"JIRA_URL": "https://other.example.invalid"},
                revision=c.describe()["revision"],
            )
        )
        self.assertFalse(c.describe()["present"]["JIRA"])
        for url in ["http://example.invalid", "https://user:password@example.invalid"]:
            with self.assertRaises(ValueError):
                c.api(
                    dict(
                        op="configure",
                        values={"KIMI_URL": url},
                        revision=c.describe()["revision"],
                    )
                )

    def test_pilot_setup(self):
        c = self.console()
        req = dict(
            op="configure",
            values={},
            pilot=True,
            name="pilot",
            driver="kimi",
            revision=c.describe()["revision"],
        )
        c.api(req)
        self.assertTrue(c.api({"op": "list"})["pilot"])
        self.assertEqual(c.api(dict(op="search", version=c.version))["items"][0]["key"], KEY)
        with self.assertRaises(ValueError):
            c.api(req)
        c.api(dict(op="switch", profile="default"))
        self.assertTrue(c.api(dict(op="list"))["setup"])
        c.api(dict(op="switch", profile="pilot"))
        self.assertTrue(self.console().board.catalog.synthetic)

    def test_updates_and_boundaries(self):
        with scenario(self.root) as (run, _):
            c = self.console()
            old = c.version
            config = c.describe()["config"]
            config["test_timeout"] = 180
            c.api(
                dict(
                    op="configure",
                    values=c.values(),
                    config=config,
                    revision=c.describe()["revision"],
                )
            )
            self.assertEqual(c.board.catalog.test_timeout, 180)
            self.assertEqual(
                c.api(dict(op="inspect", path=str(self.root / "model")))["base"], "develop"
            )
            with self.assertRaises(ValueError):
                c.api(dict(op="add", keys=[KEY], version=old))
            c.api(dict(op="add", keys=[KEY], version=c.version))
            c.board.run(KEY).plan()
            config["max_rounds"] = 5
            req = dict(
                op="configure",
                values=c.values(),
                config=config,
                revision=c.describe()["revision"],
            )
            with self.assertRaises(ValueError):
                c.api(req)
            c.api(dict(req, name="other"))
            self.assertEqual(c.board.catalog.max_rounds, 5)
            c.api(dict(op="switch", profile="default"))
            self.assertEqual(c.board.detail(KEY)["stage"], "PLANNED")

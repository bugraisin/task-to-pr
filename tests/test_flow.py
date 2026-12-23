import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from demo import KEY, scenario
from taskpr.agents import Team
from taskpr.catalog import allowed, git, identifiers, inventory, route, safe_path
from taskpr.engine import Run
from taskpr.services import api, key_ok
from taskpr.workspace import patched, validate_plan


class Small(unittest.TestCase):
    def test_inputs(self):
        for key in ["../../oops", "ABC-0", "DEMO-42;ls", "ABC-1\n", "X-1/../"]:
            with self.assertRaises(ValueError):
                key_ok(key)
        with patch.dict("os.environ", {"JIRA_URL": "http://example.invalid"}):
            with self.assertRaises(ValueError):
                api("JIRA", "/anything")

    def test_edit_guards(self):
        for path, old, new in [
            ("a.py", "x", "z"),
            ("a.py", "", "oops"),
            ("b.py", "z", "abc"),
            ("../b.py", "", "abc"),
        ]:
            with self.assertRaises(ValueError):
                patched({"a.py": "xx", "b.py": None}, [dict(path=path, old=old, new=new)])
        self.assertEqual(
            patched({"file": None}, [dict(path="file", old="", new="abc")]),
            {"file": "abc"},
        )

    def test_maven_inheritance(self):
        text = '<project xmlns="urn:x"><parent><groupId>g</groupId></parent><artifactId>m</artifactId><dependencies><dependency><groupId>${project.groupId}</groupId><artifactId>lib</artifactId></dependency></dependencies></project>'
        self.assertEqual(identifiers("child/pom.xml", text), ("g:m", {"g:lib"}))

    def test_npm(self):
        self.assertEqual(
            identifiers("package.json", '{"name":"ui","dependencies":{"lib":"1"}}'),
            ("ui", {"lib"}),
        )

    def test_schema_failure_is_bounded(self):
        with patch("taskpr.agents.invoke", return_value=('{"unrecognized":42}', None)) as model:
            with self.assertRaises(ValueError):
                Team("kimi").ask("analyst")
            self.assertEqual(model.call_count, 2)


class Workflow(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        context = scenario(self.root)
        self.addCleanup(context.__exit__, None, None, None)
        self.r, self.fake = context.__enter__()
        self.r.plan()

    @property
    def s(self):
        return self.r.state

    def run_step(self, method):
        method(self.s["approval"])

    def reviewed(self):
        self.run_step(self.r.implement)
        self.run_step(self.r.verify)
        self.assertEqual(self.s["stage"], "FAILED")
        self.r.repair("Fix viewer label")
        self.run_step(self.r.verify)

    def test_routing(self):
        self.assertEqual(list(self.s["routing"]), ["model", "viewer"])
        self.assertIn("uses model", self.s["routing"]["viewer"])
        with self.assertRaises(ValueError):
            route(
                {"summary": "Unknown", "description": "", "components": []},
                self.r.cfg,
                inventory(self.r.cfg),
            )

    def test_dirty_primary_is_preserved(self):
        path = self.root / "model" / "status.py"
        path.write_text("local human edit")
        self.run_step(self.r.implement)
        self.assertEqual(path.read_text(), "local human edit")
        self.assertEqual(git(path.parent, "branch", "--show-current"), "develop")

    def test_requirements(self):
        self.s["plan"]["changes"][0]["checks"] = {"AC-1": "untrusted"}
        with self.assertRaisesRegex(ValueError, "suite"):
            validate_plan(
                self.s["intent"],
                self.s["plan"],
                {"model": {"sources": {"a": "LABELS = {"}}},
                self.r.cfg,
            )

    def test_unplanned_paths(self):
        r = self.r.cfg.repos["model"]
        for path in (
            "../x.py",
            "a/../x.py",
            "c:\\x.py",
            "/tmp/a.py",
            ".git/config",
            "secret.py",
            "hooks/test.sh",
            "a/credentials.py",
            "NUL.py",
        ):
            self.assertFalse(allowed(r, path))
        with self.assertRaises(ValueError):
            safe_path(self.root, "../escape")

    def test_questions_are_advisory(self):
        original = self.fake.reply

        def ask(system, data):
            return {**original(system, data), "questions": ["What is the timeout?"]}

        self.fake.reply = ask
        self.r.plan()
        self.assertEqual(self.s["stage"], "PLANNED")
        self.assertEqual(self.s["questions"], [])
        self.assertNotIn("questions", self.s["intent"])
        with self.assertRaises(ValueError):
            self.r.implement("guess")

    def test_changed_jira(self):
        self.fake.issue["fields"]["summary"] = "changed"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.run_step(self.r.implement)

    def test_token_scope_and_resume(self):
        with self.assertRaises(ValueError):
            self.r.implement("junk")
        token = self.s["approval"]
        self.r = Run(self.r.cfg, self.r.dir.parent, KEY)
        self.run_step(self.r.implement)
        with self.assertRaises(ValueError):
            self.r.verify(token)
        with self.assertRaises(ValueError):
            self.run_step(self.r.commit)

    def test_review_blocks_commit(self):
        self.fake.block = True
        self.reviewed()
        self.assertEqual(self.s["stage"], "BLOCKED")
        with self.assertRaises(ValueError):
            self.run_step(self.r.commit)

    def test_after_review_mutation(self):
        self.reviewed()
        (self.r.work("model") / "status.py").write_text("unexpected")
        with self.assertRaises(ValueError):
            self.run_step(self.r.commit)

    def test_publish_retry(self):
        self.reviewed()
        self.run_step(self.r.commit)
        token = self.s["approval"]
        with self.assertRaisesRegex(ValueError, "Cancelled"):
            self.r.publish(token, lambda *_: False)
        self.assertFalse(self.fake.prs)
        self.fake.timeout = True
        with self.assertRaises(TimeoutError):
            self.r.publish(token, lambda *_: True)
        self.assertEqual(len(self.fake.prs), 1)
        self.r = Run(self.r.cfg, self.r.dir.parent, KEY)
        self.r.publish(token, lambda *_: True)
        self.assertEqual(len(self.s["prs"]), 2)
        self.assertIn(self.s["prs"]["model"], self.fake.prs["viewer"]["description"])
        self.assertEqual(self.s["stage"], "AWAITING_HUMAN_REVIEW")
        self.assertEqual(self.s["matrix"][0]["exit"], 0)
        for name, sha in self.s["commits"].items():
            self.assertEqual(
                git(self.root / (name + ".git"), "rev-parse", "feature/" + KEY), sha
            )
            self.assertEqual(
                git(self.root / (name + ".git"), "rev-parse", "develop"),
                self.s["bases"][name],
            )

    def test_stale_base(self):
        self.reviewed()
        self.run_step(self.r.commit)
        git(self.root / "model.git", "update-ref", "-d", "refs/heads/develop")
        with self.assertRaisesRegex(ValueError, "moved"):
            self.r.publish(self.s["approval"], lambda *_: True)
        self.assertFalse(self.fake.prs)

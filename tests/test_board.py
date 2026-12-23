"""Exercise the browser contract without Jira, model or Bitbucket credentials."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from demo import KEY, scenario
from taskpr.board import Board
from taskpr.panel import Operator, build


class BrowserBoard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        ctx = scenario(root)
        self.run_task, self.fake = ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)
        self.board = Board(root / "repos.local.json")
        self.addCleanup(self.board.pool.shutdown)
        self.board.api({"op": "add", "keys": [KEY]})

    def detail(self):
        return self.board.api({"op": "detail", "key": KEY})

    def request(self, action, **kw):
        d = self.detail()
        req = dict(
            op="act",
            action=action,
            key=KEY,
            revision=d["revision"],
            issueRevision=d["issueRevision"],
        )
        if action == "plan":
            req["scope"] = ["model", "viewer"]
        req.update(kw)
        return req

    def act(self, action, **kw):
        self.board.api(self.request(action, **kw))
        self.board.pool.submit(lambda: None).result(15)
        d = self.detail()
        self.assertIsNone(d["error"])
        self.assertIsNone(d["job"])
        self.assertNotIn("approval", d)
        return d

    def test_single_note_and_optional_questions(self):
        original = self.fake.reply
        observed = []

        def stub(system, data):
            obj = original(system, data)
            observed.append(data)
            if "Extract intent" in system:
                return dict(
                    obj,
                    acceptance=[],
                    assumptions=["Keep existing labels."],
                    questions=["Timeout?", "Label?"],
                )
            if "Design a minimal" in system:
                return dict(obj, questions=["Format?"])
            return obj

        self.fake.reply = stub
        d = self.act("plan", scope=["model"], feedback="Etiketi düzelt")
        self.assertEqual(d["stage"], "PLANNED")
        self.assertIn("Keep existing labels.", d["intent"]["assumptions"])
        self.assertEqual(d["intent"]["acceptance"][0]["behavior"], d["intent"]["goal"])
        self.assertEqual(d["intent"]["acceptance"][0]["id"], "AC-1")
        self.assertEqual(d["questions"], ["Timeout?", "Label?", "Format?"])
        self.assertIn("Etiketi düzelt", observed[1]["clarifications"])
        self.assertEqual(list(observed[1]["context"]), ["model"])
        d = self.act("plan", scope=["model"], answers=["", "Kısıtlı"])
        self.assertEqual(d["stage"], "PLANNED")
        self.assertEqual(len(d["dialogue"]), 2)
        self.assertIn("Etiketi düzelt", observed[-1]["clarifications"])
        self.assertIn("Kısıtlı", observed[-1]["clarifications"])
        d = self.act("implement", confirm=True)
        self.assertEqual(list(d["diffs"]), ["model"])
        self.assertFalse(self.run_task.work("viewer").exists())

    def test_empty_plan_retries_once_and_recovers_without_answers(self):
        original = self.fake.reply
        calls = []

        def stub(system, data):
            if "Design a minimal" in system:
                calls.append(data)
                return dict(changes=[], risks=[], questions=["Which repo?"])
            return original(system, data)

        self.fake.reply = stub
        d = self.act("plan", feedback="İlk not")
        self.assertEqual(len(calls), 2)
        self.assertEqual(d["stage"], "QUESTIONS")
        self.assertIsNone(d["plan"])
        self.fake.reply = original
        d = self.act("plan")
        self.assertEqual(d["stage"], "PLANNED")
        self.assertEqual(d["dialogue"], [{"question": "Operatör notu", "answer": "İlk not"}])

    def test_board_approvals_and_resume(self):
        for bad in ([], ["unknown"], ["model", "model"]):
            with self.assertRaises(ValueError):
                self.board.api(self.request("plan", scope=bad))
        d = self.act("plan")
        self.assertEqual(d["stage"], "PLANNED")
        old = self.request("implement", confirm=True)
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.board.api(self.request("implement"))
        self.act("plan", feedback="Adjust")
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.board.api(old)
        self.assertEqual(self.act("implement", confirm=True)["stage"], "PATCHED")
        d = self.act("verify", confirm=True)
        self.assertEqual(d["stage"], "FAILED")
        self.assertTrue(d["failures"])
        self.act("repair", feedback="Correct the label")
        d = self.act("verify", confirm=True)
        self.assertEqual(d["stage"], "REVIEWED")
        self.assertTrue(d["matrix"])
        self.assertTrue(d["drafts"])
        d = self.act("commit", confirm=True)
        self.assertEqual(len(d["commits"]), 2)
        with self.assertRaisesRegex(ValueError, "publication confirmation"):
            self.board.api(
                self.request("publish", confirm=True, confirmation="PUBLISH OTHER-1")
            )
        d = self.act("publish", confirm=True, confirmation="PUBLISH " + KEY)
        self.assertEqual(len(d["prs"]), 2)
        other = Board(self.board.path)
        self.addCleanup(other.pool.shutdown)
        self.assertEqual(other.summary()["tasks"][0]["stage"], "AWAITING_HUMAN_REVIEW")

    def test_jira_refresh_and_list(self):
        data = {"issues": [self.fake.issue], "total": 1}
        with patch("taskpr.services.api", return_value=data) as api:
            rows = self.board.api({"op": "search"})
            self.assertEqual(rows["items"][0]["key"], KEY)
            self.assertFalse(rows["more"])
            self.assertIn("currentUser", api.call_args.args[1])
        self.act("plan")
        old = self.request("plan")
        self.fake.issue["fields"]["summary"] = "New goal"
        self.board.api({"op": "add", "keys": [KEY]})
        self.assertTrue(self.detail()["issueChanged"])
        with self.assertRaisesRegex(ValueError, "changed"):
            self.board.api(old)
        with self.assertRaisesRegex(ValueError, "changed"):
            self.board.api(self.request("implement", confirm=True))
        self.assertFalse(self.act("plan")["issueChanged"])

    def test_busy_and_lock(self):
        hold = threading.Event()
        self.board.pool.submit(hold.wait, 5)
        req = self.request("plan")
        try:
            self.board.api(req)
            self.assertTrue(self.detail()["job"]["pending"])
            with self.assertRaisesRegex(ValueError, "busy"):
                self.board.api(req)
        finally:
            hold.set()

    def test_origin_and_session(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Operator) as server:
            server.key = "example"
            server.origin = f"http://127.0.0.1:{server.server_port}"
            server.page = build()
            server.board = self.board
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:

                def post(key, origin):
                    c = HTTPConnection(*server.server_address, timeout=3)
                    c.request(
                        "POST",
                        "/api/board",
                        json.dumps({"op": "list"}),
                        {"Content-Type": "application/json", "Origin": origin, "X-Office": key},
                    )
                    res = c.getresponse()
                    res.read()
                    c.close()
                    return res.status

                self.assertNotIn(b"__SCENE_SOURCE__", server.page)
                self.assertEqual(post("", server.origin), 403)
                self.assertEqual(post(server.key, "https://example.invalid"), 403)
                self.assertEqual(post(server.key, server.origin), 200)
            finally:
                server.shutdown()

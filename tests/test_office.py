import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from demo import KEY, scenario
from taskpr.office import Handler, emit, tasks


class Office(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / KEY
        self.folder.mkdir()

    def test_timeline(self):
        with scenario(self.root) as (r, fake):
            r.plan()
            r.implement(r.state["approval"])
            r.verify(r.state["approval"])
            events = tasks(r.dir.parent)[0]["events"]
            self.assertEqual(events[-1]["stage"], "FAILED")
            self.assertEqual(events[-1]["repo"], "viewer")
            self.assertEqual(
                [
                    e["repo"]
                    for e in events
                    if e["stage"] == "AGENT" and e["role"] == "engineer"
                ],
                ["model", "viewer"],
            )
            self.assertNotIn(r.state["issue"]["summary"], json.dumps(events))
            self.assertNotIn("approval", json.dumps(events))

    def test_partial_record_and_safe_fields(self):
        emit(self.folder, "AGENT", ["model", "viewer"], 1, "viewer", "engineer")
        (self.folder / "run.lock").touch()
        with (self.folder / "office.jsonl").open("a") as out:
            out.write('{"token":"private"}\n{"incomplete"')
        self.assertTrue(tasks(self.root)[0]["active"])
        self.assertNotIn("private", json.dumps(tasks(self.root)))

    def test_server_read_only(self):
        emit(self.folder, "PLANNED", ["model"])
        (self.folder / "state.json").write_text("SECRET")
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.base = self.root
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(base + "/api/tasks") as resp:
                    self.assertEqual(json.load(resp)[0]["key"], KEY)
                    self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
                with urlopen(base) as resp:
                    self.assertIn(b"Piksel Ofis", resp.read())
                for req in [
                    Request(base + "/api/tasks", method="POST"),
                    Request(base + "/api/tasks", headers={"Host": "other.invalid"}),
                    Request(base + "/" + KEY + "/state.json"),
                ]:
                    with self.assertRaises(HTTPError):
                        urlopen(req)
            finally:
                server.shutdown()

    def test_old_state(self):
        (self.folder / "state.json").write_text(
            json.dumps(
                {
                    "issue": {"secret": "hidden"},
                    "events": [{"stage": "PLANNED", "at": "2026-02-03T12:00:00+00:00"}],
                }
            )
        )
        result = tasks(self.root)
        self.assertEqual(result[0]["events"][0]["stage"], "PLANNED")
        self.assertNotIn("hidden", json.dumps(result))

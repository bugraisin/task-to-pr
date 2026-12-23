"""Run the real OpenCode CLI against a loopback SSE stub, with synthetic records."""

import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from demo import HERE, KEY, scenario


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user = body["messages"][-1]["content"]
        if not isinstance(user, str):
            user = "".join(p.get("text", "") for p in user)
        msg = "Offline example"
        if "\nDATA\n" in user:
            system, raw = user.split("\nDATA\n", 1)
            self.server.count += 1
            msg = json.dumps(self.server.fake.reply(system, json.loads(raw)))
        base = {"id": "offline", "created": 1, "model": body["model"]}
        self.send_response(200)
        if body.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for delta, reason in [
                ({"role": "assistant", "content": msg}, None),
                ({}, "stop"),
            ]:
                chunk = {
                    **base,
                    "object": "chat.completion.chunk",
                    "choices": [{"index": 0, "delta": delta, "finish_reason": reason}],
                }
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {
                        **base,
                        "object": "chat.completion",
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": msg},
                                "finish_reason": "stop",
                            }
                        ],
                    }
                ).encode()
            )


def main():
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server,
        tempfile.TemporaryDirectory() as d,
    ):
        root = Path(d)
        cfg = json.loads((HERE / "examples/opencode.v1.json").read_text())
        cfg["provider"]["internal"]["options"] = {
            "baseURL": f"http://127.0.0.1:{server.server_port}/v1",
            "apiKey": "offline",
        }
        cfg["provider"]["internal"]["models"]["kimi"]["id"] = "demo-model"
        config = root / "config.json"
        config.write_text(json.dumps(cfg))
        server.count = 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with (
            scenario(root) as (run, fake),
            patch.dict(
                os.environ,
                {
                    "OPENCODE_MODEL": "internal/kimi",
                    "OPENCODE_DISABLE_MODELS_FETCH": "true",
                    "OPENCODE_CONFIG": str(config),
                },
            ),
        ):
            server.fake = fake
            run.team.driver = "opencode"
            run.plan()
            run.implement(run.state["approval"])
            run.verify(run.state["approval"])
            assert run.state["stage"] == "FAILED"
            run.repair("Use Kısıtlı")
            run.verify(run.state["approval"])
            assert run.state["stage"] == "REVIEWED"
            print(
                "OpenCode OK",
                KEY,
                server.count,
                "synthetic model requests across 6 roles",
            )
        server.shutdown()


if __name__ == "__main__":
    main()

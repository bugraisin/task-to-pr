"""Exercise the actual urllib adapters over loopback TLS using isolated synthetic data."""

import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from demo import KEY, FakeHTTP, setup
from taskpr.catalog import load
from taskpr.engine import Run
from taskpr.services import api


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.respond(None)

    def do_POST(self):
        self.respond(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

    def respond(self, data):
        _, service, endpoint = self.path.split("/", 2)
        if self.headers.get("Authorization") != "Bearer test-" + service:
            self.send_error(401)
            return
        if endpoint == "redirect":
            self.send_response(302)
            self.send_header("Location", "/JIRA/never-follow")
            self.end_headers()
            return
        result = self.server.fake(service, "/" + endpoint, data)
        raw = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@unittest.skipUnless(
    shutil.which("openssl"), "OpenSSL is required to generate an ephemeral test certificate"
)
class HTTPIntegration(unittest.TestCase):
    def test_verified_local_https(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        ):
            root = Path(tmp)
            cert = root / "test.crt"
            key = root / "key.pem"
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-days",
                    "1",
                    "-subj",
                    "/CN=localhost",
                    "-addext",
                    "subjectAltName=IP:127.0.0.1",
                    "-keyout",
                    str(key),
                    "-out",
                    str(cert),
                ],
                check=True,
                capture_output=True,
            )
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
            server.fake = FakeHTTP()
            server.fake.root = root
            env = {
                "SSL_CERT_FILE": str(cert),
                "KIMI_MODEL": "test",
                "NO_PROXY": "127.0.0.1",
                "no_proxy": "127.0.0.1",
            }
            for s in ["JIRA", "KIMI", "BITBUCKET"]:
                env[s + "_URL"] = f"https://127.0.0.1:{server.server_port}/{s}"
                env[s + "_TOKEN"] = "test-" + s
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch.dict(os.environ, env):
                    with self.assertRaisesRegex(ValueError, "HTTP 302"):
                        api("JIRA", "/redirect")
                    run = Run(load(setup(root)), root / "state", KEY)
                    run.plan()
                    run.implement(run.state["approval"])
                    run.verify(run.state["approval"])
                    run.repair("fix viewer")
                    run.verify(run.state["approval"])
                    run.commit(run.state["approval"])
                    run.publish(run.state["approval"], lambda *_: True)
                    self.assertEqual(run.state["stage"], "AWAITING_HUMAN_REVIEW")
                    self.assertEqual(len(server.fake.prs), 2)
            finally:
                server.shutdown()

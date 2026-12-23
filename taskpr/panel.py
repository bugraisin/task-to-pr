"""Local operator UI. All controller requests require this process's launch credential."""

import json
import secrets
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path

from .board import human_error
from .office import PAGE, Handler
from .settings import Console

WEB = Path(__file__).parent / "web"


def build():
    screen = (WEB / "panel.html").read_text(encoding="utf8")
    office = PAGE.read_text(encoding="utf8")
    pos = office.rfind("      mode(")
    if pos < 0:
        raise ValueError("Missing animation entry")
    office = (
        office[:pos]
        + """
      function sync(e){
        if(e.source!==parent||e.data?.kind!=='taskpr-scene')return;
        const list=e.data.items;
        events=list;index=Math.max(0,events.length-1); playing=false;
        signal=e.data.status; nightMode=!!e.data.night;freeze=!!e.data.stopped;
        changeRole(roles.indexOf(e.data.role));
        showPerson();
      }
      addEventListener('message',sync);
      parent.postMessage({kind:'office-ready'},'*');
      requestAnimationFrame(animate);
    </script></body></html>"""
    )
    office = office.replace(
        "</head>",
        """<style>
    html,body{overflow:hidden;background:#151719}main{padding:0;max-width:none}
    header,.info,#notice,.controls,.events,.note{display:none}.grid,.scene{display:block;border:0;border-radius:0}
    .plate{font-size:clamp(7px,1.65vw,18px);padding:.28em .55em;gap:4px}.plate i{width:.5em;height:.5em}
    .plate:not(.active){border-color:#ffffff40;background:#242530f5}
    #world{max-width:calc(100vh * 616 / 346);margin:auto}
    #room{height:100vh;display:flex;align-items:center}
    @media(max-width:510px){.plate i{display:none}.plate{padding:1px 3px}}
    </style></head>""",
    )
    page = screen.replace(
        "__SCENE_SOURCE__", json.dumps(office, ensure_ascii=False).replace("<", "\\u003c")
    )
    return page.replace(
        "/*SETTINGS_JS*/", (WEB / "settings.js").read_text(encoding="utf8")
    ).encode()


class Operator(Handler):
    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def reply(self, body, status=200, html=False):
        data = body if html else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header(
            "Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-src 'self' about:; img-src data:; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.local() or self.path != "/":
            return self.reply({}, 404)
        self.reply(self.server.page, html=True)

    def do_POST(self):
        if (
            not self.local()
            or self.path != "/api/board"
            or self.headers.get("Origin") != self.server.origin
            or self.headers.get_content_type() != "application/json"
            or not secrets.compare_digest(
                self.headers.get("X-Office", "").encode(), self.server.key.encode()
            )
        ):
            return self.reply({"error": "Oturum geçersiz. Ofisi açan bağlantıyı kullan."}, 403)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 512000:
                raise ValueError("Invalid request size")
            payload = json.loads(self.rfile.read(length))
            if self.server.board is None:
                return self.reply({"error": self.server.problem}, 409)
            result = self.server.board.api(payload)
        except Exception as exc:
            return self.reply({"error": human_error(exc)}, 409)
        self.reply(result)


def serve(config, port, open_browser=True):
    with ThreadingHTTPServer(("127.0.0.1", port), Operator) as server:
        server.origin = f"http://127.0.0.1:{server.server_port}"
        server.key = secrets.token_urlsafe(32)
        server.page = build()
        server.board = Console(config)
        url = server.origin + "/#session=" + server.key
        print("Piksel Ofis • Kişisel oturum bağlantısını paylaşma.", flush=True)
        print(url, flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.board.board:
                server.board.board.pool.shutdown(wait=True)

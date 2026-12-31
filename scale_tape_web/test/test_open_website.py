"""The one-click app without a scale or a window:
python3 scale_tape_web/test/test_open_website.py"""
import http.client
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import open_website as app

got = []


class Scale(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        got.append((self.path, body, self.headers.get("X-Scale")))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"moved")

    def log_message(self, *_):
        pass


def serve(server):
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


app.PORT = serve(app.Website(("127.0.0.1", 0), app.Handler))
page = http.client.HTTPConnection("127.0.0.1", app.PORT, timeout=5)


def post(headers={}):
    page.request("POST", "/api/move", b"value=5", {"X-Scale": "1", **headers})
    answer = page.getresponse()
    return answer.status, answer.read()


assert post()[0] == 502                             # scale not found yet
app.Handler.scale = f"127.0.0.1:{serve(HTTPServer(('127.0.0.1', 0), Scale))}"
assert post() == (200, b"moved")
assert got == [("/api/move", b"value=5", "1")]
assert post({"Host": "other.example"})[0] == 403    # another web site
assert len(got) == 1
try:
    app.Website(("127.0.0.1", app.PORT), app.Handler)
    raise AssertionError("two copies on one port")
except OSError:
    pass
print("all website app tests passed")

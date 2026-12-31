"""Opens the calibrator's website on this computer, with the camera.

    python3 open_website.py                  finds the calibrator by itself
    python3 open_website.py 192.168.4.1      or give its address

Browsers only allow a camera on https:// or localhost, and the ESP8266 is too
small for https. So this passes the ESP8266's page on as http://localhost:8765.
Keep it running while you use the page; Ctrl+C ends it.
"""
import http.client
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from find_calibrator import find, my_network

PORT = 8765    # always the same, so the browser remembers the camera permission


class Handler(BaseHTTPRequestHandler):
    scale = None    # address of the calibrator

    def pass_on(self):
        # Another web site must not reach the scale through this computer
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return self.send_error(403)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        headers = {k: self.headers[k] for k in ("X-Scale", "Content-Type")
                   if k in self.headers}
        connection = http.client.HTTPConnection(self.scale, timeout=2)
        try:
            connection.request(self.command, self.path, body or None, headers)
            answer = connection.getresponse()
            status, kept, data = answer.status, answer.headers, answer.read()
        except (OSError, http.client.HTTPException):
            status, kept = 502, {"Content-Type": "application/json"}
            data = b'{"error":"The scale does not answer. Is it on, and in the same Wi-Fi?"}'
        finally:
            connection.close()
        try:
            self.send_response(status)
            for key in ("Content-Type", "Cache-Control"):
                if key in kept:
                    self.send_header(key, kept[key])
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except ConnectionError:
            pass    # the page did not wait for the answer

    do_GET = do_POST = pass_on

    def log_message(self, *_):
        pass


def main():
    if len(sys.argv) > 1:
        Handler.scale = sys.argv[1]
    else:
        print("Looking for the calibrator ...")
        try:
            found = find(my_network())
        except OSError:
            sys.exit("This computer is not connected to a network.")
        if not found:
            sys.exit("Not found. Join the calibrator's hotspot ScaleCalibrate, or the "
                     "Wi-Fi it is in, and try again.")
        Handler.scale = found[0]
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is in use. Is this already running in another window?")
    print(f"Calibrator at {Handler.scale}. Open http://localhost:{PORT}  (Ctrl+C ends)")
    webbrowser.open(f"http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

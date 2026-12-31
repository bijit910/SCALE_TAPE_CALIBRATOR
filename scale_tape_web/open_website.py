"""Opens the calibrator's website on this computer, with the camera.

    python3 open_website.py                  finds the calibrator by itself
    python3 open_website.py 192.168.4.1      or give its address

Browsers only allow a camera on https:// or localhost, and the ESP8266 is too
small for https. So this passes the ESP8266's page on as http://localhost:8765
for as long as its window is open. build_apps.sh makes the one-click apps of it.
"""
import http.client
import os
import signal
import sys
import threading
import time
import tkinter as tk
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tkinter import messagebox

from find_calibrator import search

PORT = 8765    # always the same, so the browser remembers the camera permission
URL = f"http://localhost:{PORT}"
NAME = "ScaleCalibrate"
FOLDER = os.path.dirname(os.path.abspath(__file__))


class Handler(BaseHTTPRequestHandler):
    scale = None                # address of the calibrator
    answered = float("-inf")    # when it last answered

    server_version = NAME
    protocol_version = "HTTP/1.1"    # one connection for all requests of the page
    disable_nagle_algorithm = True

    def pass_on(self):
        # Another web site must not reach the scale through this computer
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return self.send_error(403)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        headers = {k: self.headers[k] for k in ("X-Scale", "Content-Type")
                   if k in self.headers}
        try:
            status, kept, data = ask(self.scale, self.command, self.path, body, headers)
            if status == 200:
                Handler.answered = time.monotonic()
        except (OSError, http.client.HTTPException):
            status, kept = 502, {"Content-Type": "application/json"}
            data = b'{"error":"The scale does not answer. Is it on, and in the same Wi-Fi?"}'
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


class Website(ThreadingHTTPServer):
    # On Windows this would let two programs use the same port
    allow_reuse_address = os.name != "nt"


def ask(address, method, path, body=None, headers={}):
    if address is None:
        raise OSError("not found yet")
    connection = http.client.HTTPConnection(address, timeout=2)
    try:
        connection.request(method, path, body or None, headers)
        answer = connection.getresponse()
        return answer.status, answer.headers, answer.read()
    finally:
        connection.close()


def keep_finding(given):
    """Look for the scale at the start and whenever it has been silent."""
    while True:
        if time.monotonic() - Handler.answered > 5:
            try:
                if given:
                    ask(given, "GET", "/api/network")    # not status: that keeps the motor going
                found = [given] if given else search()
            except (OSError, http.client.HTTPException):
                found = []
            if found:
                Handler.scale, Handler.answered = found[0], time.monotonic()
        time.sleep(1)


def already_running():
    """Another copy has the port: show its page instead of starting again."""
    try:
        status, headers, _ = ask(f"127.0.0.1:{PORT}", "GET", "/")
        ours = headers.get("Server", "").startswith(NAME)
    except (OSError, http.client.HTTPException):
        ours = False
    if not ours:
        messagebox.showerror("EMC Scale Tape Calibrator", f"Another program is using port {PORT}. "
                             "Close it, or restart the computer, and try again.")
    elif status == 200:
        webbrowser.open(URL)
    else:
        messagebox.showinfo("EMC Scale Tape Calibrator", "This is already open in another window, "
                            "which is still looking for the scale.")


def window(root):
    INK, SKY, PEACH = "#1b2a45", "#dfe8f6", "#ffb088"
    root.configure(bg=SKY, padx=28, pady=24)
    root.resizable(False, False)
    logo = os.path.join(FOLDER, "icon", "logo.png")
    if os.path.exists(logo):
        root.logo = tk.PhotoImage(file=logo).subsample(2)    # Tk needs it kept
        tk.Label(root, image=root.logo, bg=SKY).pack(anchor="w", pady=(0, 12))
    state = tk.Label(root, bg=SKY, fg=INK, font=("TkDefaultFont", 14, "bold"))
    hint = tk.Label(root, bg=SKY, fg=INK, justify="left", anchor="nw",
                    width=52, height=4)
    row = tk.Frame(root, bg=SKY)
    look = dict(fg=INK, activeforeground=INK, relief="flat", bd=0, padx=18, pady=9,
                highlightthickness=2, highlightbackground=SKY, highlightcolor=INK)
    website = tk.Button(row, text="Open website", bg=PEACH, activebackground="#ffc4a5",
                        command=lambda: webbrowser.open(URL), **look)
    leave = tk.Button(row, text="Quit", bg="#c9d7ee", activebackground="#d8e3f5",
                      command=root.destroy, **look)
    state.pack(anchor="w")
    hint.pack(anchor="w", pady=(8, 12))
    row.pack(anchor="w")
    website.pack(side="left")
    leave.pack(side="left", padx=8)

    def update(opened=False):
        # 14 s: 5 of silence and one long search
        connected = time.monotonic() - Handler.answered < 14
        state.config(text="Scale connected" if connected else "Looking for the scale…")
        hint.config(text=(
            f"The website is at {URL}\nPress Show camera there to see the scale.\n"
            "Keep this window open while you use it." if connected else
            "Switch the scale on, and connect this computer to its\n"
            "hotspot ScaleCalibrate or to the Wi-Fi the scale is in.\n"
            "The website then opens by itself."))
        website.config(state="normal" if connected else "disabled")
        if connected and not opened:
            webbrowser.open(URL)
        root.after(300, update, opened or connected)
    update()


def main():
    if getattr(sys, "frozen", False) and os.name != "nt":
        # The browser must not get the libraries packed into this app
        original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if original:
            os.environ["LD_LIBRARY_PATH"] = original
    signal.signal(signal.SIGINT, signal.SIG_DFL)    # Ctrl+C in a terminal
    root = tk.Tk(className=NAME)
    root.title("EMC Scale Tape Calibrator")
    icon = os.path.join(FOLDER, "icon", "icon.png")
    if os.path.exists(icon):    # the script also works without the folder
        root.iconphoto(True, tk.PhotoImage(file=icon))
    try:
        server = Website(("127.0.0.1", PORT), Handler)
    except OSError:
        root.withdraw()
        return already_running()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=keep_finding, args=(sys.argv[1] if len(sys.argv) > 1 else None,),
                     daemon=True).start()
    window(root)
    root.mainloop()


if __name__ == "__main__":
    main()

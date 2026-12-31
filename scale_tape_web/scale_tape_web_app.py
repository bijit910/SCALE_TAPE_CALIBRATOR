"""The desktop app for a board with scale_tape_web.ino.

Works by USB cable, or over Wi-Fi when no board is plugged in, also while the
website is open: the board owns the move, the app only asks and shows. The
calibration is in motion.h, not here.
"""
import csv
import functools
import http.client
import json
import math
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.parse
from datetime import datetime
from tkinter import ttk, messagebox

import cv2
import serial
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageTk
from serial.tools import list_ports

from find_calibrator import search

# ============================================================
# Devices  (found by USB ID, so the port or camera number may change)
# ============================================================
SERIAL_USB_ID = (0x10C4, 0xEA60)    # CP2102 USB chip on the ESP8266 board
BAUD_RATE = 115200

# Genesys Logic, Inc. Camera (05e3:0510)
CAMERA_DEVICE = "/dev/v4l/by-id/usb-05e3_USB2.0_UVC_PC_Camera-video-index0"

# Next to the program, or next to this script
LOG_DIR = os.path.join(
    os.path.dirname(os.path.abspath(
        sys.executable if getattr(sys, "frozen", False) else __file__)),
    "calibration_logs")


def open_serial():
    for port in list_ports.comports():
        if (port.vid, port.pid) == SERIAL_USB_ID:
            # exclusive: a second copy of the app must not share the motor
            return serial.Serial(port.device, BAUD_RATE, timeout=0.5, exclusive=True)
    return None


# ============================================================
# LINK TO THE BOARD
# ============================================================
class Link(threading.Thread):
    """The only thread that talks to the board, one command at a time."""

    def __init__(self):
        super().__init__(daemon=True)
        self.running = True
        self.ask = None          # function: command -> answer, while connected
        self.close = lambda: None
        self.where = ""          # "USB" or the address
        self.status = None       # latest answer, None without contact
        self.refusal = None      # why a command was not done; the window shows it
        self.my_move = None      # number of the last move started from here
        self.commands = queue.Queue()
        self.stop_wanted = threading.Event()

    def send(self, command):
        if self.status is None:
            self.refusal = "The scale is not connected."
        else:
            self.commands.put(command)

    def stop(self):
        self.stop_wanted.set()
        self.commands.put("status")    # wakes the thread up

    def forget_commands(self):
        while not self.commands.empty():
            self.commands.get_nowait()

    def run(self):
        while self.running or self.stop_wanted.is_set():
            command = "status"
            try:
                if self.ask is None:
                    self.connect()
                    if self.ask is None:
                        self.stop_wanted.clear()    # without contact it stops by itself
                        time.sleep(1)
                        continue
                if not self.stop_wanted.is_set():
                    try:
                        command = self.commands.get(timeout=0.15)
                    except queue.Empty:
                        pass
                if self.stop_wanted.is_set():    # before anything still waiting
                    self.forget_commands()
                    command = "stop"
                answer = self.ask(command)
            except (OSError, ValueError, http.client.HTTPException) as e:
                if command != "status":
                    self.refusal = (f"No answer to '{command}'. Without contact the scale "
                                    "stops by itself after 3 seconds.")
                print(f"Contact lost: {e}")
                self.close()
                self.ask = self.status = None
                self.forget_commands()    # must not happen later, unexpectedly
                continue
            if command == "stop":
                self.stop_wanted.clear()
            if "error" in answer:
                self.refusal = answer["error"]
            else:
                self.status = answer
                if command.split()[0] in ("move", "resume", "again"):
                    self.my_move = answer["move"]
        self.close()

    def connect(self):
        port = open_serial()
        if port is not None:
            for _ in range(3):    # opening the port may restart the board
                try:
                    self.status = self.ask_usb(port, "status")
                except (OSError, ValueError):
                    continue
                self.ask = lambda command: self.ask_usb(port, command)
                self.close, self.where = port.close, "USB"
                return
            port.close()
            print("The board on USB does not answer: is scale_tape_web.ino on it?")
        addresses = search()
        if addresses:
            self.status = self.ask_web(addresses[0], "status")
            self.ask = lambda command: self.ask_web(addresses[0], command)
            self.close, self.where = lambda: None, addresses[0]

    @staticmethod
    def ask_usb(port, command):
        port.reset_input_buffer()
        port.write(f"{command}\n".encode())
        end = time.monotonic() + 1.2
        while time.monotonic() < end:
            line = port.readline().strip()
            if line.startswith(b"{"):    # else a message of the board
                return json.loads(line)
        raise OSError("no answer by USB")

    @staticmethod
    def ask_web(address, command):
        name, _, value = command.partition(" ")
        connection = http.client.HTTPConnection(address, timeout=2)
        try:
            if name == "status":
                connection.request("GET", "/api/status")
            else:
                connection.request("POST", f"/api/{name}",
                                   urllib.parse.urlencode({"value": value}),
                                   {"X-Scale": "1", "Content-Type":
                                    "application/x-www-form-urlencoded"})
            return json.loads(connection.getresponse().read())
        finally:
            connection.close()


# ============================================================
# THEME  (soft panels on a plain background)
# ============================================================
DEFAULT_THEME = "dark"    # theme at startup: "light" or "dark"

THEMES = {
    "dark": dict(
        SKY=("#17120F", "#100C0A"), GLASS="#211915", EDGE=.16, SHADOW=.40,
        TEXT="#FFF7F0", MUTED="#D3C2B5", ACCENT="#F2B680", ON_ACCENT="#2C1605",
        FIELD="#17110E", FIELD_EDGE="#7D6557", TRACK="#46372D",
        DANGER="#FF8A7A", ON_DANGER="#3B0703", SOFT="#FFFFFF", SOFT_AMOUNT=.10,
        VIEW="#0D0907"),
    "light": dict(
        SKY=("#F7F2ED", "#EFE7DF"), GLASS="#FFFFFF", EDGE=.95, SHADOW=.12,
        TEXT="#24160D", MUTED="#54402F", ACCENT="#7B4A22", ON_ACCENT="#FFFFFF",
        FIELD="#FFFBF8", FIELD_EDGE="#9C8270", TRACK="#E2D3C7",
        DANGER="#B3261E", ON_DANGER="#FFFFFF", SOFT="#7B4A22", SOFT_AMOUNT=.14,
        VIEW="#2B211A"),
}


def mix(a, b, t):
    """The colour t (0..1) of the way from a to b."""
    return "#%02x%02x%02x" % tuple(
        round(x + (y - x) * t)
        for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


def set_theme(name, old=None, t=1.0):
    """Make the theme's colours available as TEXT, ACCENT, FIELD, ...

    With `old` (earlier colours): only t of the way from those to the theme.
    """
    globals().update({
        key: mix(old[key], value, t) if old and isinstance(value, str) else value
        for key, value in THEMES[name].items()})


set_theme(DEFAULT_THEME)


# ============================================================
# ANIMATION
# ============================================================
def animations_wanted():
    """False if animations are switched off in the desktop's settings."""
    env = {k: v for k, v in os.environ.items()
           if k != "LD_LIBRARY_PATH"}    # the packaged app's libraries break gsettings
    try:
        return subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
            capture_output=True, text=True, timeout=2, env=env
        ).stdout.strip() != "false"
    except (OSError, subprocess.TimeoutExpired):    # not GNOME
        return True


ANIMATE = animations_wanted()


def animate(widget, key, ms, step):
    """Call step(t) with t going 0 -> 1 in ms, fast first, then slowing down.

    A new animation with the same key replaces the running one.
    """
    jobs = widget.__dict__.setdefault("animations", {})
    if key in jobs:
        widget.after_cancel(jobs.pop(key))
    start = time.perf_counter()

    def frame():
        passed = (time.perf_counter() - start) * 1000
        t = passed / ms if ANIMATE and passed < ms else 1.0
        jobs.pop(key, None)
        step(1 - (1 - t) ** 3)
        if t < 1:    # booked after the work, so slow frames still get drawn
            jobs[key] = widget.after(10, frame)

    frame()


FONT_FAMILY = "TkDefaultFont"    # replaced by the best installed font at startup


def pick_font():
    global FONT_FAMILY
    installed = set(tkfont.families())
    for name in ("Inter", "Adwaita Sans", "Segoe UI", "Roboto",
                 "Noto Sans", "Open Sans", "DejaVu Sans"):
        if name in installed:
            FONT_FAMILY = name
            return


def font(px, weight="normal"):
    return (FONT_FAMILY, -px, weight)


@functools.lru_cache(maxsize=256)
def rounded_mask(w, h, radius, line=0):
    """Smooth rounded rectangle; only its outline if `line` is given."""
    k = 3
    mask = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, w * k - 1, h * k - 1), radius * k,
        fill=None if line else 255, outline=255, width=max(1, round(line * k)))
    return mask.resize((w, h), Image.LANCZOS)


def paint(img, box, radius, color, amount=1.0, line=0):
    """Paint a see-through rounded rectangle onto img."""
    x, y, w, h = box
    mask = rounded_mask(w, h, radius, line)
    if amount < 1:
        mask = mask.point(lambda v: int(v * amount))
    img.paste(color, (x, y, x + w, y + h), mask)


def draw_backdrop(w, h, cards, wells):
    """Plain background with a soft panel for every card."""
    fade = Image.linear_gradient("L").resize((w, h))
    img = Image.composite(Image.new("RGB", (w, h), SKY[1]),
                          Image.new("RGB", (w, h), SKY[0]), fade)

    shadow = Image.new("L", (max(1, w // 8), max(1, h // 8)), 0)
    for x, y, cw, ch in cards:
        ImageDraw.Draw(shadow).rectangle(
            (x // 8, y // 8 + 1, (x + cw) // 8, (y + ch) // 8 + 1),
            fill=int(255 * SHADOW))
    shadow = shadow.filter(ImageFilter.GaussianBlur(2)).resize((w, h), Image.BICUBIC)
    img.paste("#000000", (0, 0, w, h), shadow)

    for x, y, cw, ch in cards:
        paint(img, (x, y, cw, ch), 22, GLASS)
        light = Image.linear_gradient("L").resize((cw, ch)).point(
            lambda v: int(EDGE * (255 - .8 * v)))    # edge is brighter at the top
        img.paste("#FFFFFF", (x, y, x + cw, y + ch), ImageChops.multiply(
            rounded_mask(cw, ch, 22, 1.4), light))
    for box, color, edge in wells:
        paint(img, box, 12, globals()[color])
        if edge:
            paint(img, box, 12, globals()[edge], line=1.2)
    return img


class GlassButton(tk.Canvas):
    """Rounded button that fades between its looks."""

    def __init__(self, parent, text, command, kind="soft"):
        super().__init__(parent, bd=0, highlightthickness=0, takefocus=1,
                         cursor="hand2")
        self.text, self.command, self.kind = text, command, kind
        self.enabled, self.look, self.focused = True, "normal", False
        self.visible = True
        self.looks = {}         # look: (picture, text colour)
        self.shown = None       # what is on screen now, also halfway a fade
        self.picture = self.create_image(0, 0, anchor="nw")
        self.label = self.create_text(0, 0)
        for event, look in (("<Enter>", "hover"), ("<Leave>", "normal"),
                            ("<ButtonPress-1>", "press")):
            self.bind(event, lambda _e, k=look: self.show(
                k, 60 if k == "press" else 150))
        self.bind("<ButtonRelease-1>", self.released)
        self.bind("<Return>", lambda _e: self.press())
        self.bind("<space>", lambda _e: self.press())
        self.bind("<FocusIn>", lambda _e: self.set_focus(True))
        self.bind("<FocusOut>", lambda _e: self.set_focus(False))

    def paint(self, behind):
        """Make all looks, over the part of the window behind the button."""
        w, h = behind.size
        fill, amount, fg = {
            "accent": (ACCENT, .94, ON_ACCENT),
            "danger": (DANGER, .94, ON_DANGER),
            "soft": (SOFT, SOFT_AMOUNT, TEXT)}[self.kind]
        under = "#%02x%02x%02x" % behind.getpixel((w // 2, h // 2))
        self.looks = {"gone": (behind, under)}
        for look, extra, inset in (("normal", 0, 0), ("hover", .14, 0),
                                   ("press", .22, 1), ("off", 0, 0)):
            img = behind.copy()
            box = (inset, inset, w - 2 * inset, h - 2 * inset)    # pressed: smaller
            if look == "off":
                paint(img, box, h // 2, SOFT, .08)
            else:
                paint(img, box, h // 2, fill, amount)
                paint(img, box, h // 2, TEXT if self.kind == "soft" else fg, extra)
            paint(img, box, h // 2, "#FFFFFF", .35, line=1.2)
            self.looks[look] = (img, MUTED if look == "off" else fg)
        if self.shown and self.shown[0].size != (w, h):
            self.shown = None
        self.configure(width=w, height=h)
        self.coords(self.label, w // 2, h // 2)
        self.itemconfig(self.label, text=self.text, font=font(14, "bold"))

    def goal(self):
        return self.looks["gone" if not self.visible else
                          self.look if self.enabled else "off"]

    def fade(self):
        """A step function from what is on screen now to the wanted look."""
        start = self.shown or self.goal()

        def step(t):
            goal = self.goal()
            self.shown = (Image.blend(start[0], goal[0], t), mix(start[1], goal[1], t))
            self.image = ImageTk.PhotoImage(self.shown[0])
            self.itemconfig(self.picture, image=self.image)
            self.itemconfig(self.label, fill=self.shown[1])
            self.itemconfig("focus", fill=self.shown[1])
        return step

    def show(self, look, ms=150):
        self.look = look
        if not self.looks:
            return
        if "theme" not in getattr(self.master, "animations", {}):
            animate(self, "look", ms, self.fade())    # else the theme fade does it
        self.delete("focus")
        if self.focused and self.enabled:    # from the keyboard: never animated
            w, h = self.shown[0].size
            self.create_line(w // 4, h - 7, w - w // 4, h - 7, fill=self.shown[1],
                             width=2, tags="focus")

    def set_visible(self, visible, ms):
        self.visible = visible
        self.show("normal", ms)

    def set_enabled(self, enabled):
        if enabled != self.enabled:
            self.enabled = enabled
            self.configure(cursor="hand2" if enabled else "",
                           takefocus=1 if enabled else 0)
            self.show(self.look)

    def set_focus(self, focused):
        self.focused = focused
        self.show(self.look)

    def released(self, event):
        inside = (0 <= event.x < self.winfo_width()
                  and 0 <= event.y < self.winfo_height())
        self.show("hover" if inside else "normal")
        if inside:
            self.press()

    def press(self):
        if self.enabled:
            self.command()


# ============================================================
# MAIN APPLICATION
# ============================================================
class StepperControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EMC Scale Tape Calibrator")
        logo = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "icon", "logo.png"))
        self.logo = ImageTk.PhotoImage(logo.convert("RGBA").resize((67, 40), Image.LANCZOS))
        self.root.geometry("1280x740")
        self.root.minsize(1120, 680)
        pick_font()
        self.theme = DEFAULT_THEME
        self.running = True

        self.link = Link()
        self.last = {"state": "idle", "move": 0, "returning": False,
                     "lostContact": False, "desired": 0, "commanded": 0,
                     "position": 0, "progress": 0}    # what the board said last
        self.message = "Each move starts from where the scale is now"
        self.said = {}                # text last faded in, by item name
        self.progress = self.progress_goal = 0.0
        self.stopped_shown = False
        self.reading_data = []

        # Labels double as the CSV column names: keep them unchanged
        self.fields = [
            {"label": name, "var": tk.StringVar()}
            for name in ("Name:", "Sl. No.:", "Model / Type No.:", "Sensor:",
                         "Location:", "Code No.:", "Make:", "Range:",
                         "Resolution:", "Cal by:")
        ]
        self.std_reading_var = tk.StringVar()
        self.duc_reading_var = tk.StringVar()

        self.canvas = tk.Canvas(root, bd=0, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.build_widgets()
        self.apply_colors()
        self.view = (0, 0, 40, 30)
        self.drawn_size = None
        self.pending_draw = None
        self.canvas.bind("<Configure>", self.resized)

        # Camera
        self.cap = cv2.VideoCapture(CAMERA_DEVICE, cv2.CAP_V4L2)
        if not self.cap.isOpened():
            print("Camera not found or busy")
        self.frame = None
        self.shown_frame = None
        self.video_thread = threading.Thread(target=self.capture_frames, daemon=True)
        self.video_thread.start()
        self.link.start()

        self.root.update_idletasks()
        self.draw()
        self.update_video_feed()
        self.update_status()

    # ------------------------------------------------------------------
    # Widgets
    # ------------------------------------------------------------------
    def build_widgets(self):
        c = self.canvas

        def entry(var=None, size=15):
            e = tk.Entry(c, textvariable=var, font=font(size), relief=tk.FLAT,
                         bd=0, highlightthickness=0)
            e.bind("<FocusIn>", lambda _e: self.draw_focus(e))
            e.bind("<FocusOut>", lambda _e: self.canvas.delete("focus"))
            return e

        # Created in reading order, which is also the Tab key order
        self.theme_button = GlassButton(c, "Light theme", self.toggle_theme)
        self.submit_button = GlassButton(c, "Submit Data", self.submit_data, "accent")
        self.resume_button = GlassButton(c, "Resume", self.resume, "accent")
        self.again_button = GlassButton(c, "Start again", self.start_again)
        self.distance_entry = entry(size=18)
        self.distance_entry.bind("<Return>", lambda _e: self.send_distance())
        self.send_button = GlassButton(c, "Move", self.send_distance, "accent")
        self.stop_button = GlassButton(c, "STOP", self.send_stop, "danger")
        self.std_entry = entry(self.std_reading_var, size=14)
        self.use_std_button = GlassButton(c, "Use", self.use_current_as_std)
        self.duc_entry = entry(self.duc_reading_var, size=14)
        self.add_button = GlassButton(c, "Add reading", self.add_reading, "accent")

        self.table = tk.Frame(c)
        self.data_grid = ttk.Treeview(
            self.table, columns=("sl_no", "std_reading", "duc_reading"),
            show="headings", height=1)
        for col, text, width in (("sl_no", "Sl. No.", 60),
                                 ("std_reading", "Std Reading", 90),
                                 ("duc_reading", "DUC Reading", 90)):
            self.data_grid.heading(col, text=text)
            self.data_grid.column(col, width=width, minwidth=50, anchor="center",
                                  stretch=col != "sl_no")
        scrollbar = ttk.Scrollbar(self.table, orient="vertical",
                                  command=self.data_grid.yview)

        def scrolled(first, last):    # show the scrollbar only when needed
            if float(first) <= 0 and float(last) >= 1:
                scrollbar.pack_forget()
            else:
                scrollbar.pack(side=tk.RIGHT, fill="y", padx=(4, 0),
                               before=self.data_grid)
            scrollbar.set(first, last)

        self.data_grid.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.data_grid.configure(yscrollcommand=scrolled)

        for field in self.fields:
            field["entry"] = entry(field["var"])
        self.entries = [self.distance_entry, self.std_entry, self.duc_entry,
                        *(f["entry"] for f in self.fields)]

        style = ttk.Style()
        style.theme_use("default")
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Treeview", font=font(14), rowheight=28,
                        borderwidth=0, relief="flat")
        style.configure("Treeview.Heading", font=font(12, "bold"), relief="flat",
                        padding=5)
        style.layout("Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})]})])
        style.configure("Vertical.TScrollbar", borderwidth=0, relief="flat",
                        troughrelief="flat", arrowsize=8, width=8)

    def apply_colors(self):
        self.canvas.configure(bg=SKY[1])
        for role in ("TEXT", "MUTED", "ACCENT"):    # texts are tagged with their colour
            self.canvas.itemconfig(role, fill=globals()[role])
        self.table.configure(bg=FIELD)
        for e in self.entries:
            e.configure(bg=FIELD, fg=TEXT, insertbackground=ACCENT,
                        selectbackground=ACCENT, selectforeground=ON_ACCENT)
        style = ttk.Style()
        style.configure("Treeview", background=FIELD, fieldbackground=FIELD,
                        foreground=TEXT)
        style.map("Treeview", background=[("selected", ACCENT)],
                  foreground=[("selected", ON_ACCENT)])
        style.configure("Treeview.Heading", background=FIELD, foreground=MUTED)
        style.map("Treeview.Heading", background=[("active", FIELD)])
        style.configure("Vertical.TScrollbar", background=TRACK, troughcolor=FIELD)

    def toggle_theme(self):
        """Fade the whole window to the other theme."""
        self.theme = "light" if self.theme == "dark" else "dark"
        self.theme_button.text = ("Light theme" if self.theme == "dark"
                                  else "Dark theme")
        old, old_backdrop = {k: globals()[k] for k in THEMES[self.theme]}, self.backdrop
        set_theme(self.theme)
        new_backdrop = draw_backdrop(*old_backdrop.size, self.cards, self.wells)
        fades = []
        for widget, box in self.buttons:
            animate(widget, "look", 0, lambda t: None)    # end its own fade
            widget.paint(new_backdrop.crop(box))
            fades.append(widget.fade())

        def step(t):
            set_theme(self.theme, old, t)
            self.backdrop = Image.blend(old_backdrop, new_backdrop, t)
            self.backdrop_image.paste(self.backdrop)
            self.apply_colors()
            for fade in fades:
                fade(t)
            self.progress_drawn = None
            self.draw_progress(self.progress)
            if self.canvas.find_withtag("focus"):
                self.draw_focus(self.focused)
            self.canvas.update_idletasks()    # draw this frame now

        animate(self.canvas, "theme", 300, step)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def resized(self, event):
        if (event.width, event.height) != self.drawn_size:
            if self.pending_draw:
                self.root.after_cancel(self.pending_draw)
            self.pending_draw = self.root.after(60, self.draw)

    def text(self, x, y, text, size, color="TEXT", weight="normal", anchor="nw"):
        return self.canvas.create_text(x, y, text=text, font=font(size, weight),
                                       fill=globals()[color], anchor=anchor,
                                       tags=color)

    def say(self, name, text, key=None):
        """Set a text; fade it in if the key (normally the text) is new."""
        item = getattr(self, name)
        self.canvas.itemconfig(item, text=text)
        key = key or text
        if self.said.get(name) == key:
            return
        self.said[name] = key
        role = self.canvas.gettags(item)[0]
        under = "#%02x%02x%02x" % self.backdrop.getpixel(
            tuple(map(int, self.canvas.coords(item))))
        animate(self.canvas, name, 180, lambda t: self.canvas.itemconfig(
            getattr(self, name), fill=mix(under, globals()[role], t)))

    def draw(self):
        self.pending_draw = None
        c = self.canvas
        w, h = max(c.winfo_width(), 1120), max(c.winfo_height(), 680)
        self.drawn_size = (c.winfo_width(), c.winfo_height())
        animate(c, "theme", 0, lambda t: set_theme(self.theme))    # end a theme fade
        self.apply_colors()
        c.delete("all")
        self.wells, self.boxes, self.buttons = [], {}, []

        def button(widget, x, y, bw, bh=36):
            item = c.create_window(x, y, window=widget, anchor="nw",
                                   width=bw, height=bh)
            self.buttons.append((widget, (x, y, x + bw, y + bh)))
            return item

        def field(entry, label, x, y, fw, fh=36):
            self.text(x + 4, y, label, 12, "MUTED")
            box = self.boxes[entry] = (x, y + 18, fw, fh)
            self.wells.append((box, "FIELD", "FIELD_EDGE"))
            c.create_window(x + 9, y + 18 + fh // 2, window=entry, anchor="w",
                            width=fw - 18)

        margin, gap, pad = 24, 18, 20
        top, strip = 84, 186
        mid = h - top - gap - strip - margin
        inner = w - 2 * margin - 2 * gap
        cam_w, mot_w = int(inner * .36), int(inner * .32)
        read_w = inner - cam_w - mot_w
        cam_x = margin
        mot_x = cam_x + cam_w + gap
        read_x = mot_x + mot_w + gap
        strip_y = top + mid + gap
        self.cards = [(cam_x, top, cam_w, mid), (mot_x, top, mot_w, mid),
                      (read_x, top, read_w, mid),
                      (margin, strip_y, w - 2 * margin, strip)]

        # Top bar
        self.canvas.create_image(margin, 46, image=self.logo, anchor="w")
        self.text(margin + 81, 46, "EMC Scale Tape Calibrator", 25, weight="bold",
                  anchor="w")
        button(self.submit_button, w - margin - 136, 26, 136, 40)
        button(self.theme_button, w - margin - 136 - 10 - 124, 26, 124, 40)
        self.chips = self.text(w - margin - 136 - 10 - 124 - 22, 46, "", 13,
                               anchor="e")

        # Camera
        self.text(cam_x + pad, top + 16, "Camera", 17, weight="bold")
        self.view = (cam_x + pad, top + 48, cam_w - 2 * pad, mid - 48 - pad)
        self.wells.append((self.view, "VIEW", None))
        center = (self.view[0] + self.view[2] // 2, self.view[1] + self.view[3] // 2)
        self.no_camera = c.create_text(*center, text="No camera picture",
                                       font=font(15), fill="#F3E4D8")
        self.camera_item = c.create_image(*center)
        self.shown_frame = None

        # Position and moves
        x, iw, bottom = mot_x + pad, mot_w - 2 * pad, top + mid - pad
        self.text(x, top + 16, "Position", 17, weight="bold")
        size = 52
        while tkfont.Font(font=font(size, "bold")).measure("-920.2062 mm") > iw:
            size -= 2
        self.position_item = self.text(x, top + 46, "", size, "ACCENT", "bold")
        self.target_item = self.text(x, top + 112, "", 15)
        self.status_item = self.text(x, top + 134, "", 14, "MUTED")
        self.progress_box = (x, top + 163, iw, 12)
        self.progress_item = c.create_image(x, top + 163, anchor="nw")
        self.progress_drawn = None
        self.percent_item = self.text(x, top + 180, "", 13, "MUTED")
        self.message_item = self.text(x, bottom - 92, "", 13, "MUTED")
        half = (iw - 10) // 2
        self.stopped_items = (
            button(self.resume_button, x, bottom - 108, half, 38),
            button(self.again_button, x + half + 10, bottom - 108, half, 38))
        self.resume_button.visible = self.again_button.visible = self.stopped_shown
        self.show_stopped_items(1)
        field(self.distance_entry, "Enter distance (mm)", x, bottom - 62,
              iw - 2 * 92, 44)
        button(self.send_button, x + iw - 176, bottom - 44, 84, 44)
        button(self.stop_button, x + iw - 84, bottom - 44, 84, 44)

        # Readings
        x, iw = read_x + pad, read_w - 2 * pad
        half = (iw - 10) // 2
        self.text(x, top + 16, "Readings", 17, weight="bold")
        # No "Use" for DUC: it must be read from the tape being tested
        field(self.std_entry, "Std (mm)", x, top + 46, half - 25)
        button(self.use_std_button, x + half - 20, top + 64, 45)
        field(self.duc_entry, "DUC (mm)", x + half + 35, top + 46, half - 25)
        button(self.add_button, x, top + 110, iw)
        table = (x, top + 156, iw, mid - 156 - pad)
        self.wells.append((table, "FIELD", "FIELD_EDGE"))
        c.create_window(table[0] + 7, table[1] + 7, window=self.table, anchor="nw",
                        width=table[2] - 14, height=table[3] - 14)

        # Instrument details
        x, iw = margin + pad, w - 2 * margin - 2 * pad
        self.text(x, strip_y + 14, "Instrument details", 17, weight="bold")
        fw = (iw - 4 * 12) // 5
        for i, f in enumerate(self.fields):
            field(f["entry"], f["label"].rstrip(":"),
                  x + (i % 5) * (fw + 12), strip_y + 44 + (i // 5) * 62, fw)

        self.backdrop = draw_backdrop(w, h, self.cards, self.wells)
        self.backdrop_image = ImageTk.PhotoImage(self.backdrop)
        c.tag_lower(c.create_image(0, 0, anchor="nw", image=self.backdrop_image))
        for widget, box in self.buttons:
            widget.paint(self.backdrop.crop(box))
            widget.show(widget.look, 0)
        focused = self.root.focus_get()
        if focused in self.boxes:
            self.draw_focus(focused)
        self.draw_progress(self.progress)
        self.refresh()

    def draw_focus(self, entry):
        self.canvas.delete("focus")
        self.focused = entry
        x, y, w, h = self.boxes[entry]
        ring = self.backdrop.crop((x, y, x + w, y + h))
        paint(ring, (0, 0, w, h), 12, ACCENT, line=2.2)
        self.focus_image = ImageTk.PhotoImage(ring)
        self.canvas.create_image(x, y, anchor="nw", image=self.focus_image,
                                 tags="focus")

    def draw_progress(self, fraction):
        self.progress = fraction
        x, y, w, h = self.progress_box
        filled = int(w * fraction)
        if filled != self.progress_drawn:
            self.progress_drawn = filled
            img = self.backdrop.crop((x, y, x + w, y + h))
            paint(img, (0, 0, w, h), h // 2, TRACK)
            if filled:
                paint(img, (0, 0, max(filled, h), h), h // 2, ACCENT)
            self.progress_image = ImageTk.PhotoImage(img)
            self.canvas.itemconfig(self.progress_item, image=self.progress_image)

    def show_stopped_items(self, t):
        """Keep Resume and Start again in place until they have faded out."""
        for item in self.stopped_items:
            self.canvas.itemconfig(item, state="hidden" if t == 1
                                   and not self.stopped_shown else "normal")

    def refresh(self):
        """Show the current state in the items made by draw()."""
        put, connected = self.canvas.itemconfig, self.link.status is not None
        s = self.last = self.link.status or self.last
        state = s["state"]
        motor = f"● Scale connected ({self.link.where})" if connected else "○ Scale not connected"
        camera = ("● Camera connected" if self.frame is not None
                  else "○ Camera not connected")
        self.say("chips", f"{motor}     {camera}")
        put(self.position_item, text=f"{s['position']:.4f} mm")

        if not s["move"]:
            self.say("target_item", "No target set")
        else:
            self.say("target_item", f"Target: {s['desired']:+.3f} mm  "
                                    f"({'TO' if s['desired'] >= 0 else 'FRO'})")
        left = f"{abs(s['desired'] - s['position']):.3f} mm left"
        self.say("status_item", "No contact" if not connected else {
            "idle": "Ready",
            "moving": "Going back to the start…" if s["returning"] else "Moving…",
            "stopped": ("Stopped, contact was lost, " if s["lostContact"]
                        else "Stopped, ") + left,
            "done": "Move finished",
            "end": "Stopped at the end of the rail",
        }[state], key=(connected, state, s["returning"], s["move"]))

        fraction = max(0.0, min(1.0, s["progress"]))
        if fraction != self.progress_goal:
            self.progress_goal, start = fraction, self.progress
            animate(self.canvas, "progress", 150, lambda t: self.draw_progress(
                start + (fraction - start) * t))
        put(self.percent_item, text=f"{int(fraction * 100 + 1e-6)}% of target")

        stopped = connected and state == "stopped"
        if stopped != self.stopped_shown:
            self.stopped_shown, ms = stopped, 180 if stopped else 100
            for button in (self.resume_button, self.again_button):
                button.set_visible(stopped, ms)
            animate(self.canvas, "stopped", ms, self.show_stopped_items)
        self.say("message_item", self.message)
        put(self.message_item, state="hidden" if stopped else "normal")
        self.send_button.set_enabled(connected and state != "moving")

    # ------------------------------------------------------------------
    # Readings
    # ------------------------------------------------------------------
    def use_current_as_std(self):
        self.std_reading_var.set(f"{self.last['position']:.4f}")

    def add_reading(self):
        std_reading = self.std_reading_var.get().strip()
        duc_reading = self.duc_reading_var.get().strip()
        for name, value in (("Std", std_reading), ("DUC", duc_reading)):
            try:
                valid = math.isfinite(float(value))
            except ValueError:
                valid = False
            if not valid:
                messagebox.showerror("Invalid reading",
                                     f"{name}: '{value}' is not a valid number.")
                return

        sl_no = len(self.reading_data) + 1
        self.reading_data.append({
            "sl_no": sl_no,
            "std_reading": std_reading,
            "duc_reading": duc_reading
        })
        grid = self.data_grid
        for row in grid.tag_has("new"):
            grid.item(row, tags=())
        row = grid.insert("", "end", values=(sl_no, std_reading, duc_reading),
                          tags="new")
        grid.see(row)
        animate(grid, "new", 200, lambda t: grid.tag_configure(
            "new", foreground=mix(FIELD, TEXT, t) if t < 1 else ""))
        self.std_reading_var.set("")
        self.duc_reading_var.set("")

    # ------------------------------------------------------------------
    # Submit data to CSV
    # ------------------------------------------------------------------
    def submit_data(self):
        if not any(f["var"].get().strip() for f in self.fields
                   if f["label"] == "Sl. No.:"):
            messagebox.showerror("Not saved", "Enter the Sl. No. first.")
            return
        try:
            self.save_data()
        except OSError as e:
            messagebox.showerror("Not saved",
                                 f"The data could not be saved.\n\n{e}")
            return
        self.data_grid.delete(*self.data_grid.get_children())
        messagebox.showinfo("Data Submitted",
                            f"Calibration data has been saved in\n{LOG_DIR}")

    def save_data(self):
        """Save the details and readings, then clear the readings."""
        data = {field["label"]: field["var"].get() for field in self.fields}
        data["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        os.makedirs(LOG_DIR, exist_ok=True)
        main_csv = os.path.join(LOG_DIR, "calibration_data.csv")
        file_exists = os.path.isfile(main_csv) and os.path.getsize(main_csv) > 0

        with open(main_csv, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=data.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(data)

        if self.reading_data:
            serial_no = re.sub(r"[^\w.-]+", "_", data["Sl. No.:"])
            stamp = datetime.now().strftime("%Y%m%d%H%M%S")
            filename = os.path.join(LOG_DIR, f"readings_{serial_no}_{stamp}.csv")
            with open(filename, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f, fieldnames=["sl_no", "std_reading", "duc_reading"]
                )
                writer.writeheader()
                writer.writerows(self.reading_data)
            self.reading_data.clear()    # they belong to this instrument only

    # ------------------------------------------------------------------
    # Moves
    # ------------------------------------------------------------------
    def send_distance(self):
        raw = self.distance_entry.get().strip()
        if not raw or self.last["state"] == "moving":
            return
        try:
            desired = float(raw)
            if not math.isfinite(desired):
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid input",
                                 f"'{raw}' is not a valid number.")
            return

        self.link.send(f"move {desired:.10g}")

    def send_stop(self):
        self.link.stop()

    # With the number of the move on screen: the board refuses if it is another
    def resume(self):
        self.link.send(f"resume {self.last['move']}")

    def start_again(self):
        self.link.send(f"again {self.last['move']}")

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------
    def capture_frames(self):
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                # Fit the card without stretching the picture
                h, w = frame.shape[:2]
                scale = min(self.view[2] / w, self.view[3] / h)
                w, h = max(1, int(w * scale)), max(1, int(h * scale))
                frame = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), (w, h))
                cv2.line(frame, (w // 2, 0), (w // 2, h), (0, 255, 0), 2)
                cv2.line(frame, (0, h // 2), (w, h // 2), (0, 255, 0), 2)
                self.frame = frame
            else:
                self.frame = None
                time.sleep(0.1)

    def update_video_feed(self):
        frame = self.frame
        if frame is self.shown_frame:
            pass    # already on screen
        elif frame is not None:
            img = Image.fromarray(frame)
            img = Image.composite(img, Image.new("RGB", img.size, VIEW),
                                  rounded_mask(*img.size, 12))
            self.camera_image = ImageTk.PhotoImage(img)
            self.canvas.itemconfig(self.camera_item, image=self.camera_image)
        else:
            self.canvas.itemconfig(self.camera_item, image="")
        self.shown_frame = frame
        self.canvas.itemconfig(self.no_camera,
                               state="normal" if frame is None else "hidden")
        self.root.after(30, self.update_video_feed)

    def update_status(self):
        if self.last["move"]:
            self.message = (f"The motor travels {self.last['commanded']:+.4f} mm "
                            "to correct the known error")
        self.refresh()
        refusal, self.link.refusal = self.link.refusal, None
        self.root.after(50, self.update_status)
        if refusal:
            messagebox.showerror("Not done", refusal)

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------
    def on_close(self):
        if self.last["state"] == "moving" and self.last["move"] == self.link.my_move:
            self.send_stop()    # but leave a move started on the website alone
        if self.reading_data and not messagebox.askyesno(
                "Readings not saved",
                f"{len(self.reading_data)} readings have not been submitted.\n"
                "Close without saving them?", icon="warning", default="no"):
            return
        self.running = self.link.running = False
        self.video_thread.join(timeout=1)
        self.link.join(timeout=3)
        self.cap.release()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = StepperControlApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    app.run()

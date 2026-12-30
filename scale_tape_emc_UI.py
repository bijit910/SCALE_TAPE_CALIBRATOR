import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont
import serial
import threading
import cv2
import PIL.Image, PIL.ImageColor, PIL.ImageDraw, PIL.ImageTk
import time
import csv
import os
from datetime import datetime

# ============================================================
# Serial Communication Setup
# ============================================================
SERIAL_PORT = '/dev/ttyUSB0'
BAUD_RATE = 115200

# Moves are sent as a plain number. STOP needs scale_tape_firmware on the board:
# the original firmware ignores it and keeps moving. None disables the button.
STOP_COMMAND = "X"

# Genesys Logic, Inc. Camera (USB ID 05e3:0510). This by-id name stays the same
# when the camera is replugged, unlike /dev/videoN.
CAMERA_DEVICE = "/dev/v4l/by-id/usb-05e3_USB2.0_UVC_PC_Camera-video-index0"

ser = None    # stays None if the port cannot be opened
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
except Exception as e:
    print(f"Error opening serial port: {e}")


# ============================================================
# REGRESSION / COMPENSATION MODEL  (symmetric, bidirectional)
# ------------------------------------------------------------
# Forward model (from measured traverse data, all 15 outbound pts):
#     Measured = intercept + slope * Commanded
#
# Inverse model (magnitude only, sign preserved):
#     |Commanded| = (|Desired| - intercept) / slope
#     Commanded   = sign(Desired) * |Commanded|
#
# 920 mm data updated:
#   Cycle 1 outbound: 919.740 (was 920.012)
#   Cycle 1 return:   0.041   (was 0.095)
#
# Length-dependent residual std dev:
#   sigma(L) = 0.004 + 0.00014 * L
# ============================================================

REGRESSION_INTERCEPT = -0.013    # mm   (recomputed with corrected 920 data)
REGRESSION_SLOPE     = 0.99979   # dimensionless


def predicted_measured(commanded_mm: float) -> float:
    """Forward model: commanded length -> predicted actual measured length."""
    return REGRESSION_INTERCEPT + REGRESSION_SLOPE * commanded_mm


def compensated_command(desired_mm: float) -> float:
    """
    Inverse model with SYMMETRIC bidirectional compensation.

    Examples (with intercept = -0.013, slope = 0.99979):
        desired = +100  ->  commanded = +100.0341
        desired = -100  ->  commanded = -100.0341
        desired = +920  ->  commanded = +920.2064
        desired = -920  ->  commanded = -920.2064
    """
    if desired_mm == 0:
        return 0.0    # zero is the reference point: no offset
    sign = 1.0 if desired_mm >= 0 else -1.0
    magnitude = abs(desired_mm)
    compensated_magnitude = (magnitude - REGRESSION_INTERCEPT) / REGRESSION_SLOPE
    return sign * compensated_magnitude


def actual_position(reported_mm: float) -> float:
    """
    Inverse of compensated_command: firmware-reported position (step count,
    in commanded mm) -> estimated true position. Symmetric in sign.
    """
    magnitude = max(0.0, predicted_measured(abs(reported_mm)))
    return magnitude if reported_mm >= 0 else -magnitude


def predicted_error(commanded_mm: float) -> float:
    """Predicted error (measured - nominal) at a given commanded length."""
    return predicted_measured(commanded_mm) - commanded_mm


def sigma_local(length_mm: float) -> float:
    """Length-dependent residual std dev (mm) — symmetric in |L|."""
    return 0.004 + 0.00014 * abs(length_mm)


def confidence_band(length_mm: float, k: float = 2.0):
    """Return (lower, upper) of the k-sigma prediction band around nominal."""
    band = k * sigma_local(length_mm)
    return (-band, +band)


# ============================================================
# THEME  (Material You style, brown accent, light and dark)
# ============================================================
DEFAULT_THEME = "dark"    # theme at startup: "light" or "dark"

THEMES = {
    "light": dict(
        PRIMARY="#7B5230",
        ON_PRIMARY="#FFFFFF",
        PRIMARY_CONTAINER="#FFDCC2",
        ON_PRIMARY_CONTAINER="#2E1500",
        SECONDARY_CONTAINER="#F3DFD1",
        ON_SECONDARY_CONT="#3B2A1D",
        BACKGROUND="#FFF8F4",
        CARD="#F8ECE4",
        FIELD="#FFF8F4",
        ON_SURFACE="#221A14",
        ON_SURFACE_VARIANT="#52443A",
        OUTLINE="#84746A",
        OUTLINE_VARIANT="#D8C5B8",
        ERROR="#BA1A1A",
        ON_ERROR="#FFFFFF",
        DISABLED_BG="#E6DAD1",
        DISABLED_FG="#85786E",
        CAMERA_BG="#2B211A",
        CAMERA_FG="#FFDCC2",
    ),
    "dark": dict(
        PRIMARY="#DDA77C",
        ON_PRIMARY="#432507",
        PRIMARY_CONTAINER="#613B1B",
        ON_PRIMARY_CONTAINER="#FFDCC2",
        SECONDARY_CONTAINER="#4C3929",
        ON_SECONDARY_CONT="#F8DEC9",
        BACKGROUND="#18110C",
        CARD="#271E18",
        FIELD="#1A130E",
        ON_SURFACE="#F0DFD5",
        ON_SURFACE_VARIANT="#D6C3B7",
        OUTLINE="#9F8D81",
        OUTLINE_VARIANT="#52443A",
        ERROR="#FFB4AB",
        ON_ERROR="#690005",
        DISABLED_BG="#3A3029",
        DISABLED_FG="#A09187",
        CAMERA_BG="#0F0A07",
        CAMERA_FG="#FFDCC2",
    ),
}


def set_theme(name):
    """Make the theme's colours available as PRIMARY, CARD, FIELD, ..."""
    globals().update(THEMES[name])


set_theme(DEFAULT_THEME)

FONT_FAMILY = "TkDefaultFont"    # replaced by the best installed font at startup


def pick_font():
    global FONT_FAMILY
    installed = set(tkfont.families())
    for name in ("Google Sans", "Roboto", "Adwaita Sans", "Inter",
                 "Segoe UI", "Noto Sans", "Open Sans"):
        if name in installed:
            FONT_FAMILY = name
            return


def font(px, weight="normal"):
    return (FONT_FAMILY, -px, weight)


def blend(color, over, amount):
    """Mix `over` into `color` (Material state layers for hover / press)."""
    a = PIL.ImageColor.getrgb(color)
    b = PIL.ImageColor.getrgb(over)
    return "#%02x%02x%02x" % tuple(
        round(x + (y - x) * amount) for x, y in zip(a, b))


def rounded_image(w, h, radius, fill, bg, outline=None, line=1):
    """Smooth rounded rectangle, drawn 4x larger and scaled down."""
    k = 4
    img = PIL.Image.new("RGB", (w * k, h * k), bg)
    PIL.ImageDraw.Draw(img).rounded_rectangle(
        (0, 0, w * k - 1, h * k - 1), radius * k, fill=fill,
        outline=outline, width=line * k if outline else 0)
    return PIL.ImageTk.PhotoImage(img.resize((w, h), PIL.Image.LANCZOS))


# ============================================================
# WIDGETS
# ============================================================
class RoundedFrame(tk.Frame):
    """Frame with a rounded background. Put children in `.body`."""

    def __init__(self, parent, fill, radius, padx, pady, outline=None):
        super().__init__(parent, bg=parent["bg"])
        self.fill, self.radius = fill, radius
        self.outline, self.line = outline, 1
        self._size = (0, 0)
        self._bg = tk.Label(self, bd=0, bg=parent["bg"])
        self._bg.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=fill)
        self.body.pack(fill=tk.BOTH, expand=True, padx=padx, pady=pady)
        self.bind("<Configure>", self._resized)

    def _resized(self, event):
        if (event.width, event.height) != self._size:
            self._size = (event.width, event.height)
            self.redraw()

    def redraw(self):
        w, h = self._size
        if w > 2 and h > 2:
            self._img = rounded_image(w, h, self.radius, self.fill, self["bg"],
                                      self.outline, self.line)
            self._bg.config(image=self._img)


class Card(RoundedFrame):
    def __init__(self, parent, title):
        super().__init__(parent, CARD, 24, 20, 16)
        self.header = tk.Frame(self.body, bg=CARD)
        self.header.pack(fill=tk.X, pady=(0, 10))
        tk.Label(self.header, text=title, bg=CARD, fg=ON_SURFACE,
                 font=font(18, "bold")).pack(side=tk.LEFT)


class TextField(tk.Frame):
    """Outlined text field with its label above; brown outline on focus."""

    def __init__(self, parent, label, var=None, width=10, size=15):
        super().__init__(parent, bg=parent["bg"])
        tk.Label(self, text=label, bg=self["bg"], fg=ON_SURFACE_VARIANT,
                 font=font(12)).pack(anchor="w", padx=4)
        self.box = RoundedFrame(self, FIELD, 10, 10, 7, outline=OUTLINE)
        self.box.pack(fill=tk.X)
        self.entry = tk.Entry(
            self.box.body, textvariable=var, width=width, font=font(size),
            bg=FIELD, fg=ON_SURFACE, insertbackground=PRIMARY,
            selectbackground=PRIMARY, selectforeground=ON_PRIMARY,
            relief=tk.FLAT, bd=0, highlightthickness=0)
        self.entry.pack(fill=tk.X)
        self.entry.bind("<FocusIn>", lambda _e: self._focus(True))
        self.entry.bind("<FocusOut>", lambda _e: self._focus(False))

    def _focus(self, on):
        self.box.outline = PRIMARY if on else OUTLINE
        self.box.line = 2 if on else 1
        self.box.redraw()


class PillButton(tk.Canvas):
    """Material pill button: hover, press, keyboard focus, disabled."""

    def __init__(self, parent, text, command, fill=None, fg=None,
                 height=40, padx=22, enabled=True):
        fill, fg = fill or PRIMARY, fg or ON_PRIMARY
        self._font = font(14, "bold")
        w = tkfont.Font(font=self._font).measure(text) + 2 * padx
        super().__init__(parent, width=w, height=height, bg=parent["bg"],
                         bd=0, highlightthickness=0,
                         takefocus=1 if enabled else 0,
                         cursor="hand2" if enabled else "")
        self.command, self.enabled = command, enabled
        self._focused = False
        self._fg = fg if enabled else DISABLED_FG
        base = fill if enabled else DISABLED_BG
        self._images = {
            state: rounded_image(w, height, height // 2, blend(base, fg, amount),
                                 parent["bg"])
            for state, amount in (("normal", 0), ("hover", .10), ("press", .20))}
        self._bg_item = self.create_image(0, 0, anchor="nw",
                                          image=self._images["normal"])
        self.create_text(w // 2, height // 2, text=text, fill=self._fg,
                         font=self._font)
        self._ring = self.create_line(padx, height - 7, w - padx, height - 7,
                                      fill=self._fg, width=2, state="hidden")
        if enabled:
            self.bind("<Enter>", lambda _e: self._show("hover"))
            self.bind("<Leave>", lambda _e: self._show("normal"))
            self.bind("<ButtonPress-1>", lambda _e: self._show("press"))
            self.bind("<ButtonRelease-1>", self._released)
            self.bind("<Return>", lambda _e: self.command())
            self.bind("<space>", lambda _e: self.command())
            self.bind("<FocusIn>",
                      lambda _e: self.itemconfig(self._ring, state="normal"))
            self.bind("<FocusOut>",
                      lambda _e: self.itemconfig(self._ring, state="hidden"))

    def _show(self, state):
        self.itemconfig(self._bg_item, image=self._images[state])

    def _released(self, event):
        inside = (0 <= event.x < self.winfo_width()
                  and 0 <= event.y < self.winfo_height())
        self._show("hover" if inside else "normal")
        if inside:
            self.command()


class ProgressBar(tk.Label):
    def __init__(self, parent, height=12):
        super().__init__(parent, bg=parent["bg"], bd=0)
        self._h, self._drawn = height, None
        self.config(image=self._make(10, 0), anchor="w")

    def _make(self, w, filled):
        k, h = 4, self._h
        img = PIL.Image.new("RGB", (w * k, h * k), self["bg"])
        d = PIL.ImageDraw.Draw(img)
        d.rounded_rectangle((0, 0, w * k - 1, h * k - 1), h * k // 2,
                            fill=OUTLINE_VARIANT)
        if filled:
            d.rounded_rectangle((0, 0, max(filled, h) * k - 1, h * k - 1),
                                h * k // 2, fill=PRIMARY)
        self._img = PIL.ImageTk.PhotoImage(img.resize((w, h), PIL.Image.LANCZOS))
        return self._img

    def set(self, fraction, width):
        state = (width, int(width * fraction))
        if width > self._h and state != self._drawn:
            self._drawn = state
            self.config(image=self._make(*state))


class StatusChip(tk.Frame):
    def __init__(self, parent, name):
        super().__init__(parent, bg=parent["bg"])
        self.name, self._state = name, None
        self.label = tk.Label(self, bg=self["bg"], font=font(13))
        self.label.pack()

    def set(self, ok):
        if ok != self._state:
            self._state = ok
            self.label.config(
                text=f"{'●' if ok else '○'} {self.name} "
                     f"{'connected' if ok else 'not connected'}",
                fg=PRIMARY if ok else ERROR)


# ============================================================
# MAIN APPLICATION
# ============================================================
class StepperControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Scale Tape Calibration")
        self.root.geometry("1280x860")
        self.root.minsize(1060, 800)
        pick_font()
        self.theme = DEFAULT_THEME

        # Calibration variables
        self.calibration_readings = []
        self.baseline = None
        self.target = None
        self.commanded_target = None
        self.current_position = 0.0
        self.previous_target = None   # (target, command) to restore if a move is refused
        self.firmware_error = None    # set by serial thread, shown by the UI loop
        self.serial_ok = ser is not None
        self.running = True

        # Reading entry variables
        self.std_reading_var = tk.StringVar()
        self.duc_reading_var = tk.StringVar()
        self.reading_data = []

        # Labels double as the CSV column names: keep them unchanged
        self.fields = [
            {"label": name, "var": tk.StringVar()}
            for name in ("Name:", "Sl. No.:", "Model / Type No.:", "Sensor:",
                         "Location:", "Code No.:", "Make:", "Range:",
                         "Resolution:", "Cal by:")
        ]

        self.build_ui()

        # Camera
        self.cap = cv2.VideoCapture(CAMERA_DEVICE, cv2.CAP_V4L2)
        if not self.cap.isOpened():
            print(f"Camera not found or busy: {CAMERA_DEVICE}")
        self.frame = None
        self.video_thread = threading.Thread(target=self.capture_frames, daemon=True)
        self.video_thread.start()
        self.update_video_feed()

        # Serial
        self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.serial_thread.start()
        self.update_status()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def build_ui(self):
        self.root.configure(bg=BACKGROUND)
        self.main_container = tk.Frame(self.root, bg=BACKGROUND)
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=(14, 20))
        self.build_app_bar()

        # Two columns: see and move on top, record underneath
        self.content = tk.Frame(self.main_container, bg=BACKGROUND)
        self.content.pack(fill=tk.BOTH, expand=True)
        self.content.columnconfigure((0, 1), weight=1, uniform="col")
        self.content.rowconfigure(0, weight=1)
        self.content.rowconfigure(1, weight=0)
        self.build_camera_card().grid(row=0, column=0, sticky="nsew",
                                      padx=(0, 8), pady=(0, 16))
        self.build_motion_card().grid(row=0, column=1, sticky="nsew",
                                      padx=(8, 0), pady=(0, 16))
        self.build_details_card().grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        self.build_readings_card().grid(row=1, column=1, sticky="nsew", padx=(8, 0))

    def toggle_theme(self):
        """Rebuild the window in the other theme, keeping everything entered."""
        distance = self.distance_entry.get()
        command_text = self.comp_label.cget("text")

        self.theme = "light" if self.theme == "dark" else "dark"
        set_theme(self.theme)
        self.main_container.destroy()
        self.build_ui()

        self.distance_entry.insert(0, distance)
        self.comp_label.config(text=command_text)
        for entry in self.reading_data:
            self.data_grid.insert("", "end", values=(
                entry["sl_no"], entry["std_reading"], entry["duc_reading"]))

    def build_app_bar(self):
        bar = tk.Frame(self.main_container, bg=BACKGROUND)
        bar.pack(fill=tk.X, pady=(0, 14))
        tk.Label(bar, text="Scale Tape Calibration", bg=BACKGROUND,
                 fg=ON_SURFACE, font=font(26)).pack(side=tk.LEFT, padx=4)
        self.submit_button = PillButton(bar, "Submit Data", self.submit_data)
        self.submit_button.pack(side=tk.RIGHT)
        self.theme_button = PillButton(
            bar, "Light theme" if self.theme == "dark" else "Dark theme",
            self.toggle_theme, fill=SECONDARY_CONTAINER, fg=ON_SECONDARY_CONT)
        self.theme_button.pack(side=tk.RIGHT, padx=(0, 10))
        self.camera_chip = StatusChip(bar, "Camera")
        self.camera_chip.pack(side=tk.RIGHT, padx=(0, 24))
        self.serial_chip = StatusChip(bar, "Motor")
        self.serial_chip.pack(side=tk.RIGHT, padx=(0, 20))

    def build_camera_card(self):
        card = Card(self.content, "Camera")
        self.view = RoundedFrame(card.body, CAMERA_BG, 16, 8, 8)
        self.view.pack(fill=tk.BOTH, expand=True)
        self.view.body.pack_propagate(False)    # the picture must not resize the card
        self.view_size = (400, 300)
        self.view.body.bind(
            "<Configure>",
            lambda e: setattr(self, "view_size", (max(e.width, 40), max(e.height, 30))))
        self.camera_label = tk.Label(self.view.body, bg=CAMERA_BG,
                                     fg=CAMERA_FG, font=font(15),
                                     text="No camera picture", bd=0)
        self.camera_label.pack(fill=tk.BOTH, expand=True)
        return card

    def build_motion_card(self):
        card = Card(self.content, "Position")

        self.position_label = tk.Label(card.body, text="0.0000 mm", bg=CARD,
                                       fg=PRIMARY, font=font(52), anchor="w")
        self.position_label.pack(fill=tk.X)

        self.target_label = tk.Label(card.body, text="No target set", bg=CARD,
                                     fg=ON_SURFACE_VARIANT, font=font(15),
                                     anchor="w")
        self.target_label.pack(fill=tk.X, pady=(6, 14))

        self.progress_row = tk.Frame(card.body, bg=CARD)
        self.progress_row.pack(fill=tk.X)
        self.progress = ProgressBar(self.progress_row)
        self.progress.pack(anchor="w")
        self.progress_label = tk.Label(card.body, text="0% of target", bg=CARD,
                                       fg=ON_SURFACE_VARIANT, font=font(13),
                                       anchor="w")
        self.progress_label.pack(fill=tk.X, pady=(4, 0))

        controls = tk.Frame(card.body, bg=CARD)
        controls.pack(fill=tk.X, side=tk.BOTTOM)
        distance = TextField(controls, "Enter distance (mm)", width=10, size=20)
        distance.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.distance_entry = distance.entry
        self.distance_entry.bind("<Return>", lambda _e: self.send_distance())
        self.stop_button = PillButton(controls, "STOP", self.send_stop,
                                      fill=ERROR, fg=ON_ERROR, height=44,
                                      enabled=bool(STOP_COMMAND))
        self.stop_button.pack(side=tk.RIGHT, anchor="s")
        self.send_button = PillButton(controls, "Move", self.send_distance,
                                      height=44, padx=32)
        self.send_button.pack(side=tk.RIGHT, anchor="s", padx=10)

        self.comp_label = tk.Label(card.body, text="Cmd: —", bg=CARD,
                                   fg=ON_SURFACE_VARIANT, font=font(14), anchor="w")
        self.comp_label.pack(fill=tk.X, side=tk.BOTTOM, pady=(10, 8))
        return card

    def build_details_card(self):
        card = Card(self.content, "Instrument details")
        grid = tk.Frame(card.body, bg=CARD)
        grid.pack(fill=tk.X)
        grid.columnconfigure((0, 1), weight=1, uniform="f")
        for i, field in enumerate(self.fields):
            TextField(grid, field["label"].rstrip(":"), field["var"]).grid(
                row=i // 2, column=i % 2, sticky="ew", pady=(0, 6),
                padx=(0, 6) if i % 2 == 0 else (6, 0))
        return card

    def build_readings_card(self):
        card = Card(self.content, "Readings")

        row = tk.Frame(card.body, bg=CARD)
        row.pack(fill=tk.X, pady=(0, 12))
        row.columnconfigure((0, 2), weight=1, uniform="r")
        for col, label, var, use in (
                (0, "Std (mm)", self.std_reading_var, self.use_current_as_std),
                (2, "DUC (mm)", self.duc_reading_var, self.use_current_as_duc)):
            TextField(row, label, var, width=8).grid(row=0, column=col, sticky="ew")
            PillButton(row, "Use", use, fill=SECONDARY_CONTAINER,
                       fg=ON_SECONDARY_CONT, height=36, padx=14).grid(
                row=0, column=col + 1, sticky="s", padx=(6, 12))
        self.add_reading_btn = PillButton(row, "Add", self.add_reading, height=36)
        self.add_reading_btn.grid(row=0, column=4, sticky="s")

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background=FIELD, fieldbackground=FIELD,
                        foreground=ON_SURFACE, font=font(14), rowheight=30,
                        borderwidth=0, relief="flat")
        style.map("Treeview", background=[("selected", PRIMARY_CONTAINER)],
                  foreground=[("selected", ON_PRIMARY_CONTAINER)])
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Treeview.Heading", background=SECONDARY_CONTAINER,
                        foreground=ON_SECONDARY_CONT, font=font(13, "bold"),
                        relief="flat", padding=6)
        style.map("Treeview.Heading",
                  background=[("active", SECONDARY_CONTAINER)])
        style.layout("Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})]})])
        style.configure("Vertical.TScrollbar", background=OUTLINE_VARIANT,
                        troughcolor=FIELD, borderwidth=0, relief="flat",
                        troughrelief="flat", arrowsize=8, width=8)
        style.map("Vertical.TScrollbar", background=[("active", OUTLINE)])

        table = RoundedFrame(card.body, FIELD, 14, 8, 8, outline=OUTLINE_VARIANT)
        table.pack(fill=tk.BOTH, expand=True)
        self.data_grid = ttk.Treeview(
            table.body, columns=("sl_no", "std_reading", "duc_reading"),
            show="headings", height=5)
        for col, text, width in (("sl_no", "Sl. No.", 70),
                                 ("std_reading", "Std Reading", 160),
                                 ("duc_reading", "DUC Reading", 160)):
            self.data_grid.heading(col, text=text)
            self.data_grid.column(col, width=width, anchor="center",
                                  stretch=col != "sl_no")
        scrollbar = ttk.Scrollbar(table.body, orient="vertical",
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
        return card

    # ------------------------------------------------------------------
    # Reading helpers
    # ------------------------------------------------------------------
    def use_current_as_std(self):
        self.std_reading_var.set(f"{actual_position(self.current_position):.4f}")

    def use_current_as_duc(self):
        self.duc_reading_var.set(f"{actual_position(self.current_position):.4f}")

    def add_reading(self):
        std_reading = self.std_reading_var.get()
        duc_reading = self.duc_reading_var.get()

        if std_reading and duc_reading:
            sl_no = len(self.reading_data) + 1
            reading_entry = {
                "sl_no": sl_no,
                "std_reading": std_reading,
                "duc_reading": duc_reading
            }
            self.reading_data.append(reading_entry)
            self.data_grid.insert("", "end",
                                  values=(sl_no, std_reading, duc_reading))
            self.std_reading_var.set("")
            self.duc_reading_var.set("")

    # ------------------------------------------------------------------
    # Submit data to CSV
    # ------------------------------------------------------------------
    def submit_data(self):
        data = {field["label"]: field["var"].get() for field in self.fields}
        data["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        os.makedirs("calibration_logs", exist_ok=True)

        main_csv = "calibration_logs/calibration_data.csv"
        file_exists = os.path.isfile(main_csv) and os.path.getsize(main_csv) > 0

        with open(main_csv, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(data)

        if self.reading_data:
            filename = (f"calibration_logs/readings_{data['Sl. No.:']}_"
                        f"{datetime.now().strftime('%Y%m%d%H%M%S')}.csv")
            with open(filename, "w", newline="") as f:
                writer = csv.DictWriter(
                    f, fieldnames=["sl_no", "std_reading", "duc_reading"]
                )
                writer.writeheader()
                writer.writerows(self.reading_data)

        messagebox.showinfo("Data Submitted",
                            "Calibration data has been saved successfully!")

    # ------------------------------------------------------------------
    # Send distance — WITH SYMMETRIC BIDIRECTIONAL COMPENSATION
    # ------------------------------------------------------------------
    def send_distance(self):
        raw = self.distance_entry.get().strip()
        if not raw:
            return

        try:
            desired = float(raw)
        except ValueError:
            messagebox.showerror("Invalid input",
                                 f"'{raw}' is not a valid number.")
            return

        # Apply symmetric inverse regression
        commanded = compensated_command(desired)

        # Predicted outcome (signed)
        predicted_mag = predicted_measured(abs(commanded))
        predicted = (1.0 if desired >= 0 else -1.0) * predicted_mag
        err_pred = predicted - desired
        band_low, band_high = confidence_band(abs(desired), k=2.0)

        # Send
        if ser is None:
            messagebox.showerror("Serial error",
                                 f"The motor is not connected ({SERIAL_PORT}).\n"
                                 "Connect it and restart the app.")
            return
        try:
            ser.write((f"{commanded:.4f}\n").encode())
        except Exception as e:
            print(f"Error writing to serial: {e}")
            messagebox.showerror("Serial error", str(e))
            return

        self.previous_target = (self.target, self.commanded_target)
        self.target = desired
        self.commanded_target = commanded

        direction = "TO" if desired >= 0 else "FRO"
        self.comp_label.config(
            text=(f"Cmd: {commanded:+.4f} mm  "
                  f"(Δ {commanded - desired:+.4f}, {direction})")
        )

        print(f"[COMP] dir={direction} | "
              f"desired={desired:+.4f} mm | "
              f"commanded={commanded:+.4f} mm | "
              f"predicted={predicted:+.4f} mm | "
              f"residual~{err_pred:+.4f} mm | "
              f"95% band=[{band_low:+.4f},{band_high:+.4f}] mm")

    def send_stop(self):
        if not STOP_COMMAND:
            return
        try:
            ser.write(f"{STOP_COMMAND}\n".encode())
        except Exception as e:
            print(f"Error writing to serial: {e}")
            messagebox.showerror("Serial error", str(e))

    # ------------------------------------------------------------------
    # Serial reader  (background thread: must not touch any widget)
    # ------------------------------------------------------------------
    def read_serial(self):
        if ser is None:
            return
        while self.running:
            try:
                time.sleep(0.0005)
                if ser.in_waiting > 0:
                    line = ser.readline().decode().strip()
                    try:
                        reading = float(line)
                    except ValueError:
                        if line:
                            print(f"[FW] {line}")
                        if line.upper().startswith("ERR"):
                            self.firmware_error = line
                        continue
                    self.current_position = reading
                    if len(self.calibration_readings) < 3:
                        self.calibration_readings.append(reading)
                        if len(self.calibration_readings) == 3:
                            self.baseline = sum(self.calibration_readings) / 3.0
                self.serial_ok = True
            except UnicodeDecodeError:
                continue    # boot noise from the board
            except Exception as e:
                if self.running:
                    self.serial_ok = False
                    print(f"Error reading from serial: {e}")
                    time.sleep(1)

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------
    def capture_frames(self):
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                # Fit the card without stretching the picture
                h, w = frame.shape[:2]
                scale = min(self.view_size[0] / w, self.view_size[1] / h)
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
        if frame is not None:
            img = PIL.ImageTk.PhotoImage(image=PIL.Image.fromarray(frame))
            self.camera_label.config(image=img)
            self.camera_label.image = img
        else:
            self.camera_label.config(image="")
        self.camera_chip.set(frame is not None)
        self.root.after(30, self.update_video_feed)

    # ------------------------------------------------------------------
    # Position, target and progress
    # ------------------------------------------------------------------
    def update_status(self):
        self.serial_chip.set(self.serial_ok)
        self.position_label.config(text=f"{self.current_position:.4f} mm")

        if self.firmware_error is not None:
            self.comp_label.config(text=f"Firmware: {self.firmware_error}")
            self.firmware_error = None
            if self.previous_target is not None:
                self.target, self.commanded_target = self.previous_target
                self.previous_target = None

        progress_pct = 0.0
        if (self.baseline is not None and self.target is not None
                and (self.target - self.baseline) != 0):
            progress_pct = ((self.current_position - self.baseline)
                            / (self.target - self.baseline))
            progress_pct = max(0.0, min(1.0, progress_pct))
        self.progress.set(progress_pct, self.progress_row.winfo_width())
        self.progress_label.config(text=f"{int(progress_pct * 100)}% of target")

        if self.target is not None:
            direction = "TO" if self.target >= 0 else "FRO"
            self.target_label.config(
                text=f"Target: {self.target:+.3f} mm  ({direction})")
        else:
            self.target_label.config(text="No target set")

        self.root.after(50, self.update_status)

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------
    def on_close(self):
        self.running = False
        self.video_thread.join(timeout=1)
        self.serial_thread.join(timeout=1.5)
        self.cap.release()
        if ser is not None and ser.is_open:
            ser.close()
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

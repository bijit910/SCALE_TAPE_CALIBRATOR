import tkinter as tk
from tkinter import ttk, messagebox
import serial
import threading
import cv2
import PIL.Image, PIL.ImageTk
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
# MAIN APPLICATION
# ============================================================
class StepperControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Scale Tape Calibration")
        self.root.geometry("800x700")
        self.root.configure(bg="#1e1e1e")

        # Calibration variables
        self.calibration_readings = []
        self.baseline = None
        self.target = None
        self.commanded_target = None
        self.current_position = 0.0
        self.previous_target = None   # (target, command) to restore if a move is refused
        self.firmware_error = None    # set by serial thread, shown by the UI loop

        # Reading entry variables
        self.std_reading_var = tk.StringVar()
        self.duc_reading_var = tk.StringVar()
        self.reading_data = []

        # ---- Main container ----
        self.main_container = tk.Frame(root, bg="#1e1e1e")
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # ---- Top frame (info + camera) ----
        self.top_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.top_frame.pack(fill=tk.X, pady=2)

        # ----------------------------
        # Left: Information Fields
        # ----------------------------
        self.info_frame = tk.Frame(self.top_frame, bg="#1e1e1e")
        self.info_frame.pack(side=tk.LEFT, fill=tk.BOTH, padx=5, pady=2)

        self.fields = [
            {"label": "Name:",            "var": tk.StringVar()},
            {"label": "Sl. No.:",         "var": tk.StringVar()},
            {"label": "Model / Type No.:","var": tk.StringVar()},
            {"label": "Sensor:",          "var": tk.StringVar()},
            {"label": "Location:",        "var": tk.StringVar()},
            {"label": "Code No.:",        "var": tk.StringVar()},
            {"label": "Make:",            "var": tk.StringVar()},
            {"label": "Range:",           "var": tk.StringVar()},
            {"label": "Resolution:",      "var": tk.StringVar()},
            {"label": "Cal by:",          "var": tk.StringVar()}
        ]

        for field in self.fields:
            frame = tk.Frame(self.info_frame, bg="#1e1e1e")
            frame.pack(fill=tk.X, pady=1)

            label = tk.Label(frame, text=field["label"], fg="white", bg="#1e1e1e",
                             font=("Arial", 10), width=12, anchor="e")
            label.pack(side=tk.LEFT, padx=2)

            entry = tk.Entry(frame, textvariable=field["var"], font=("Arial", 10),
                             bg="#2d2d2d", fg="white", insertbackground="white",
                             width=20)
            entry.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)

        self.submit_button = tk.Button(self.info_frame, text="Submit Data",
                                       command=self.submit_data,
                                       font=("Arial", 10), bg="#4CAF50", fg="white",
                                       relief=tk.FLAT, padx=8, pady=3)
        self.submit_button.pack(pady=5)

        # ----------------------------
        # Right: Camera Feed
        # ----------------------------
        self.camera_frame = tk.Frame(self.top_frame, bg="#1e1e1e")
        self.camera_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=5, pady=2)

        self.canvas_width = 920
        self.canvas_height = 280

        self.camera_label = tk.Label(self.camera_frame, bd=1, relief="sunken")
        self.camera_label.pack()

        self.cap = cv2.VideoCapture(CAMERA_DEVICE, cv2.CAP_V4L2)
        if not self.cap.isOpened():
            print(f"Camera not found or busy: {CAMERA_DEVICE}")
        self.frame = None
        self.video_thread = threading.Thread(target=self.capture_frames, daemon=True)
        self.video_thread.start()
        self.update_video_feed()

        # ----------------------------
        # Middle: Calibration progress bar
        # ----------------------------
        self.mid_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.mid_frame.pack(fill=tk.X, pady=2)

        self.calib_canvas = tk.Canvas(self.mid_frame,
                                      width=self.canvas_width * 2,
                                      height=50, bg="black")
        self.calib_canvas.pack(fill=tk.X, padx=5, pady=2)
        self.update_calibration_canvas()

        # ----------------------------
        # Control Area
        # ----------------------------
        self.control_area = tk.Frame(self.main_container, bg="#1e1e1e")
        self.control_area.pack(fill=tk.X, pady=2)

        # ---- Distance control ----
        self.distance_frame = tk.Frame(self.control_area, bg="#1e1e1e")
        self.distance_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5)

        self.distance_label = tk.Label(self.distance_frame,
                                       text="Enter Distance (mm):",
                                       fg="white", bg="#1e1e1e",
                                       font=("Arial", 10))
        self.distance_label.pack(side=tk.LEFT, padx=2)

        self.distance_entry = tk.Entry(self.distance_frame, font=("Arial", 10),
                                       bg="#2d2d2d", fg="white", width=10)
        self.distance_entry.pack(side=tk.LEFT, padx=2)
        self.distance_entry.bind("<Return>", lambda _e: self.send_distance())

        self.send_button = tk.Button(self.distance_frame, text="Move",
                                     command=self.send_distance,
                                     font=("Arial", 10), bg="#008CBA", fg="white",
                                     relief=tk.FLAT, padx=5, pady=2)
        self.send_button.pack(side=tk.LEFT, padx=2)

        self.stop_button = tk.Button(
            self.distance_frame, text="STOP", command=self.send_stop,
            font=("Arial", 10, "bold"), bg="#D32F2F", fg="white",
            relief=tk.FLAT, padx=5, pady=2,
            state=tk.NORMAL if STOP_COMMAND else tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=2)

        self.comp_label = tk.Label(self.distance_frame, text="Cmd: —",
                                   fg="#FFD166", bg="#1e1e1e",
                                   font=("Arial", 9, "italic"))
        self.comp_label.pack(side=tk.LEFT, padx=6)

        # ---- Readings (STD / DUC) ----
        self.readings_frame = tk.Frame(self.control_area, bg="#1e1e1e")
        self.readings_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5)

        self.std_label = tk.Label(self.readings_frame, text="Std:",
                                  fg="white", bg="#1e1e1e",
                                  font=("Arial", 10))
        self.std_label.pack(side=tk.LEFT, padx=2)

        self.std_entry = tk.Entry(self.readings_frame,
                                  textvariable=self.std_reading_var,
                                  font=("Arial", 10), bg="#2d2d2d",
                                  fg="white", width=8)
        self.std_entry.pack(side=tk.LEFT, padx=2)

        self.use_current_btn = tk.Button(self.readings_frame, text="Use",
                                         command=self.use_current_as_std,
                                         font=("Arial", 8), bg="#FFA500",
                                         fg="white", relief=tk.FLAT,
                                         padx=3, pady=1)
        self.use_current_btn.pack(side=tk.LEFT, padx=1)

        self.duc_label = tk.Label(self.readings_frame, text="DUC:",
                                  fg="white", bg="#1e1e1e",
                                  font=("Arial", 10))
        self.duc_label.pack(side=tk.LEFT, padx=2)

        self.duc_entry = tk.Entry(self.readings_frame,
                                  textvariable=self.duc_reading_var,
                                  font=("Arial", 10), bg="#2d2d2d",
                                  fg="white", width=8)
        self.duc_entry.pack(side=tk.LEFT, padx=2)

        self.use_current_duc_btn = tk.Button(self.readings_frame, text="Use",
                                             command=self.use_current_as_duc,
                                             font=("Arial", 8), bg="#FFA500",
                                             fg="white", relief=tk.FLAT,
                                             padx=3, pady=1)
        self.use_current_duc_btn.pack(side=tk.LEFT, padx=1)

        self.add_reading_btn = tk.Button(self.readings_frame, text="Add",
                                         command=self.add_reading,
                                         font=("Arial", 10), bg="#4CAF50",
                                         fg="white", relief=tk.FLAT,
                                         padx=5, pady=2)
        self.add_reading_btn.pack(side=tk.LEFT, padx=5)

        # ---- Position display ----
        self.position_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.position_frame.pack(fill=tk.X, pady=2)

        self.position_label = tk.Label(self.position_frame,
                                       text="Current Position: 0.0000 mm",
                                       fg="white", bg="#1e1e1e",
                                       font=("Arial", 12, "bold"))
        self.position_label.pack(pady=2)

        # ----------------------------
        # Data Grid
        # ----------------------------
        self.grid_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.grid_frame.pack(fill=tk.BOTH, expand=True, pady=2)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview",
                        background="#2d2d2d",
                        foreground="white",
                        fieldbackground="#2d2d2d",
                        borderwidth=0)
        style.map('Treeview', background=[('selected', '#007acc')])
        style.configure("Treeview.Heading",
                        background="#1e1e1e",
                        foreground="white",
                        relief="flat")
        style.map("Treeview.Heading", background=[('active', '#3c3c3c')])

        self.data_grid = ttk.Treeview(
            self.grid_frame,
            columns=("sl_no", "std_reading", "duc_reading"),
            show="headings",
            height=6
        )
        self.data_grid.heading("sl_no", text="Sl. No.")
        self.data_grid.heading("std_reading", text="Std Reading")
        self.data_grid.heading("duc_reading", text="DUC Reading")
        self.data_grid.column("sl_no", width=60)
        self.data_grid.column("std_reading", width=180)
        self.data_grid.column("duc_reading", width=180)
        self.data_grid.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)

        scrollbar = ttk.Scrollbar(self.grid_frame, orient="vertical",
                                  command=self.data_grid.yview)
        self.data_grid.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill="y")

        # ----------------------------
        # Serial reader thread
        # ----------------------------
        self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.serial_thread.start()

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
    # Serial reader
    # ------------------------------------------------------------------
    def read_serial(self):
        while True:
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
                    self.position_label.config(
                        text=f"Current Position: {reading:.4f} mm"
                    )
                    if len(self.calibration_readings) < 3:
                        self.calibration_readings.append(reading)
                        if len(self.calibration_readings) == 3:
                            self.baseline = sum(self.calibration_readings) / 3.0
            except Exception as e:
                print(f"Error reading from serial: {e}")

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------
    def capture_frames(self):
        while True:
            ret, frame = self.cap.read()
            if ret:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (self.canvas_width, self.canvas_height))
                h, w, _ = frame.shape
                cv2.line(frame, (w // 2, 0), (w // 2, h), (0, 255, 0), 2)
                cv2.line(frame, (0, h // 2), (w, h // 2), (0, 255, 0), 2)
                self.frame = frame
            else:
                self.frame = None

    def update_video_feed(self):
        if self.frame is not None:
            img = PIL.ImageTk.PhotoImage(image=PIL.Image.fromarray(self.frame))
            self.camera_label.config(image=img)
            self.camera_label.image = img
        self.root.after(30, self.update_video_feed)

    # ------------------------------------------------------------------
    # Progress bar
    # ------------------------------------------------------------------
    def update_calibration_canvas(self):
        if self.firmware_error is not None:
            self.comp_label.config(text=f"Firmware: {self.firmware_error}")
            self.firmware_error = None
            if self.previous_target is not None:
                self.target, self.commanded_target = self.previous_target
                self.previous_target = None

        self.calib_canvas.delete("all")
        cw, ch = self.canvas_width * 2, 50

        progress_pct = 0.0
        if (self.baseline is not None and self.target is not None
                and (self.target - self.baseline) != 0):
            progress_pct = ((self.current_position - self.baseline)
                            / (self.target - self.baseline))
            progress_pct = max(0.0, min(1.0, progress_pct))

        progress_width = int(cw * progress_pct)
        self.calib_canvas.create_rectangle(0, 0, progress_width, ch,
                                           fill="#00cc66", outline="")

        self.calib_canvas.create_text(cw // 2, ch // 2,
                                      text=f"{int(progress_pct * 100)}% of target",
                                      fill="white",
                                      font=("Arial", 14, "bold"))

        if self.target is not None:
            direction = "TO" if self.target >= 0 else "FRO"
            if self.commanded_target is not None:
                target_text = (f"{direction}  Target: {self.target:+.3f} mm  |  "
                               f"Cmd: {self.commanded_target:+.3f} mm")
            else:
                target_text = f"{direction}  Target: {self.target:+.3f} mm"
        else:
            target_text = "No target set"

        self.calib_canvas.create_text(cw - 170, ch - 10,
                                      text=target_text,
                                      fill="white", font=("Arial", 10))

        self.root.after(50, self.update_calibration_canvas)

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------
    def on_close(self):
        self.cap.release()
        if 'ser' in globals() and ser.is_open:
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

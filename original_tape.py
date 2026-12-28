import tkinter as tk
from tkinter import ttk
import serial
import threading
import cv2
import PIL.Image, PIL.ImageTk
import time
import csv
import os
from datetime import datetime

# Serial Communication Setup
SERIAL_PORT = 'COM9'
BAUD_RATE = 115200
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
except Exception as e:
    print(f"Error opening serial port: {e}")

class StepperControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Scale Tape Calibration")
        self.root.geometry("800x700")  # Reduced height to fit on screen
        self.root.configure(bg="#1e1e1e")  # Premium dark theme

        # Variables for calibration
        self.calibration_readings = []  # first 3 serial readings
        self.baseline = None            # average of first 3 readings
        self.target = None              # user-input target distance
        self.current_position = 0.0     # current serial reading
        
        # Variables for readings
        self.std_reading_var = tk.StringVar()
        self.duc_reading_var = tk.StringVar()
        self.reading_data = []  # To store all readings

        # Main container to hold all frames
        self.main_container = tk.Frame(root, bg="#1e1e1e")
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Top frame for info fields and camera side by side
        self.top_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.top_frame.pack(fill=tk.X, pady=2)
        
        # ----------------------------
        # Left Side: Information Fields
        # ----------------------------
        self.info_frame = tk.Frame(self.top_frame, bg="#1e1e1e")
        self.info_frame.pack(side=tk.LEFT, fill=tk.BOTH, padx=5, pady=2)
        
        # Create field labels and entries
        self.fields = [
            {"label": "Name:", "var": tk.StringVar()},
            {"label": "Sl. No.:", "var": tk.StringVar()},
            {"label": "Model / Type No.:", "var": tk.StringVar()},
            {"label": "Sensor:", "var": tk.StringVar()},
            {"label": "Location:", "var": tk.StringVar()},
            {"label": "Code No.:", "var": tk.StringVar()},
            {"label": "Make:", "var": tk.StringVar()},
            {"label": "Range:", "var": tk.StringVar()},
            {"label": "Resolution:", "var": tk.StringVar()},
            {"label": "Cal by:", "var": tk.StringVar()}
        ]
        
        # Create a more compact field layout
        for i, field in enumerate(self.fields):
            frame = tk.Frame(self.info_frame, bg="#1e1e1e")
            frame.pack(fill=tk.X, pady=1)
            
            # Label
            label = tk.Label(frame, text=field["label"], fg="white", bg="#1e1e1e", font=("Arial", 10), width=12, anchor="e")
            label.pack(side=tk.LEFT, padx=2)
            
            # Entry
            entry = tk.Entry(frame, textvariable=field["var"], font=("Arial", 10), 
                            bg="#2d2d2d", fg="white", insertbackground="white", width=20)
            entry.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        # Submit button
        self.submit_button = tk.Button(self.info_frame, text="Submit Data", command=self.submit_data,
                                      font=("Arial", 10), bg="#4CAF50", fg="white", relief=tk.FLAT, padx=8, pady=3)
        self.submit_button.pack(pady=5)

        # ----------------------------
        # Right Side: Camera Feed
        # ----------------------------
        self.camera_frame = tk.Frame(self.top_frame, bg="#1e1e1e")
        self.camera_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=5, pady=2)
        
        self.canvas_width = 920  # Smaller camera view
        self.canvas_height = 280
        
        self.camera_label = tk.Label(self.camera_frame, bd=1, relief="sunken")
        self.camera_label.pack()
        self.cap = cv2.VideoCapture(1)
        self.frame = None
        self.video_thread = threading.Thread(target=self.capture_frames, daemon=True)
        self.video_thread.start()
        self.update_video_feed()

        # ----------------------------
        # Middle: Calibration / Reference Frame (progress bar only)
        # ----------------------------
        self.mid_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.mid_frame.pack(fill=tk.X, pady=2)
        
        self.calib_canvas = tk.Canvas(self.mid_frame, width=self.canvas_width*2, height=50, bg="black")
        self.calib_canvas.pack(fill=tk.X, padx=5, pady=2)
        self.update_calibration_canvas()

        # ----------------------------
        # Control Area: Distance input, readings and buttons in one row
        # ----------------------------
        self.control_area = tk.Frame(self.main_container, bg="#1e1e1e")
        self.control_area.pack(fill=tk.X, pady=2)
        
        # Left side - Distance control
        self.distance_frame = tk.Frame(self.control_area, bg="#1e1e1e")
        self.distance_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        self.distance_label = tk.Label(self.distance_frame, text="Enter Distance (mm):", fg="white", bg="#1e1e1e", font=("Arial", 10))
        self.distance_label.pack(side=tk.LEFT, padx=2)
        
        self.distance_entry = tk.Entry(self.distance_frame, font=("Arial", 10), bg="#2d2d2d", fg="white", width=10)
        self.distance_entry.pack(side=tk.LEFT, padx=2)
        
        self.send_button = tk.Button(self.distance_frame, text="Move", command=self.send_distance, 
                                   font=("Arial", 10), bg="#008CBA", fg="white", relief=tk.FLAT, padx=5, pady=2)
        self.send_button.pack(side=tk.LEFT, padx=2)
        
        # Right side - STD/DUC readings
        self.readings_frame = tk.Frame(self.control_area, bg="#1e1e1e")
        self.readings_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5)
        
        # Standard Reading
        self.std_label = tk.Label(self.readings_frame, text="Std:", fg="white", bg="#1e1e1e", font=("Arial", 10))
        self.std_label.pack(side=tk.LEFT, padx=2)
        
        self.std_entry = tk.Entry(self.readings_frame, textvariable=self.std_reading_var, 
                                font=("Arial", 10), bg="#2d2d2d", fg="white", width=8)
        self.std_entry.pack(side=tk.LEFT, padx=2)
        
        self.use_current_btn = tk.Button(self.readings_frame, text="Use", command=self.use_current_as_std,
                                       font=("Arial", 8), bg="#FFA500", fg="white", relief=tk.FLAT, padx=3, pady=1)
        self.use_current_btn.pack(side=tk.LEFT, padx=1)
        
        # DUC Reading
        self.duc_label = tk.Label(self.readings_frame, text="DUC:", fg="white", bg="#1e1e1e", font=("Arial", 10))
        self.duc_label.pack(side=tk.LEFT, padx=2)
        
        self.duc_entry = tk.Entry(self.readings_frame, textvariable=self.duc_reading_var, 
                                font=("Arial", 10), bg="#2d2d2d", fg="white", width=8)
        self.duc_entry.pack(side=tk.LEFT, padx=2)
        
        self.use_current_duc_btn = tk.Button(self.readings_frame, text="Use", command=self.use_current_as_duc,
                                          font=("Arial", 8), bg="#FFA500", fg="white", relief=tk.FLAT, padx=3, pady=1)
        self.use_current_duc_btn.pack(side=tk.LEFT, padx=1)
        
        # Add Reading button
        self.add_reading_btn = tk.Button(self.readings_frame, text="Add", command=self.add_reading,
                                       font=("Arial", 10), bg="#4CAF50", fg="white", relief=tk.FLAT, padx=5, pady=2)
        self.add_reading_btn.pack(side=tk.LEFT, padx=5)

        # Current position display (centered)
        self.position_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.position_frame.pack(fill=tk.X, pady=2)
        
        self.position_label = tk.Label(self.position_frame, text="Current Position: 0.0000 mm", 
                                     fg="white", bg="#1e1e1e", font=("Arial", 12, "bold"))
        self.position_label.pack(pady=2)

        # ----------------------------
        # Bottom: Data Grid View
        # ----------------------------
        self.grid_frame = tk.Frame(self.main_container, bg="#1e1e1e")
        self.grid_frame.pack(fill=tk.BOTH, expand=True, pady=2)
        
        # Configure the treeview style for dark theme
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
        
        # Create treeview for data grid
        self.data_grid = ttk.Treeview(self.grid_frame, columns=("sl_no", "std_reading", "duc_reading"), show="headings", height=6)
        self.data_grid.heading("sl_no", text="Sl. No.")
        self.data_grid.heading("std_reading", text="Std Reading")
        self.data_grid.heading("duc_reading", text="DUC Reading")
        
        self.data_grid.column("sl_no", width=60)
        self.data_grid.column("std_reading", width=180)
        self.data_grid.column("duc_reading", width=180)
        
        self.data_grid.pack(fill=tk.BOTH, expand=True, side=tk.LEFT)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(self.grid_frame, orient="vertical", command=self.data_grid.yview)
        self.data_grid.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill="y")

        # ----------------------------
        # Start Serial Read Thread
        # ----------------------------
        self.serial_thread = threading.Thread(target=self.read_serial, daemon=True)
        self.serial_thread.start()

    def use_current_as_std(self):
        """Use current position value as standard reading"""
        self.std_reading_var.set(f"{self.current_position:.4f}")
        
    def use_current_as_duc(self):
        """Use current position value as DUC reading"""
        self.duc_reading_var.set(f"{self.current_position:.4f}")
        
    def add_reading(self):
        """Add current readings to the data grid"""
        std_reading = self.std_reading_var.get()
        duc_reading = self.duc_reading_var.get()
        
        if std_reading and duc_reading:
            # Get next serial number
            sl_no = len(self.reading_data) + 1
            
            # Add to data list
            reading_entry = {
                "sl_no": sl_no,
                "std_reading": std_reading,
                "duc_reading": duc_reading
            }
            self.reading_data.append(reading_entry)
            
            # Add to treeview
            self.data_grid.insert("", "end", values=(sl_no, std_reading, duc_reading))
            
            # Clear the entry fields
            self.std_reading_var.set("")
            self.duc_reading_var.set("")

    def submit_data(self):
        """Save the calibration data and readings to a CSV file"""
        # Collect all field data
        data = {field["label"]: field["var"].get() for field in self.fields}
        data["Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Ensure directory exists
        os.makedirs("calibration_logs", exist_ok=True)
        
        # Save main data
        with open("calibration_logs/calibration_data.csv", "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data.keys())
            if not os.path.isfile("calibration_logs/calibration_data.csv") or os.path.getsize("calibration_logs/calibration_data.csv") == 0:
                writer.writeheader()
            writer.writerow(data)
        
        # Save readings data with reference to main data
        if self.reading_data:
            filename = f"calibration_logs/readings_{data['Sl. No.:']}_{datetime.now().strftime('%Y%m%d%H%M%S')}.csv"
            with open(filename, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["sl_no", "std_reading", "duc_reading"])
                writer.writeheader()
                writer.writerows(self.reading_data)
            
        # Show confirmation
        tk.messagebox.showinfo("Data Submitted", "Calibration data has been saved successfully!")

    def send_distance(self):
        distance = self.distance_entry.get()
        if distance:
            try:
                ser.write((distance + "\n").encode())
                # Set target based on input (if valid)
                self.target = float(distance)
            except Exception as e:
                print(f"Error writing to serial: {e}")

    def read_serial(self):
        while True:
            try:
                time.sleep(0.0005)  # read every 0.5 seconds
                if ser.in_waiting > 0:
                    line = ser.readline().decode().strip()
                    try:
                        reading = float(line)
                    except ValueError:
                        continue
                    self.current_position = reading
                    self.position_label.config(text=f"Current Position: {reading:.4f} mm")
                    # Collect first three readings for calibration
                    if len(self.calibration_readings) < 3:
                        self.calibration_readings.append(reading)
                        if len(self.calibration_readings) == 3:
                            self.baseline = sum(self.calibration_readings) / 3.0
            except Exception as e:
                print(f"Error reading from serial: {e}")

    def capture_frames(self):
        while True:
            ret, frame = self.cap.read()
            if ret:
                # Convert to RGB and resize
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame = cv2.resize(frame, (self.canvas_width, self.canvas_height))
                # Draw fixed green plus sign on the frame
                h, w, _ = frame.shape
                cv2.line(frame, (w//2, 0), (w//2, h), (0, 255, 0), 2)
                cv2.line(frame, (0, h//2), (w, h//2), (0, 255, 0), 2)
                self.frame = frame
            else:
                self.frame = None

    def update_video_feed(self):
        if self.frame is not None:
            img = PIL.ImageTk.PhotoImage(image=PIL.Image.fromarray(self.frame))
            self.camera_label.config(image=img)
            self.camera_label.image = img
        self.root.after(30, self.update_video_feed)

    def update_calibration_canvas(self):
        self.calib_canvas.delete("all")
        cw, ch = self.canvas_width*2, 50  # Using full width for progress bar

        # Calculate progress if baseline and target are set
        progress_pct = 0.0
        if self.baseline is not None and self.target is not None and (self.target - self.baseline) != 0:
            progress_pct = (self.current_position - self.baseline) / (self.target - self.baseline)
            progress_pct = max(0.0, min(1.0, progress_pct))
            
        # Draw progress bar (filled rectangle) based on progress_pct
        progress_width = int(cw * progress_pct)
        self.calib_canvas.create_rectangle(0, 0, progress_width, ch, fill="#00cc66", outline="")
        
        # Overlay percentage text and target
        self.calib_canvas.create_text(cw//2, ch//2, text=f"{int(progress_pct * 100)}% of target", 
                                     fill="white", font=("Arial", 14, "bold"))
        
        # Draw target value
        target_text = f"{self.target:.3f} mm" if self.target is not None else "No target set"
        self.calib_canvas.create_text(cw - 80, ch - 10, text=target_text, fill="white", font=("Arial", 10))

        self.root.after(50, self.update_calibration_canvas)

    def on_close(self):
        self.cap.release()
        if 'ser' in globals() and ser.is_open:
            ser.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    root = tk.Tk()
    app = StepperControlApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    app.run()


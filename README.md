# Scale Tape Calibrator

Moves a scale tape by exact distances, shows it through a camera, and records
Std / DUC readings. The app talks over USB to an ESP8266 (NodeMCU), which
drives a stepper motor through a TB6600 driver.

## Wiring

| ESP8266 | Goes to |
|---|---|
| D5 | TB6600 PUL+ |
| D6 | TB6600 DIR+ |
| GND | TB6600 PUL- and DIR- |
| D1 (optional) | end switch at the + end, other side to GND |
| D2 (optional) | end switch at the - end, other side to GND |

- TB6600 **SW1, SW2, SW3 = OFF OFF OFF** (1/32 step). With SW3 ON every move is
  twice as long.
- End switches must be *normally open*. Without them **nothing stops the scale
  at the end of the rail**.

## Firmware

Upload `scale_tape_firmware/scale_tape_firmware.ino` to every board you use
(Arduino IDE, board "NodeMCU 1.0"). STOP, Resume and Start again do not work
with the original firmware, which is kept in `firmware_backup/` for reference.

## Running

Run `dist/ScaleTapeCalibration`, or from source:

    pip install -r requirements.txt
    python3 scale_tape_emc_UI.py

Your user must be in the `dialout` group to use the USB port. Every distance is
a move from where the scale is now: `5` then `-5` returns to the start.
Animations follow the GNOME setting (Settings > Accessibility).
Submit Data saves to `calibration_logs/` next to the program you run.

## Changing the code

    python3 test_motion.py                                   # stop / resume
    python3 test_save.py                                     # saving
    python3 test_ui.py                                       # animations (opens a window)
    g++ -o /tmp/fwtest scale_tape_firmware/test/test.cpp && /tmp/fwtest
    ./build_linux.sh                                         # rebuild the program (Docker)

## Web version (no app needed)

`scale_tape_web/` is a different firmware: the ESP8266 serves its own web page,
with the same wiring, speed and calibration values. A board has either this or
`scale_tape_firmware/`. This one works with `scale_tape_web/scale_tape_web_app.py`,
not with `scale_tape_emc_UI.py`.

![Calibrate page during a move](scale_tape_web/preview/calibrate-light.png)

The camera picture needs the app below. More in `scale_tape_web/preview/`: dark
theme, the switch between them, Network page and phone.

1. Upload `scale_tape_web/scale_tape_web.ino` (board "NodeMCU 1.0", or
   "Generic ESP8266" with flash mode DOUT if that does not start).
2. Join the hotspot **ScaleCalibrate**, password **Scale#9865**, and open
   http://192.168.4.1
3. On the Network page enter your Wi-Fi; the saved one is only a placeholder.
4. On a computer in that Wi-Fi, `python3 scale_tape_web/find_calibrator.py`
   prints the address.

**With the USB camera:** use a one-click app from `scale_tape_web/`. Nothing has to
be installed.

| Computer | File |
|---|---|
| Linux | `ScaleCalibrate` |
| Windows | `ScaleCalibrate.exe` |

![Window of the one-click app](scale_tape_web/preview/app-window.png)

1. Plug the camera into this computer and join the hotspot, or the Wi-Fi the
   scale is in.
2. Double-click the app. It finds the scale and opens http://localhost:8765 in
   your default browser.
3. Press *Show camera* and allow it. Keep the app's window open meanwhile.

The app is needed because browsers do not allow a camera at the board's own
address. If Linux does not start it after a download: `chmod +x ScaleCalibrate`.
Windows may warn about an unknown app: *More info*, *Run anyway*.
Without the app: `python3 scale_tape_web/open_website.py`. To build both apps again
after changing it (needs only Docker): `scale_tape_web/build_apps.sh`.

**Desktop app:** `python3 scale_tape_web/scale_tape_web_app.py` works by USB cable
or, without one, over the network, also while the website is open. Both show the
same move; the board accepts one move at a time.

Good to know:

- The motor stops if no page or app has been in contact for 3 seconds: browser closed,
  phone locked, Wi-Fi lost. Resume continues the move.
- There is no login: anyone on the same Wi-Fi or hotspot can move the scale.
- Readings stay in the browser until you save them as a CSV file.
- If the calibration changes, change it in `scale_tape_emc_UI.py` **and**
  `scale_tape_web/motion.h`.

Tests of the motor control, the desktop app's link and the one-click app:

    python3 scale_tape_web/test/test_app.py
    python3 scale_tape_web/test/test_open_website.py
    g++ -o /tmp/webtest scale_tape_web/test/test.cpp && /tmp/webtest

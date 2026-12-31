<p align="center">
  <img src="scale_tape_web/preview/banner.svg" alt="EMC Scale Tape Calibrator: a glass ruler slides under a round lens at sunset" width="100%">
</p>

<p align="center">
  Moves a scale tape by exact distances, shows it through a USB camera,<br>
  and records the Std and DUC readings.
</p>

<p align="center">
  <a href="#web-version">Web version</a> ·
  <a href="#usb-version">USB version</a> ·
  <a href="#wiring">Wiring</a> ·
  <a href="#changing-the-code">Changing the code</a> ·
  <a href="FOLDER_GUIDE.txt">Folder guide</a>
</p>

<p align="center">
  <img src="scale_tape_web/preview/demo.webp" alt="The website: a 12 mm move is started, stopped, resumed and finished while the theme changes from night to day" width="896">
</p>

## How it works

```mermaid
flowchart LR
  A["Website or app"] -- "Wi-Fi or USB" --> B["ESP8266"]
  B -- "steps" --> C["TB6600 driver"] --> D["Motor and scale tape"]
  D -. "seen by" .-> E["USB camera"] -.-> A
```

There are two versions. A board has the firmware of one or the other.

| | Web version | USB version |
|---|---|---|
| **Control it from** | any browser, or a desktop app | a desktop app |
| **Connection** | Wi-Fi, its own hotspot, or USB | USB |
| **Firmware** | `scale_tape_web/` | `scale_tape_firmware/` |
| **Desktop app** | `scale_tape_web/scale_tape_web_app.py` | `scale_tape_emc_UI.py` |

Wiring, speed and calibration values are the same in both.

> [!WARNING]
> Without end switches **nothing stops the scale at the end of the rail**. Start
> with small moves.

## Web version

The ESP8266 serves its own website. It opens in dark mode; the switch at the top
right changes to light until you reload the page.

1. Upload `scale_tape_web/scale_tape_web.ino` (board "NodeMCU 1.0", or "Generic
   ESP8266" with flash mode DOUT if that does not start).
2. Join the hotspot **ScaleCalibrate**, password **Scale#9865**, and open
   http://192.168.4.1
3. To use your own Wi-Fi, enter it on the Network page; the saved one is only a
   placeholder. `python3 scale_tape_web/find_calibrator.py` prints the scale's
   address in that Wi-Fi.

### With the camera

<img src="scale_tape_web/icon/icon.png" alt="App icon" width="96" align="right">

Browsers do not allow a camera at the board's own address. The one-click app opens
the same website at an address where they do. Nothing has to be installed.

| Computer | App |
|---|---|
| Linux | [`scale_tape_web/ScaleCalibrate`](scale_tape_web/ScaleCalibrate) |
| Windows | [`scale_tape_web/ScaleCalibrate.exe`](scale_tape_web/ScaleCalibrate.exe) |

1. Plug the camera into this computer and join the hotspot, or the Wi-Fi the scale
   is in.
2. Double-click the app. It finds the scale and opens http://localhost:8765 in your
   default browser.
3. Press *Show camera* and allow it. Keep the app's window open meanwhile.

<p align="center">
  <img src="scale_tape_web/preview/calibrate-light.png" alt="Calibrate page with the camera picture during a move" width="49%">
  <img src="scale_tape_web/preview/calibrate-dark-stopped.png" alt="The same page in the dark theme after Stop" width="49%">
</p>

<details>
<summary>More pictures: app window, Network page, phone</summary>
<br>
<p align="center">
  <img src="scale_tape_web/preview/app-window.png" alt="Window of the one-click app" width="420"><br><br>
  <img src="scale_tape_web/preview/network-light.png" alt="Network page" width="68%">
  <img src="scale_tape_web/preview/phone.png" alt="The website on a phone" width="25%">
</p>
</details>

<details>
<summary>The app does not start, or has no icon</summary>
<br>

- **Linux, after a download:** `chmod +x ScaleCalibrate`
- **Linux, icon:** Linux shows no icon on the program file itself.
  `scale_tape_web/add_to_menu.sh` adds the app with its icon to your app menu.
- **Windows warns about an unknown app:** *More info*, then *Run anyway*.
- **Without the app:** `python3 scale_tape_web/open_website.py`
</details>

### Desktop app

`python3 scale_tape_web/scale_tape_web_app.py` works by USB cable or, without one,
over the network, also while the website is open. Both show the same move; the
board accepts one move at a time.

### Good to know

- The motor stops if no page or app has been in contact for 3 seconds: browser
  closed, phone locked, Wi-Fi lost. Resume continues the move.
- There is no login: anyone on the same Wi-Fi or hotspot can move the scale.
- Readings stay in the browser until you save them as a CSV file.

## USB version

1. Upload `scale_tape_firmware/scale_tape_firmware.ino` (Arduino IDE, board "NodeMCU
   1.0"). STOP, Resume and Start again do not work with the original firmware, which
   is kept in `firmware_backup/` for reference.
2. Run `dist/ScaleTapeCalibration` (made by `./build_linux.sh`), or from source:

       pip install -r requirements.txt
       python3 scale_tape_emc_UI.py

Your user must be in the `dialout` group to use the USB port. Submit Data saves to
`calibration_logs/` next to the program you run. Animations follow the GNOME setting
(Settings > Accessibility).

In both versions every distance is a move from where the scale is now: `5` then `-5`
returns to the start.

## Wiring

| ESP8266 | Goes to |
|---|---|
| D5 | TB6600 PUL+ |
| D6 | TB6600 DIR+ |
| GND | TB6600 PUL- and DIR- |
| D1 (optional) | end switch at the + end, other side to GND |
| D2 (optional) | end switch at the - end, other side to GND |

- TB6600 **SW1, SW2, SW3 = OFF OFF OFF** (1/32 step). With SW3 ON every move is twice
  as long.
- End switches must be *normally open*.

## Changing the code

If the calibration changes, change it in `scale_tape_emc_UI.py` **and**
`scale_tape_web/motion.h`.

<details>
<summary>Tests, none of them moves the real scale</summary>

    # USB version
    python3 test_motion.py                                   # stop / resume
    python3 test_save.py                                     # saving
    python3 test_ui.py                                       # animations (opens a window)
    g++ -o /tmp/fwtest scale_tape_firmware/test/test.cpp && /tmp/fwtest

    # Web version
    python3 scale_tape_web/test/test_app.py                  # desktop app's link
    python3 scale_tape_web/test/test_open_website.py         # one-click app
    g++ -o /tmp/webtest scale_tape_web/test/test.cpp && /tmp/webtest
</details>

Building the programs needs only Docker:

    ./build_linux.sh                  # USB version: dist/ScaleTapeCalibration
    scale_tape_web/build_apps.sh      # one-click apps for Linux and Windows

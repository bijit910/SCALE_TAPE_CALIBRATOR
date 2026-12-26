# Stepper rig: version history

Hardware: NodeMCU (ESP8266) -> TB6600 -> NEMA17 (17HS3401S). Serial 115200 baud.

## What is and is not included

- `tape5.py` is the PC program you uploaded. It is included exactly as you sent it; I have not changed it.
- I never saw `tape3.py`, `tape4.py` or any other earlier version of the PC program, so they cannot be reproduced here. If you upload them I can add them and describe the differences.
- Everything else below is the ESP8266 firmware, in the order it was written.
- To open a sketch in the Arduino IDE, put it in a folder with the same name as the file (for example `08_tape5_protocol_current_active_high/08_tape5_protocol_current_active_high.ino`). The IDE offers to do this when you open a loose .ino file.

## Firmware versions

| File | What it does | What changed from the previous version |
|---|---|---|
| `01_basic_one_rev_test.ino` | Turns 1 revolution forward, then 1 back, forever | First test sketch. Assumes 1/16 microstepping and active-high wiring (D5 pulses, D6 direction) |
| `02_rotations_serial.ino` | Serial Monitor commands such as `5 CW` or `2.5 CCW` | Your uploaded `ACTUATORTESTCODE.ino`. Adds serial input of rotations and direction (`CW`, `CCW`, `F`, `R`) |
| `03_standalone_button.ino` | No PC: rotations and direction are constants in the code; runs at power-up and on a button (D1 to GND) | Requested for running independently. Removes serial input |
| `04_mm_commands_first_attempt.ino` | Accepts `<mm>`, `REL <mm>`, `<rotations> CW\|CCW`, `STOP`, `ZERO`; echoes input as `RX: ...` | First attempt at working with the PC program before its protocol was known. Uses 800 steps/mm. Prints the position as `POS:<mm>`, which the PC program cannot read, and the program's `G10` commands were rejected as unknown |
| `05_tape5_protocol_no_limits.ino` | Speaks the `tape5.py` protocol: `G<mm>`, `R<mm>`, `X`, `Z`. Streams the position as plain numbers. Smooth acceleration and deceleration | Rewritten after reading `tape5.py`. Replies `OK`, `DONE`, `ERR ...`. Non-blocking, so `X` works mid-move |
| `06_tape5_protocol_with_limits.ino` | Same as 05 plus software travel limits | Adds `MIN_MM` and `MAX_MM`. A move outside them is rejected with `ERR limit`. Set `MAX_MM` to the real travel (920 is a placeholder) |
| `07_tape5_protocol_active_low_wiring.ino` | Same as 06 but with inverted step signal | Written for the wiring where D5 and D6 were on PUL- and DIR- (common-anode): pins idle HIGH, step pulse is LOW |
| `08_tape5_protocol_current_active_high.ino` | Same as 06 (this is the current `tape_firmware.ino`) | Reverts 07 after the wiring changed to D5 on PUL+ and D6 on DIR+ (ENA+, ENA-, DIR-, PUL- on GND): pins idle LOW, step pulse is HIGH |
| `09_rotations_with_S_stop.ino` | Version 02 plus an immediate stop | Typing `S` and pressing Enter during a move stops it within one step and reports the rotations completed. Abrupt stop, no deceleration |

## Commands

- Versions 02 and 09: `5 CW`, `5 CCW`, `2.5 CW`, `3 F`, `3 R`; 09 also accepts `S`.
- Versions 05 to 08 (used by `tape5.py`): `G10` go to 10 mm, `R10` move 10 mm relative, `X` stop with deceleration, `Z` set position to 0.

## Which one to use now

- With `tape5.py`: `08_tape5_protocol_current_active_high.ino`, if your wiring is D5 on PUL+ and D6 on DIR+. If D5 and D6 are on PUL- and DIR- instead, use `07`.
- Testing from the Serial Monitor: `09_rotations_with_S_stop.ino`.

"""Animations always end in the right state. Needs a screen, no hardware:
python3 test_ui.py"""
import time
import tkinter as tk
from types import SimpleNamespace

import scale_tape_emc_UI as app

app.open_serial = lambda: None    # never touch the real motor or camera
app.cv2.VideoCapture = lambda *_: SimpleNamespace(
    isOpened=lambda: False, read=lambda: (False, None), release=lambda: None)

root = tk.Tk()
ui = app.StepperControlApp(root)


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(.002)


def check(theme):
    colors = app.THEMES[theme]
    assert ui.theme == theme and app.TEXT.lower() == colors["TEXT"].lower()
    assert ui.distance_entry.cget("bg").lower() == colors["FIELD"].lower()
    assert ui.canvas.itemcget(ui.status_item, "fill").lower() == colors["MUTED"].lower()
    for button, box in ui.buttons:
        goal = "gone" if not button.visible else (
            button.look if button.enabled else "off")
        assert button.shown[0].tobytes() == button.looks[goal][0].tobytes()
        assert button.looks["gone"][0].tobytes() == ui.backdrop.crop(box).tobytes()


for app.ANIMATE in (True, False):
    pump(.4)
    check("dark")
    ui.toggle_theme()
    assert ("theme" in ui.canvas.animations) == app.ANIMATE    # it does fade
    pump(.1)
    ui.toggle_theme()    # change your mind during the fade
    pump(.05)
    ui.toggle_theme()
    ui.theme_button.show("hover")    # the mouse moves during the fade
    pump(.6)
    check("light")
    ui.theme_button.show("normal")
    ui.toggle_theme()
    pump(.05)
    ui.draw()            # the window is resized during the fade
    pump(.5)
    check("dark")

    for state, shown in (("stopped", "normal"), ("moving", "hidden"),
                         ("stopped", "normal"), ("idle", "hidden")):
        ui.motion.state = state
        ui.refresh()
        pump(.4)
        assert ui.canvas.itemcget(ui.stopped_items[0], "state") == shown
        check("dark")

ui.on_close()
print("all UI tests passed")

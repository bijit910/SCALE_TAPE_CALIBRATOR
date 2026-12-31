"""The app's link to the board, without hardware:
python3 scale_tape_web/test/test_app.py"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import scale_tape_web_app as app

asked, slow, broken = [], threading.Event(), threading.Event()


def board(command):
    asked.append(command)
    if command.startswith("move"):
        slow.wait(2)    # the board takes its time
    if broken.is_set():
        raise OSError("cable pulled out")
    if command == "move 9999":
        return {"error": "too far"}
    return {"move": 7, "state": "idle"}


def until(condition):
    end = time.monotonic() + 3
    while not condition():
        assert time.monotonic() < end
        time.sleep(.01)


def connect(self):
    if not broken.is_set():
        self.ask, self.status = board, board("status")


app.Link.connect = connect
link = app.Link()
link.send("move 1")
assert link.refusal and link.commands.empty()    # not connected yet: refused, not kept
link.start()
until(lambda: link.status)

link.send("move 1")
until(lambda: "move 1" in asked)
link.send("move 2")
link.stop()    # overtakes move 2, which must never happen
slow.set()
until(lambda: "stop" in asked)
time.sleep(.4)
assert "move 2" not in asked and link.my_move == 7

link.refusal = None
link.send("move 9999")
until(lambda: link.refusal == "too far")

slow.clear()
link.send("move 3")
until(lambda: "move 3" in asked)
link.send("move 4")
broken.set()
slow.set()
until(lambda: link.status is None)
broken.clear()
until(lambda: link.status)
time.sleep(.4)
assert "move 4" not in asked    # not carried out after reconnecting
link.running = False
link.join(3)
print("all link tests passed")

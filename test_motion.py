"""Stop / resume / start again, without hardware:  python3 test_motion.py"""
import scale_tape_emc_UI as app

now = 0.0
app.time.monotonic = lambda: now


class Rig:
    """Fake board: moves only as far as a test says."""

    def __init__(self):
        self.where, self.sent = 0.0, []
        self.motion = app.Motion(self.sent.append)

    def travel(self, distance=None):
        """Run the last command, or only part of it, then go quiet."""
        global now
        distance = self.sent[-1] if distance is None else distance
        self.motion.report(0.0)
        self.motion.report(round(distance, 4))
        self.where += distance
        now += 1
        self.motion.poll()


def near(a, b):
    assert abs(a - b) < 0.002, (a, b)


for sign in (1, -1):
    total = app.compensated_command(sign * 50)

    # stop twice, resume twice: ends exactly one full move from the start
    rig = Rig(); m = rig.motion
    m.start(sign * 50, total)
    m.stop_requested(); rig.travel(sign * 20)
    assert m.state == "stopped"
    m.resume(); near(rig.sent[-1], total - sign * 20)
    m.stop_requested(); rig.travel(sign * 10)
    near(m.position, sign * 30)
    m.resume(); rig.travel()
    assert m.state == "done"; near(rig.where, total); near(m.position, total)

    # start again: back to the start, then the full move by itself
    rig = Rig(); m = rig.motion
    m.start(sign * 50, total)
    m.stop_requested(); rig.travel(sign * 20)
    m.start_again(); near(rig.sent[-1], -sign * 20)
    rig.travel()
    near(rig.where, 0); near(rig.sent[-1], total); assert m.state == "moving"
    rig.travel()
    assert m.state == "done"; near(rig.where, total)

    # stop while going back, then resume: still goes back first
    rig = Rig(); m = rig.motion
    m.start(sign * 50, total)
    m.stop_requested(); rig.travel(sign * 20)
    m.start_again(); m.stop_requested(); rig.travel(-sign * 5)
    assert m.state == "stopped"; near(m.position, sign * 15)
    m.resume(); rig.travel(); rig.travel()
    assert m.state == "done"; near(rig.where, total)

# a double click on Resume or Start again sends one command
for button in ("resume", "start_again"):
    rig = Rig(); m = rig.motion
    m.start(50, 50.0); m.stop_requested(); rig.travel(20)
    getattr(m, button)(); getattr(m, button)()
    assert len(rig.sent) == 2

# STOP pressed just as it gets back must not start the full move
rig = Rig(); m = rig.motion
m.start(50, 50.0); m.stop_requested(); rig.travel(20)
m.start_again(); m.stop_requested(); rig.travel()
assert m.state == "stopped" and len(rig.sent) == 2

# a refused move changes nothing; a late error during a move is ignored
rig = Rig(); m = rig.motion
m.start(5, 5.0); rig.travel()
m.start(2000, 2000.4); m.refused()
assert (m.state, m.desired, m.position) == ("done", 5, 5.0)
m.start(5, 5.0); m.report(1.0); m.refused()
assert m.state == "moving"

# lost connection: not reported as finished, and nothing is sent
rig = Rig(); m = rig.motion
m.start(50, 50.0); rig.travel(20)
assert m.state == "failed" and len(rig.sent) == 1
print("all motion tests passed")

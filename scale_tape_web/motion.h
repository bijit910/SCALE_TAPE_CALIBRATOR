// Calibration and motor control. Values copied from scale_tape_emc_UI.py.
#pragma once
#include <math.h>

const double REGRESSION_INTERCEPT = -0.013;    // mm
const double REGRESSION_SLOPE     = 0.99979;
const double STEPS_PER_MM = 640.0;     // TB6600 at 1/32 (SW1-SW3 all OFF)
const double MAX_MOVE_MM  = 1000.0;    // longest single move; catches typing mistakes

const int STEP_PIN      = 14;   // D5
const int DIR_PIN       = 12;   // D6
const int END_PLUS_PIN  = 5;    // D1, optional end switch (normally open, to GND)
const int END_MINUS_PIN = 4;    // D2, the same at the other end

const uint32_t TICK_US = 200;                          // two ticks per motor step
const uint32_t MAX_SILENT_TICKS = 3000000 / TICK_US;   // 3 s

inline double compensatedCommand(double desired) {
  if (desired == 0) return 0;
  return copysign((fabs(desired) - REGRESSION_INTERCEPT) / REGRESSION_SLOPE, desired);
}

inline double actualPosition(double commanded) {
  return copysign(fmax(0.0, REGRESSION_INTERCEPT + REGRESSION_SLOPE * fabs(commanded)),
                  commanded);
}

// One move that can be stopped, resumed or started again. Positions are motor
// steps from where the move began. tick() runs in the timer interrupt.
struct Motion {
  enum State { IDLE, MOVING, STOPPED, DONE, END_OF_RAIL };
  State state = IDLE;
  bool returning = false;      // going back before starting again
  bool lostContact = false;    // stopped because no browser was asking any more
  double desired = 0;          // mm, as typed
  long total = 0;              // the full move, compensated
  unsigned moves = 0;          // lets the page notice a new move

  volatile long pos = 0;
  volatile long target = 0;
  volatile int dir = 1;
  volatile bool running = false, atEnd = false, silent = false;
  volatile uint32_t silentTicks = 0;
  volatile bool high = false;
  volatile int pressed = 0;

  __attribute__((always_inline)) inline void tick() {
    if (high) {
      digitalWrite(STEP_PIN, LOW);
      high = false;
      return;
    }
    if (!running) return;
    if (pos == target) {
      running = false;
    } else if (silentTicks > MAX_SILENT_TICKS) {
      silent = true;
      running = false;
    } else if (digitalRead(dir > 0 ? END_PLUS_PIN : END_MINUS_PIN) == LOW) {
      pressed = pressed + 1;
      if (pressed >= 3) {      // three times, so noise does not count
        atEnd = true;
        running = false;
      }
    } else {
      pressed = 0;
      digitalWrite(STEP_PIN, HIGH);
      high = true;
      pos = pos + dir;
    }
    silentTicks = silentTicks + 2;
  }

  void heard() { silentTicks = 0; }    // a browser is watching

  void go(long to) {
    target = to;
    dir = to < pos ? -1 : 1;
    digitalWrite(DIR_PIN, dir > 0 ? HIGH : LOW);
    pressed = 0;
    atEnd = silent = lostContact = false;
    heard();
    high = true;    // first step one tick later: the driver must see DIR first
    state = MOVING;
    running = true;
  }

  void start(double mm) {
    desired = mm;
    total = lround(compensatedCommand(mm) * STEPS_PER_MM);
    returning = false;
    pos = 0;
    moves++;
    go(total);
  }

  void stop() {
    if (state != MOVING) return;
    running = false;
    // update() would begin the second half of "start again" here
    if (atEnd || silent || (pos == target && !returning)) update();
    else state = STOPPED;
  }

  void resume() {
    if (state == STOPPED) go(returning ? 0 : total);
  }

  void startAgain() {
    if (state != STOPPED) return;
    returning = true;
    go(0);
  }

  // Call often: notices the end of a move and starts the next part.
  void update() {
    if (state != MOVING || running) return;
    if (atEnd) {
      state = END_OF_RAIL;
    } else if (silent) {
      state = STOPPED;
      lostContact = true;
    } else if (returning) {
      returning = false;
      go(total);
    } else {
      state = DONE;
    }
  }
};

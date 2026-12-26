const int STEP_PIN = D5;
const int DIR_PIN  = D6;

// ---------- SET THESE ----------
const float STEPS_PER_MM = 800.0;   // your calibrated value (assumes the DIP switches are at the setting it was calibrated at)
const float MAX_SPEED    = 3.0;     // mm/s, raise gradually once it runs reliably
const float START_SPEED  = 0.5;     // mm/s, speed at the start of a move
const float ACCEL        = 10.0;    // mm/s^2
const bool  POS_LEVEL    = HIGH;    // DIR level for increasing position; swap if it moves the wrong way
const float MIN_MM       = 0.0;     // lowest allowed position (mm)
const float MAX_MM       = 920.0;   // highest allowed position (mm), set to your real travel
// -------------------------------

long curSteps = 0;                  // current position in steps (0 = home)
long tgtSteps = 0;
long startSteps = 0;
int  dirSign = 1;
bool moving = false;
unsigned long nextStepUs = 0;
unsigned long lastReportMs = 0;
float curSpeed = 0;                 // steps/s

void reportPos() {
  Serial.println(curSteps / STEPS_PER_MM, 4);
  lastReportMs = millis();
}

void startMove(long target) {
  if (target == curSteps) {
    Serial.println("OK");
    Serial.println("DONE");
    reportPos();
    return;
  }
  tgtSteps = target;
  startSteps = curSteps;
  dirSign = (target > curSteps) ? 1 : -1;
  digitalWrite(DIR_PIN, dirSign > 0 ? POS_LEVEL : !POS_LEVEL);
  delayMicroseconds(20);            // direction setup time
  curSpeed = START_SPEED * STEPS_PER_MM;
  nextStepUs = micros();
  moving = true;
  Serial.println("OK");
}

void handleLine(String line) {
  line.trim();
  line.toUpperCase();
  if (line.length() == 0) return;

  char c = line[0];
  if (c == 'X') {
    if (moving) {
      // decelerate to a stop
      float a = ACCEL * STEPS_PER_MM;
      long brake = (long)(curSpeed * curSpeed / (2.0 * a)) + 1;
      long stopAt = curSteps + dirSign * brake;
      if ((dirSign > 0 && stopAt < tgtSteps) || (dirSign < 0 && stopAt > tgtSteps)) tgtSteps = stopAt;
    }
    Serial.println("OK");
  } else if (c == 'Z') {
    moving = false;
    curSteps = tgtSteps = startSteps = 0;
    Serial.println("OK");
    reportPos();
  } else if (c == 'G' || c == 'R') {
    float mm = line.substring(1).toFloat();
    long steps = (long)(mm * STEPS_PER_MM + (mm >= 0 ? 0.5 : -0.5));
    if (moving) {
      Serial.println("ERR busy");
      return;
    }
    long target = (c == 'G') ? steps : curSteps + steps;
    if (target < (long)(MIN_MM * STEPS_PER_MM) || target > (long)(MAX_MM * STEPS_PER_MM)) {
      Serial.println("ERR limit");
      return;
    }
    startMove(target);
  } else {
    Serial.print("ERR unknown: ");
    Serial.println(line);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(STEP_PIN, HIGH);     // idle HIGH: wiring is active-low ("-" terminals on the pins)
  digitalWrite(DIR_PIN, HIGH);
  delay(500);
  Serial.println();
  Serial.println("READY");
}

void loop() {
  if (Serial.available()) {
    handleLine(Serial.readStringUntil('\n'));
  }

  if (moving) {
    unsigned long now = micros();
    if ((long)(now - nextStepUs) >= 0) {
      digitalWrite(STEP_PIN, LOW);      // active-low step pulse
      delayMicroseconds(10);
      digitalWrite(STEP_PIN, HIGH);
      curSteps += dirSign;

      if (curSteps == tgtSteps) {
        moving = false;
        Serial.println("DONE");
        reportPos();
      } else {
        // trapezoidal speed profile: ramp up from start, ramp down to the target
        float a      = ACCEL * STEPS_PER_MM;
        float vmax   = MAX_SPEED * STEPS_PER_MM;
        float vstart = START_SPEED * STEPS_PER_MM;
        float done   = (float)labs(curSteps - startSteps);
        float left   = (float)labs(tgtSteps - curSteps);
        float vUp    = sqrtf(vstart * vstart + 2.0f * a * done);
        float vDown  = sqrtf(vstart * vstart + 2.0f * a * left);
        float v = vUp < vDown ? vUp : vDown;
        if (v > vmax) v = vmax;
        curSpeed = v;
        nextStepUs += (unsigned long)(1000000.0f / v);
      }
    }
  }

  // stream the position: fast while moving, slow when idle
  unsigned long ms = millis();
  if (ms - lastReportMs >= (moving ? 50UL : 250UL)) {
    reportPos();
  }
  yield();
}

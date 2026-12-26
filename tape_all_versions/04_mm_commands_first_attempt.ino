// First attempt at matching the PC program: accepts "<mm>", "REL <mm>", "<rotations> CW|CCW", STOP, ZERO.
// Echoes every line as "RX: ...". Printed the position as "POS:<mm>", which the PC program does not
// recognise (it expects plain numbers): replaced by version 05.
// STEPS_PER_MM set to 800 (your calibrated value) instead of the original MM_PER_REV placeholder.

const int STEP_PIN = D5;
const int DIR_PIN  = D6;

// ---------- SET THESE ----------
const float STEPS_PER_MM  = 800.0;  // your calibrated value
const int   MICROSTEPS    = 16;     // must match the DIP switches
const int   STEP_DELAY_US = 400;    // time between steps; raise it if the motor stalls
const bool  POS_LEVEL     = HIGH;   // DIR level for increasing position; swap if it moves the wrong way
// -------------------------------

const long  STEPS_PER_REV = 200L * MICROSTEPS;

long curSteps = 0;                 // current position in steps (0 = home)
long tgtSteps = 0;
unsigned long lastStepUs = 0;
bool moving = false;

void reportPos() {
  Serial.print("POS:");
  Serial.println(curSteps / STEPS_PER_MM, 4);
}

void setup() {
  Serial.begin(115200);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(STEP_PIN, LOW);
  digitalWrite(DIR_PIN, LOW);
  delay(500);
  Serial.println();
  Serial.println("Ready. Accepts: <mm> | REL <mm> | <rotations> CW|CCW | STOP | ZERO");
}

void handleLine(String line) {
  line.trim();
  line.toUpperCase();
  if (line.length() == 0) return;

  Serial.print("RX: ");
  Serial.println(line);

  if (line.indexOf("STOP") >= 0) {
    tgtSteps = curSteps;
    moving = false;
    Serial.println("STOPPED");
    reportPos();
    return;
  }

  if (line.indexOf("ZERO") >= 0 || line.indexOf("HOME") >= 0) {
    curSteps = tgtSteps = 0;
    moving = false;
    Serial.println("ZEROED");
    reportPos();
    return;
  }

  // find the first number in the line
  int idx = -1;
  for (unsigned int i = 0; i < line.length(); i++) {
    char c = line[i];
    if (isDigit(c) || ((c == '-' || c == '+' || c == '.') && i + 1 < line.length() && (isDigit(line[i + 1]) || line[i + 1] == '.'))) {
      idx = i;
      break;
    }
  }
  if (idx < 0) {
    Serial.println("Unknown command");
    return;
  }
  float v = line.substring(idx).toFloat();

  if (line.indexOf("CCW") >= 0 || line.indexOf("CW") >= 0) {
    // rotations mode, always relative
    bool ccw = line.indexOf("CCW") >= 0;
    long steps = (long)(fabs(v) * STEPS_PER_REV + 0.5);
    tgtSteps = curSteps + (ccw ? -steps : steps);
  } else if (line.indexOf("REL") >= 0 || line.indexOf("INC") >= 0) {
    tgtSteps = curSteps + (long)(v * STEPS_PER_MM + (v >= 0 ? 0.5 : -0.5));
  } else {
    // default: absolute position in mm
    tgtSteps = (long)(v * STEPS_PER_MM + (v >= 0 ? 0.5 : -0.5));
  }

  if (tgtSteps != curSteps) {
    digitalWrite(DIR_PIN, (tgtSteps > curSteps) ? POS_LEVEL : !POS_LEVEL);
    delayMicroseconds(10);
    moving = true;
    Serial.println("MOVING");
  } else {
    reportPos();
  }
}

void loop() {
  // read commands without blocking, so STOP works mid-move
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    handleLine(line);
  }

  if (moving) {
    unsigned long now = micros();
    if (now - lastStepUs >= (unsigned long)STEP_DELAY_US) {
      lastStepUs = now;
      digitalWrite(STEP_PIN, HIGH);
      delayMicroseconds(10);
      digitalWrite(STEP_PIN, LOW);
      curSteps += (tgtSteps > curSteps) ? 1 : -1;
      if (curSteps == tgtSteps) {
        moving = false;
        Serial.println("DONE");
        reportPos();
      }
    }
  }
  yield();
}

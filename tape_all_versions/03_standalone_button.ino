// Standalone version: no PC needed. Edit ROTATIONS and CLOCKWISE, upload.
// Runs once at power-up and again each time a button between D1 and GND is pressed.

// ---------- SETTINGS: edit these ----------
const float ROTATIONS     = 5.0;     // number of rotations
const bool  CLOCKWISE     = true;    // true = CW, false = CCW
const bool  RUN_ON_BOOT   = true;    // run once at power-up
// -------------------------------------------

const int STEP_PIN   = D5;
const int DIR_PIN    = D6;
const int BUTTON_PIN = D1;           // button between D1 and GND (optional)

const int   MICROSTEPS    = 16;                  // must match the DIP switches
const long  STEPS_PER_REV = 200L * MICROSTEPS;   // 3200 at 1/16
const int   STEP_DELAY_US = 400;                 // lower = faster; raise it if the motor stalls
const bool  CW_LEVEL      = HIGH;                // swap to LOW if CW turns the wrong way

void moveSteps(long steps, bool cw) {
  digitalWrite(DIR_PIN, cw ? CW_LEVEL : !CW_LEVEL);
  delayMicroseconds(10);
  for (long i = 0; i < steps; i++) {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(10);
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(STEP_DELAY_US);
    if ((i & 0xFF) == 0) yield();    // keeps the ESP8266 watchdog happy
  }
}

void runMove() {
  long steps = (long)(ROTATIONS * STEPS_PER_REV + 0.5);
  moveSteps(steps, CLOCKWISE);
}

void setup() {
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);
  digitalWrite(STEP_PIN, LOW);
  digitalWrite(DIR_PIN, LOW);

  delay(500);                        // let the power settle
  if (RUN_ON_BOOT) runMove();
}

void loop() {
  if (digitalRead(BUTTON_PIN) == LOW) {
    delay(30);                       // debounce
    if (digitalRead(BUTTON_PIN) == LOW) {
      runMove();
      while (digitalRead(BUTTON_PIN) == LOW) yield();   // wait for release
    }
  }
  yield();
}

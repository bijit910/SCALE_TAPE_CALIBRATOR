// First test: 1 revolution forward, 1 revolution back (1/16 microstepping, active-high wiring)
const int STEP_PIN = D5;
const int DIR_PIN  = D6;

const int STEPS_PER_REV = 3200;   // 200 x 16 microsteps
const int STEP_DELAY_US = 400;    // lower = faster; raise it if the motor stalls

void setup() {
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(STEP_PIN, LOW);
  digitalWrite(DIR_PIN, LOW);
}

void moveSteps(long steps, bool forward) {
  digitalWrite(DIR_PIN, forward ? HIGH : LOW);
  delayMicroseconds(10);              // direction setup time
  for (long i = 0; i < steps; i++) {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(10);            // pulse width (at least ~5 us)
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(STEP_DELAY_US);
    if ((i & 0xFF) == 0) yield();     // keeps the ESP8266 watchdog happy
  }
}

void loop() {
  moveSteps(STEPS_PER_REV, true);     // 1 revolution forward
  delay(1000);
  moveSteps(STEPS_PER_REV, false);    // 1 revolution back
  delay(1000);
}

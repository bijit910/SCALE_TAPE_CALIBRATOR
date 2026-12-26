// Rotations sketch (version 02) plus an immediate stop: type S and press Enter during a move.
const int STEP_PIN = D5;
const int DIR_PIN  = D6;

const int   MICROSTEPS     = 16;                 // must match the DIP switches
const long  STEPS_PER_REV  = 200L * MICROSTEPS;  // 3200 at 1/16
const int   STEP_DELAY_US  = 400;                // lower = faster; raise it if the motor stalls
const bool  CW_LEVEL       = HIGH;               // swap to LOW if CW turns the wrong way

void setup() {
  Serial.begin(115200);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  digitalWrite(STEP_PIN, LOW);
  digitalWrite(DIR_PIN, LOW);
  delay(500);
  Serial.println();
  Serial.println("Ready. Enter: <rotations> <CW|CCW>   e.g. 5 CW   (S = stop)");
}

// returns true if an S/s character has arrived
bool stopRequested() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'S' || c == 's') return true;
  }
  return false;
}

// returns the number of steps actually taken
long moveSteps(long steps, bool cw) {
  digitalWrite(DIR_PIN, cw ? CW_LEVEL : !CW_LEVEL);
  delayMicroseconds(10);              // direction setup time
  long i;
  for (i = 0; i < steps; i++) {
    if (Serial.available() && stopRequested()) break;   // stop immediately
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(10);            // pulse width (at least ~5 us)
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(STEP_DELAY_US);
    if ((i & 0xFF) == 0) yield();     // keeps the ESP8266 watchdog happy
  }
  digitalWrite(STEP_PIN, LOW);
  return i;
}

void loop() {
  if (!Serial.available()) return;

  String line = Serial.readStringUntil('\n');
  line.trim();
  line.toUpperCase();
  if (line.length() == 0) return;

  if (line == "S") {
    Serial.println("Nothing running");
    return;
  }

  int sp = line.indexOf(' ');
  if (sp < 0) {
    Serial.println("Error: use <rotations> <CW|CCW>");
    return;
  }

  float rotations = line.substring(0, sp).toFloat();
  String dir = line.substring(sp + 1);
  dir.trim();

  bool cw;
  if (dir == "CW" || dir == "F")        cw = true;
  else if (dir == "CCW" || dir == "R")  cw = false;
  else {
    Serial.println("Error: direction must be CW or CCW");
    return;
  }

  if (rotations <= 0) {
    Serial.println("Error: rotations must be greater than 0");
    return;
  }

  long steps = (long)(rotations * STEPS_PER_REV + 0.5);
  Serial.print("Moving ");
  Serial.print(rotations);
  Serial.print(" rotations ");
  Serial.println(cw ? "CW" : "CCW");

  long done = moveSteps(steps, cw);

  if (done < steps) {
    Serial.print("Stopped after ");
    Serial.print((float)done / STEPS_PER_REV);
    Serial.println(" rotations");
  } else {
    Serial.println("Done");
  }
}

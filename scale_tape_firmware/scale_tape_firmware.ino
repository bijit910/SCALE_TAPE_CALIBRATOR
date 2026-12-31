// Firmware for scale_tape_emc.py / scale_tape_emc_UI.py (ESP8266 + TB6600).
// Based on firmware_backup/board_firmware_recovered; same pins, scale and speed.
//
// Commands, one per line, 115200 baud:
//   12.3456   move that many mm from where the scale is now; negative = back
//   X         stop now
// Reports: signed distance travelled in the current move, in mm.
// Optional end switches (normally open, to GND): D1 at the + end, D2 at the - end.
// Errors start with "ERR", which the app shows in its window.

const int STEP_PIN = 14;   // D5
const int DIR_PIN  = 12;   // D6
const int END_PLUS_PIN  = 5;   // D1
const int END_MINUS_PIN = 4;   // D2

const float STEPS_PER_MM = 640.0;    // TB6600 at 1/32 (SW1-SW3 all OFF)
const float MAX_MOVE_MM  = 1001.0;   // longest single move; catches typing mistakes
const int   REPORT_EVERY = 10;       // steps

char line[24];
unsigned int lineLen = 0;
bool skipLine = false;

// Collects serial input; true once a full line is in `line`.
// Shared by idle and moving so a command is never split between the two.
// Any X is a stop at once, even after noise on the cable: no move contains an X.
bool readLine() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == 'X' || c == 'x') {
      strcpy(line, "X");
      lineLen = 0;
      skipLine = true;
      return true;
    }
    if (skipLine) {
      skipLine = c != '\n';
      continue;
    }
    if (c == '\n') {
      bool tooLong = lineLen >= sizeof(line);
      line[tooLong ? 0 : lineLen] = '\0';
      lineLen = 0;
      if (tooLong) Serial.println("ERR line too long");
      else if (line[0]) return true;
      continue;
    }
    if (lineLen < sizeof(line) - 1) line[lineLen++] = c;
    else lineLen = sizeof(line);
  }
  return false;
}

bool isStop() {
  return line[0] == 'X';
}

void report(long signedSteps) {
  Serial.println(signedSteps / STEPS_PER_MM, 4);
}

// Checked three times so electrical noise does not count as a pressed switch.
bool atEnd(int dir) {
  for (int i = 0; i < 3; i++) {
    if (digitalRead(dir > 0 ? END_PLUS_PIN : END_MINUS_PIN) == HIGH) return false;
    delayMicroseconds(5);
  }
  return true;
}

void moveMM(float mm) {
  int dir = mm < 0 ? -1 : 1;
  long steps = round(fabs(mm) * STEPS_PER_MM);
  digitalWrite(DIR_PIN, dir > 0 ? HIGH : LOW);

  // The app averages the first 3 readings it gets as its zero for the progress bar.
  for (int i = 0; i < 3; i++) report(0);

  long done = 0;
  bool stopped = false;
  while (done < steps && !stopped) {
    if (atEnd(dir)) {
      Serial.println("ERR end of rail");
      break;
    }
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(200);
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(200);
    done++;

    if (done % REPORT_EVERY == 0) report(dir * done);   // println also feeds the watchdog
    if (readLine()) {
      if (isStop()) stopped = true;
      else Serial.println("ERR busy");
    }
  }

  if (stopped) Serial.println("STOPPED");
  report(dir * done);   // exact end position
}

void setup() {
  pinMode(DIR_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(END_PLUS_PIN, INPUT_PULLUP);
  pinMode(END_MINUS_PIN, INPUT_PULLUP);
  Serial.begin(115200);
  Serial.println("\nEnter distance in mm:");
}

void loop() {
  if (!readLine() || isStop()) return;

  char *end;
  float mm = strtod(line, &end);
  if (end == line || *end != '\0' || !isfinite(mm)) {
    Serial.println("ERR not a number");
  } else if (fabs(mm) > MAX_MOVE_MM) {
    Serial.println("ERR move too long");
  } else {
    moveMM(mm);
  }
}

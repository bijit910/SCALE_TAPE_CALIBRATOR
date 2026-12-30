// Recovered from the compiled firmware read off the ESP8266 on 2026-12-30.
// Behaviour and values are the board's; names and comments are not the originals.
// Protocol: send a distance in mm. Every move is RELATIVE to where the scale is now.
// While moving it reports the distance travelled in THIS move (always positive).

const int STEP_PIN = 14;   // D5
const int DIR_PIN  = 12;   // D6

float stepsPerMM = 640.0;

void setup() {
  pinMode(DIR_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  Serial.begin(115200);
  Serial.println("Enter distance in mm:");
}

void moveMM(float mm) {
  if (mm < 0) {
    digitalWrite(DIR_PIN, LOW);
    mm = -mm;
  } else {
    digitalWrite(DIR_PIN, HIGH);
  }

  long steps = round(mm * stepsPerMM);
  for (long i = 0; i < steps; i++) {
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(200);
    digitalWrite(STEP_PIN, LOW);
    delayMicroseconds(200);

    if ((i + 1) % 10 == 0) {
      Serial.println((i + 1) / stepsPerMM, 4);
    }
  }
}

void loop() {
  if (Serial.available() > 0) {
    float mm = Serial.parseFloat();
    moveMM(mm);
  }
}

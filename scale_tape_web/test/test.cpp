// Runs the motor control on a PC:
//   g++ -o /tmp/webtest scale_tape_web/test/test.cpp && /tmp/webtest
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

enum { LOW, HIGH };
long motor = 0, railPlus = 1L << 30, railMinus = -(1L << 30);
int level[17], noisyReads = 0;
void digitalWrite(int pin, int value) {
  if (pin == 14 && value && !level[14]) motor += level[12] ? 1 : -1;
  level[pin] = value;
}
int digitalRead(int pin) {
  if (noisyReads > 0) { noisyReads--; return LOW; }
  return (pin == 5 ? motor >= railPlus : motor <= railMinus) ? LOW : HIGH;
}
#include "../motion.h"

Motion m;
void run(long ticks, bool watched = true) {
  while (ticks--) {
    if (watched) m.heard();
    m.tick();
    m.update();
  }
}
bool near(double a, double b) { return fabs(a - b) < 0.0001; }

int main() {
  // The same numbers as the examples in the Python app
  assert(near(compensatedCommand(100), 100.0340) && near(compensatedCommand(-920), -920.2063));
  assert(compensatedCommand(0) == 0 && near(actualPosition(compensatedCommand(-5)), -5));

  m.start(5); run(100000);
  assert(m.state == Motion::DONE && motor == 3209);      // 5.0141 mm
  m.start(-5); run(100000); assert(motor == 0);

  m.start(5); run(1000); m.stop(); long at = motor; run(1000);
  assert(m.state == Motion::STOPPED && motor == at && at > 0);
  m.resume(); run(100000); assert(m.state == Motion::DONE && motor == 3209);
  m.resume(); m.startAgain(); run(1000); assert(motor == 3209);    // only when stopped
  m.start(-5); run(100000);

  m.start(5); run(1000); m.stop(); m.startAgain(); run(300); m.stop();
  assert(m.state == Motion::STOPPED && m.returning);     // stopped on the way back
  m.resume(); run(100000); assert(m.state == Motion::DONE && motor == 3209);
  m.start(-5); run(100000); assert(motor == 0);

  m.start(5); run(1000); m.stop(); m.startAgain();       // STOP just as it is back at 0
  while (m.pos != 0 || m.running) { m.heard(); m.tick(); }
  m.stop(); run(1000); assert(m.state == Motion::STOPPED && motor == 0);
  m.resume(); run(100000); assert(m.state == Motion::DONE && motor == 3209);
  m.start(-5); run(100000);

  m.start(100); run(1000000, false);                     // the browser is gone
  assert(m.state == Motion::STOPPED && m.lostContact && motor > 7000 && motor < 8000);
  m.resume(); run(1000000); assert(m.state == Motion::DONE && !m.lostContact);
  m.start(-100); run(1000000); assert(motor == 0);

  railPlus = 1000;                                       // end switch
  m.start(5); run(100000); assert(m.state == Motion::END_OF_RAIL && motor == 1000);
  m.start(1); run(100000); assert(motor == 1000);
  m.start(-1); run(100000); assert(m.state == Motion::DONE && motor < 1000);
  railPlus = 1L << 30; motor = 0;
  m.start(1); noisyReads = 2; run(100000); assert(m.state == Motion::DONE);
  puts("all motor tests passed");
}

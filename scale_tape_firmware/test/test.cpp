// Runs the sketch on the PC with a fake board:
//   g++ -o /tmp/fwtest test.cpp && /tmp/fwtest
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
enum { LOW, HIGH, OUTPUT, INPUT_PULLUP };
long position = 0, pulses = 0;       // what the motor really did
int dirLevel = LOW, stepLevel = LOW;
long injectAt = -1; std::string inject;
struct {
  std::deque<char> in; std::string out;
  void begin(long) {}
  int available() { return in.size(); }
  int read() { char c = in.front(); in.pop_front(); return c; }
  void println(const char *s) { out += s; out += "\n"; }
  void println(double v, int d) { char b[40]; snprintf(b, 40, "%.*f\n", d, v); out += b; }
  void feed(const std::string &s) { in.insert(in.end(), s.begin(), s.end()); }
} Serial;
void pinMode(int, int) {}
long railPlus = 1L << 30, railMinus = -(1L << 30);   // where the end switches are
int noisyReads = 0;
int digitalRead(int pin) {
  if (noisyReads > 0) { noisyReads--; return LOW; }
  return (pin == 5 ? position >= railPlus : position <= railMinus) ? LOW : HIGH;
}
void delayMicroseconds(int) {}
void digitalWrite(int pin, int v) {
  if (pin == 12) dirLevel = v;
  if (pin == 14) {
    if (v == HIGH && stepLevel == LOW) {
      position += dirLevel == HIGH ? 1 : -1;
      if (++pulses == injectAt) Serial.feed(inject);
    }
    stepLevel = v;
  }
}
#include "../scale_tape_firmware.ino"

std::string run(const std::string &cmd, long at = -1, const std::string &mid = "") {
  Serial.out.clear(); pulses = 0; injectAt = at; inject = mid;
  Serial.feed(cmd);
  for (int i = 0; i < 100; i++) loop();
  return Serial.out;
}
bool has(const std::string &s, const char *t) { return s.find(t) != std::string::npos; }
bool ends(const std::string &s, const std::string &t) {
  return s.size() >= t.size() && s.compare(s.size() - t.size(), t.size(), t) == 0;
}
int main() {
  setup();
  std::string o = run("5.0141\n");
  assert(position == 3209 && o.rfind("0.0000\n0.0000\n0.0000\n", 0) == 0 && ends(o, "\n5.0141\n"));
  o = run("-5.0141\n");                              // back to the start, signed
  assert(position == 0 && ends(o, "\n-5.0141\n"));
  run("5\n"); run("5\n"); assert(position == 6400);  // relative
  run("-10\n"); assert(position == 0);
  run("920.2062\n"); assert(position == 588932); run("-920.2062\n"); assert(position == 0);

  o = run("100\n", 1000, "X\n");                     // stop mid-move
  assert(position == 1000 && ends(o, "STOPPED\n1.5625\n"));
  run("-1.5625\n"); assert(position == 0);
  o = run("X\n"); assert(position == 0 && o.empty());
  for (auto stop : {"\x01X\n", "7X\n", "7\nX\n", "x"}) {   // noise or a refused move before X
    run("5\n", 100, stop); assert(position <= 101 && position >= 100);
    run("\n"); run(position == 100 ? "-0.15625\n" : "-0.1578125\n"); assert(position == 0);
  }
  run("0x10\n"); assert(position == 0);              // rest of the line is dropped

  o = run("1\n", 100, "50.0000\n");                  // second move is refused, not queued
  assert(position == 640 && has(o, "ERR busy")); run("-1\n");
  o = run("1\n", 640, "25");                         // line split across the end of a move
  assert(position == 640); run(".5\n"); assert(position == 640 + 16320); run("-26.5\n");
  assert(position == 0);

  for (auto bad : {"abc\n", "5mm\n", "nan\n", "inf\n", "1001.1\n", "-9200\n",
                   "1111111111111111111111111\n"})
    assert(has(run(bad), "ERR") && position == 0);
  o = run("0.0000\n"); assert(position == 0 && !has(o, "-") && !has(o, "ERR"));
  run("1000.2231\n"); assert(position == 640143); run("-1000.2231\n");   // 1000 mm, compensated

  railPlus = 1000; railMinus = -500;                 // end switches
  o = run("50\n"); assert(position == 1000 && ends(o, "ERR end of rail\n1.5625\n"));
  run("1\n"); assert(position == 1000);              // no further that way
  run("-1.5625\n"); assert(position == 0);           // but back is fine
  run("-50\n"); assert(position == -500); run("0.78125\n"); assert(position == 0);
  railPlus = 1L << 30; railMinus = -(1L << 30);
  noisyReads = 2; run("1\n"); assert(position == 640); run("-1\n");
  run("\r\n1\r\n"); assert(position == 640);
  puts("all firmware tests passed");
}

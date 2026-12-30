// Scale tape calibrator with its own web page (ESP8266 + TB6600).
// The page is in page.h, its typeface in font.h, calibration and motor control in motion.h.
//
// Hotspot: ScaleCalibrate / Scale#9865, page at http://192.168.4.1
// It also joins the Wi-Fi set on the Network page; find_calibrator.py finds it there.
// Nothing works over USB except a message with the address (115200 baud).

#include <EEPROM.h>
#include <ESP8266WebServer.h>
#include <ESP8266WiFi.h>
#include <WiFiUdp.h>
#include <lwip/dns.h>

#include "font.h"
#include "motion.h"
#include "page.h"

const char HOTSPOT_NAME[]     = "ScaleCalibrate";
const char HOTSPOT_PASSWORD[] = "Scale#9865";
const IPAddress HOTSPOT_IP(192, 168, 4, 1);
const uint16_t FINDER_PORT = 4210;             // same in find_calibrator.py
const unsigned long JOIN_TIME  = 20000;        // ms to try the Wi-Fi
const unsigned long RETRY_TIME = 60000;        // ms between tries

struct Settings {
  char ssid[33];
  char password[64];
  bool dhcp;
  uint32_t ip, gateway, mask, dns;
  uint32_t saved;    // last, so a half-written save is not valid
};
const uint32_t SAVED = 0x5CA1E001;
// Placeholder Wi-Fi: change it on the Network page
const Settings DEFAULTS = {"Workshop-7Q2M", "tape-4821-relay", true, 0, 0, 0, 0, SAVED};

Settings settings;
Motion motion;
ESP8266WebServer server(80);
WiFiUDP finder;
bool joining = false, joined = false, joinSoon = false;
unsigned long joinStart = 0;

void IRAM_ATTR onTick() { motion.tick(); }

// ------------------------------------------------------------ Wi-Fi

void joinWifi() {
  WiFi.disconnect();
  if (settings.dhcp) WiFi.config(IPAddress(0, 0, 0, 0), IPAddress(0, 0, 0, 0), IPAddress(0, 0, 0, 0));
  else WiFi.config(settings.ip, settings.gateway, settings.mask, settings.dns);
  if (settings.password[0]) WiFi.begin(settings.ssid, settings.password);
  else WiFi.begin(settings.ssid);
  joining = true;
  joined = false;
  joinStart = millis();
}

void updateWifi() {
  bool now = WiFi.status() == WL_CONNECTED;
  if (now && !joined) {
    if (settings.dhcp && settings.dns) {    // instead of the one the router gave
      ip_addr_t dns;
      ip_addr_set_ip4_u32(&dns, settings.dns);
      dns_setserver(0, &dns);
    }
    Serial.printf("\nWi-Fi: http://%s\n", WiFi.localIP().toString().c_str());
    joining = false;
  }
  joined = now;

  unsigned long waited = millis() - joinStart;
  if (joinSoon && waited > 500) {           // the reply has been sent by now
    joinSoon = false;
    joinWifi();
  } else if (joining && waited > JOIN_TIME) {
    WiFi.disconnect();    // searching for ever would disturb the hotspot
    joining = false;
  } else if (!joined && !joining && waited > RETRY_TIME
             && motion.state != Motion::MOVING && WiFi.softAPgetStationNum() == 0) {
    joinWifi();
  }
}

void answerFinder() {
  char question[8] = "";
  if (!finder.parsePacket()) return;
  finder.read(question, sizeof(question) - 1);
  if (strcmp(question, "SCALE?")) return;
  finder.beginPacket(finder.remoteIP(), finder.remotePort());
  finder.write(HOTSPOT_NAME);
  finder.endPacket();
}

// ------------------------------------------------------------ Web

void sendJson(int code, const String &json) {
  server.sendHeader("Cache-Control", "no-store");
  server.send(code, "application/json", json);
}

void refuse(const char *why, const char *field = "") {
  sendJson(400, String("{\"error\":\"") + why + "\",\"field\":\"" + field + "\"}");
}

String quoted(const char *text) {
  String out = "\"";
  for (; *text; text++) {
    if (*text == '"' || *text == '\\') out += '\\';
    out += *text;
  }
  return out + "\"";
}

void sendStatus() {
  static const char *const NAMES[] = {"idle", "moving", "stopped", "done", "end"};
  motion.heard();
  motion.update();
  double position = motion.pos / STEPS_PER_MM;
  double progress = motion.state == Motion::DONE ? 1
                    : motion.total ? (double)motion.pos / motion.total : 0;
  char json[256];
  snprintf(json, sizeof(json),
           "{\"state\":\"%s\",\"move\":%u,\"returning\":%s,\"lostContact\":%s,"
           "\"desired\":%.4f,\"commanded\":%.4f,\"position\":%.4f,\"progress\":%.4f}",
           NAMES[motion.state], motion.moves, motion.returning ? "true" : "false",
           motion.lostContact ? "true" : "false", motion.desired,
           compensatedCommand(motion.desired), actualPosition(position), progress);
  sendJson(200, json);
}

void move() {
  const String text = server.arg("mm");
  char *end;
  double mm = strtod(text.c_str(), &end);
  if (motion.state == Motion::MOVING) return refuse("The scale is already moving.");
  if (end == text.c_str() || *end || !isfinite(mm)) return refuse("Enter a number.");
  if (fabs(mm) < 0.001) return refuse("Enter a distance other than 0.");
  if (fabs(mm) > MAX_MOVE_MM) return refuse("One move can be 1000 mm at most.");
  motion.start(mm);
  sendStatus();
}

void sendNetwork() {
  char json[512];
  String ssid = quoted(settings.ssid);
  // With DHCP: what the router gave. Static: what was saved.
  bool live = settings.dhcp && joined;
  snprintf(json, sizeof(json),
           "{\"ssid\":%s,\"dhcp\":%s,\"wifi\":\"%s\",\"address\":\"%s\",\"signal\":%d,"
           "\"ip\":\"%s\",\"gateway\":\"%s\",\"mask\":\"%s\",\"dns\":\"%s\"}",
           ssid.c_str(), settings.dhcp ? "true" : "false",
           joined ? "connected" : joining || joinSoon ? "connecting" : "off",
           joined ? WiFi.localIP().toString().c_str() : "", joined ? (int)WiFi.RSSI() : 0,
           (live ? WiFi.localIP() : IPAddress(settings.ip)).toString().c_str(),
           (live ? WiFi.gatewayIP() : IPAddress(settings.gateway)).toString().c_str(),
           (live ? WiFi.subnetMask() : IPAddress(settings.mask)).toString().c_str(),
           settings.dns ? IPAddress(settings.dns).toString().c_str() : "");
  sendJson(200, json);
}

void saveNetwork() {
  if (motion.state == Motion::MOVING) return refuse("Stop the scale first.");
  Settings s = settings;
  const String ssid = server.arg("ssid"), password = server.arg("password");
  if (ssid.length() < 1 || ssid.length() > 32) return refuse("Enter the Wi-Fi name.", "ssid");
  for (char c : ssid + password)
    if ((unsigned char)c < 32) return refuse("This contains a character Wi-Fi does not allow.", "ssid");
  if (password.length() ? password.length() < 8 || password.length() > 63 : false)
    return refuse("A Wi-Fi password has 8 to 63 characters.", "password");
  // Left empty: keep the password, or an open network if the name is new
  if (password.length() || ssid != settings.ssid) strcpy(s.password, password.c_str());
  strcpy(s.ssid, ssid.c_str());

  IPAddress ip, gateway, mask, dns;
  if (server.arg("dns").length() && !dns.fromString(server.arg("dns")))
    return refuse("Enter it like 8.8.8.8, or leave it empty.", "dns");
  s.dns = dns.v4();
  s.dhcp = server.arg("dhcp") != "0";
  if (!s.dhcp) {
    if (!ip.fromString(server.arg("ip"))) return refuse("Enter it like 192.168.1.50.", "ip");
    if (!mask.fromString(server.arg("mask"))) return refuse("Usually 255.255.255.0.", "mask");
    if (!gateway.fromString(server.arg("gateway")))
      return refuse("Enter the address of your router.", "gateway");
    uint32_t m = ntohl(mask.v4()), a = ntohl(ip.v4()), g = ntohl(gateway.v4());
    uint32_t host = a & ~m;
    if (m < 0xFF000000 || (~m & (~m + 1)) || ~m < 3) return refuse("Usually 255.255.255.0.", "mask");
    if ((a ^ g) & m || a == g) return refuse("It must be in the same network as the IP address.", "gateway");
    if (host == 0 || host == ~m || a >> 24 == 0 || a >> 24 == 127 || a >> 28 >= 14)
      return refuse("This address cannot be used for a device.", "ip");
    if (((a ^ ntohl(HOTSPOT_IP.v4())) & (m & 0xFFFFFF00)) == 0)
      return refuse("192.168.4.x is taken by the hotspot.", "ip");
    s.ip = ip.v4();
    s.gateway = gateway.v4();
    s.mask = mask.v4();
  }

  settings = s;
  EEPROM.put(0, settings);
  if (!EEPROM.commit()) return refuse("The settings could not be saved.");
  joinSoon = true;
  joinStart = millis();
  sendNetwork();
}

// Other web sites cannot set this header, so they cannot move the scale.
void onPost(const char *path, void (*action)()) {
  server.on(path, HTTP_POST, [action]() {
    if (server.header("X-Scale") != "1") return refuse("Use the calibrator's own page.");
    action();
  });
}

// ------------------------------------------------------------

void setup() {
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  pinMode(END_PLUS_PIN, INPUT_PULLUP);
  pinMode(END_MINUS_PIN, INPUT_PULLUP);
  Serial.begin(115200);

  EEPROM.begin(sizeof(Settings));
  EEPROM.get(0, settings);
  if (settings.saved != SAVED) settings = DEFAULTS;

  WiFi.persistent(false);
  WiFi.setAutoReconnect(false);    // updateWifi() does it
  WiFi.mode(WIFI_AP_STA);
  WiFi.setSleepMode(WIFI_NONE_SLEEP);
  WiFi.hostname(HOTSPOT_NAME);
  WiFi.softAPConfig(HOTSPOT_IP, HOTSPOT_IP, IPAddress(255, 255, 255, 0));
  WiFi.softAP(HOTSPOT_NAME, HOTSPOT_PASSWORD);
  Serial.printf("\nHotspot %s: http://192.168.4.1\n", HOTSPOT_NAME);
  joinWifi();

  server.on("/", HTTP_GET, []() {
    server.sendHeader("Cache-Control", "no-cache");
    server.send_P(200, "text/html; charset=utf-8", PAGE);
  });
  server.on("/font.woff2", HTTP_GET, []() {
    server.sendHeader("Cache-Control", "max-age=31536000, immutable");
    server.send_P(200, "font/woff2", (const char *)FONT, sizeof(FONT));
  });
  server.on("/api/status", HTTP_GET, sendStatus);
  server.on("/api/network", HTTP_GET, sendNetwork);
  onPost("/api/move", move);
  onPost("/api/stop", []() { motion.stop(); sendStatus(); });
  onPost("/api/resume", []() { motion.resume(); sendStatus(); });
  onPost("/api/again", []() { motion.startAgain(); sendStatus(); });
  onPost("/api/network", saveNetwork);
  server.onNotFound([]() { server.send(404, "text/plain", "Not found"); });
  server.collectHeaders("X-Scale");
  server.begin();
  finder.begin(FINDER_PORT);

  timer1_isr_init();
  timer1_attachInterrupt(onTick);
  timer1_enable(TIM_DIV16, TIM_EDGE, TIM_LOOP);
  timer1_write(5 * TICK_US);    // 5 timer counts per microsecond
}

void loop() {
  server.handleClient();
  motion.update();
  updateWifi();
  answerFinder();
}

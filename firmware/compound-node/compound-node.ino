// compound-node - one ESP32 that runs several compound modules.
//
// Today: three servo barriers (main gate, lot P1, lot P2). The node asks the server for work
// (GET /api/device/<id>/poll), runs each command on the module named in its "target", and
// reports back (POST .../ack). It only ever makes outbound calls, so it works from any WiFi,
// against the laptop demo server or the hosted app.
//
// Adding a module later (lights, sensors): give it a header like barrier.h with handles(),
// update() and a command method, then add it to runCommand() and loop().

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include "barrier.h"
#include "config.h"

Barrier gateBarrier, lotP1, lotP2;
Barrier* const barriers[] = {&gateBarrier, &lotP1, &lotP2};

WiFiClient plainClient;
WiFiClientSecure secureClient;
HTTPClient http;

unsigned long lastPollAt = 0;
unsigned long lastWifiTry = 0;

// One request to the server. Returns the HTTP status, or a negative value on a network error.
int request(const char* method, const String& path, const String& body, String& response) {
  String url = String(SERVER_URL) + path;
  if (url.startsWith("https://")) {
    if (strlen(ROOT_CA) > 0) {
      secureClient.setCACert(ROOT_CA);
    } else if (ALLOW_INSECURE_TLS) {
      secureClient.setInsecure();
    }
    http.begin(secureClient, url);
  } else {
    http.begin(plainClient, url);
  }
  http.setReuse(true);   // keep the connection open between polls: avoids a TLS handshake every second
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int status;
  if (strcmp(method, "POST") == 0) {
    http.addHeader("Content-Type", "application/json");
    status = http.POST(body);
  } else {
    status = http.GET();
  }
  response = status > 0 ? http.getString() : "";
  http.end();
  return status;
}

// Run one command. Returns false for anything this node does not understand.
bool runCommand(const char* target, const char* action, uint32_t holdMs) {
  if (strcmp(action, "open") != 0) return false;
  for (Barrier* b : barriers) {
    if (b->handles(target)) {
      b->open(holdMs);
      return true;
    }
  }
  return false;
}

void ack(const char* id, bool ok) {
  JsonDocument doc;
  doc["command_id"] = id;
  doc["ok"] = ok;
  String body, response;
  serializeJson(doc, body);
  int status = request("POST", String("/api/device/") + DEVICE_ID + "/ack", body, response);
  Serial.printf("[ack] %s ok=%d -> http %d\n", id, ok, status);
}

void pollOnce() {
  String response;
  int status = request("GET", String("/api/device/") + DEVICE_ID + "/poll", "", response);
  if (status != 200) {
    Serial.printf("[poll] failed, http %d\n", status);
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, response)) {
    Serial.println("[poll] bad JSON");
    return;
  }
  for (JsonObject cmd : doc["commands"].as<JsonArray>()) {
    const char* id = cmd["id"] | "";
    const char* target = cmd["target"] | "";
    const char* action = cmd["action"] | "";
    uint32_t holdMs = (uint32_t)(cmd["hold_s"] | 5) * 1000UL;
    bool ok = runCommand(target, action, holdMs);   // act first, report after
    Serial.printf("[cmd] %s %s %lu ms -> %s\n", target, action, (unsigned long)holdMs, ok ? "done" : "ignored");
    ack(id, ok);
  }
}

void setup() {
  Serial.begin(115200);
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  gateBarrier.begin(PIN_BARRIER_GATE, "barrier-gate");
  lotP1.begin(PIN_BARRIER_P1, "barrier-P1");
  lotP2.begin(PIN_BARRIER_P2, "barrier-P2");
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);
}

void loop() {
  for (Barrier* b : barriers) b->update();   // closes barriers on time, whatever the network is doing

  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastWifiTry > 5000) {
      lastWifiTry = millis();
      Serial.println("[wifi] not connected, retrying");
      WiFi.reconnect();
    }
    return;   // barriers stay closed and nothing is polled until WiFi is back
  }

  if (millis() - lastPollAt >= POLL_INTERVAL_MS) {
    lastPollAt = millis();
    pollOnce();
  }
}

// compound-node - one ESP32 that runs several compound modules.
//
// Today: the access node - the main gate and lot P1 barriers (each with an optional car interlock
// and exit sensor) and P1's four spot sensors with red/green LEDs. The node asks the server for work
// (GET /api/device/<id>/poll), runs each command on the module named in its "target", and
// reports back (POST .../ack). It only ever makes outbound calls, so it works from any WiFi,
// against the laptop demo server or the hosted app.
//
// Networking runs in its own task on core 0 and hands commands to loop() through a queue, so a
// slow or dead server can never stop loop() from lowering a barrier on time.
//
// With USE_IOT_HUB 1 in config.h the node talks to Azure IoT Hub over MQTT instead (iothub.h):
// commands arrive as "barrier" direct methods and are answered once they have run, and reports go
// out on change plus a 60 s heartbeat. HTTP polling stays the default and the fallback.
//
// Adding a module later (lights, sensors): give it a header like barrier.h with handles(),
// update() and a command method, then add it to runCommand() and loop().

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>

#include "barrier.h"
#include "config.h"
#include "spots.h"

#ifndef LED_COMMON_ANODE   // older config.h files predate this setting: they mean common cathode
#define LED_COMMON_ANODE 0
#endif
#ifndef LED_SELF_TEST      // red-then-green on every spot LED at boot, to check the wiring
#define LED_SELF_TEST 1
#endif
#ifndef USE_IOT_HUB        // older config.h files predate IoT Hub: they mean HTTP polling
#define USE_IOT_HUB 0
#endif

Barrier gateBarrier, lotP1;
Barrier* const barriers[] = {&gateBarrier, &lotP1};

const SpotConfig SPOT_CONFIG[] = SPOT_TABLE;
Spots spots;

// What the next poll reports: written by loop(), copied by the network task under a spinlock.
char spotReport[96] = "";
char faultReport[48] = "";
portMUX_TYPE reportMux = portMUX_INITIALIZER_UNLOCKED;
unsigned long lastReportAt = 0;

WiFiClient plainClient;
WiFiClientSecure secureClient;
HTTPClient http;

// Hand-offs between the network task and loop(). Fixed-size, so they can go through a FreeRTOS queue.
struct Command {
  char id[16];
  char target[24];
  char action[8];
  uint32_t holdMs;
};
struct AckItem {
  char id[16];
  bool ok;
};
QueueHandle_t commandQueue;
QueueHandle_t ackQueue;

#if USE_IOT_HUB
#include "iothub.h"
IotHubLink iotHub;

// A direct method from the API (network task): queue it for loop(), which answers through ackQueue
// once the barrier has moved. The request id doubles as the command id.
void onDirectMethod(const char* rid, const char* method, const uint8_t* payload, size_t len) {
  if (strcmp(method, "barrier") != 0) {
    iotHub.sendMethodResult(rid, false, 404);
    return;
  }
  JsonDocument doc;
  if (deserializeJson(doc, payload, len)) {
    iotHub.sendMethodResult(rid, false, 400);
    return;
  }
  Command c = {};
  strlcpy(c.id, rid, sizeof(c.id));
  strlcpy(c.target, doc["target"] | "", sizeof(c.target));
  strlcpy(c.action, doc["action"] | "", sizeof(c.action));
  c.holdMs = (uint32_t)(doc["hold_s"] | 5) * 1000UL;
  if (xQueueSend(commandQueue, &c, 0) != pdTRUE) iotHub.sendMethodResult(rid, false, 503);
}
#endif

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
  http.setConnectTimeout(HTTP_TIMEOUT_MS);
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

void sendAck(const AckItem& item) {
  JsonDocument doc;
  doc["command_id"] = item.id;
  doc["ok"] = item.ok;
  String body, response;
  serializeJson(doc, body);
  int status = request("POST", String("/api/device/") + DEVICE_ID + "/ack", body, response);
  Serial.printf("[ack] %s ok=%d -> http %d\n", item.id, item.ok, status);
}

// Runs in the network task. Only queues commands: it never touches a barrier.
void pollOnce() {
  String response;
  char spotsNow[sizeof(spotReport)], faultsNow[sizeof(faultReport)];
  portENTER_CRITICAL(&reportMux);
  memcpy(spotsNow, spotReport, sizeof(spotsNow));
  memcpy(faultsNow, faultReport, sizeof(faultsNow));
  portEXIT_CRITICAL(&reportMux);
  String path = String("/api/device/") + DEVICE_ID + "/poll?spots=" + spotsNow;
  if (faultsNow[0]) path += String("&faults=") + faultsNow;
  int status = request("GET", path, "", response);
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
    Command c = {};
    strlcpy(c.id, cmd["id"] | "", sizeof(c.id));
    strlcpy(c.target, cmd["target"] | "", sizeof(c.target));
    strlcpy(c.action, cmd["action"] | "", sizeof(c.action));
    c.holdMs = (uint32_t)(cmd["hold_s"] | 5) * 1000UL;
    if (xQueueSend(commandQueue, &c, 0) != pdTRUE) Serial.println("[poll] command queue full, dropped");
  }
}

void networkTask(void*) {
  for (;;) {
    if (WiFi.status() == WL_CONNECTED) {
      AckItem item;
#if USE_IOT_HUB
      while (xQueueReceive(ackQueue, &item, 0) == pdTRUE) iotHub.sendMethodResult(item.id, item.ok);
      char spotsNow[sizeof(spotReport)], faultsNow[sizeof(faultReport)];
      portENTER_CRITICAL(&reportMux);
      memcpy(spotsNow, spotReport, sizeof(spotsNow));
      memcpy(faultsNow, faultReport, sizeof(faultsNow));
      portEXIT_CRITICAL(&reportMux);
      iotHub.loop(spotsNow, faultsNow);
#else
      while (xQueueReceive(ackQueue, &item, 0) == pdTRUE) sendAck(item);   // acks first
      if (millis() - lastPollAt >= POLL_INTERVAL_MS) {
        lastPollAt = millis();
        pollOnce();
      }
#endif
    }
    vTaskDelay(pdMS_TO_TICKS(20));
  }
}

// Log why WiFi drops: reason 201 = network not found (wrong name, or 5 GHz only), 202/15/2 = wrong
// password or handshake failed, 205 = connection failed.
void onWifiEvent(WiFiEvent_t event, WiFiEventInfo_t info) {
  if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    Serial.printf("[wifi] disconnected, reason %d\n", info.wifi_sta_disconnected.reason);
  } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
    Serial.printf("[wifi] connected, IP %s\n", WiFi.localIP().toString().c_str());
  }
}

constexpr unsigned long WIFI_RETRY_MS = 20000;   // give a connection attempt this long before starting over

void setup() {
  Serial.begin(115200);
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  gateBarrier.begin(PIN_BARRIER_GATE, "barrier-gate", INTERLOCK_GATE_FITTED ? PIN_INTERLOCK_GATE : -1,
                    EXIT_GATE_FITTED ? PIN_EXIT_GATE : -1);
  lotP1.begin(PIN_BARRIER_P1, "barrier-P1", INTERLOCK_P1_FITTED ? PIN_INTERLOCK_P1 : -1,
              EXIT_P1_FITTED ? PIN_EXIT_P1 : -1);
  spots.begin(SPOT_CONFIG, sizeof(SPOT_CONFIG) / sizeof(SPOT_CONFIG[0]), SPOTS_FITTED, LED_COMMON_ANODE);
#if LED_SELF_TEST >= 2
  for (;;) spots.selfTest(2000);   // wiring bench mode: 2 s per colour, forever (barriers and WiFi stay off)
#elif LED_SELF_TEST
  spots.selfTest();   // about 1.2 s per spot; set LED_SELF_TEST 0 in config.h to skip it
#endif
  WiFi.mode(WIFI_STA);
  // List the networks this board can see. If yours is missing, the name is wrong or the network is
  // 5 GHz only (the ESP32 only does 2.4 GHz).
  int found = WiFi.scanNetworks();
  Serial.printf("[wifi] %d networks visible:\n", found);
  for (int i = 0; i < found; i++) {
    Serial.printf("  \"%s\"  ch %d  %d dBm\n", WiFi.SSID(i).c_str(), WiFi.channel(i), WiFi.RSSI(i));
  }
  WiFi.scanDelete();
  WiFi.onEvent(onWifiEvent);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiTry = millis();
  Serial.printf("[wifi] connecting to %s\n", WIFI_SSID);

  commandQueue = xQueueCreate(8, sizeof(Command));
  ackQueue = xQueueCreate(8, sizeof(AckItem));
#if USE_IOT_HUB
  iotHub.begin(IOT_HUB_HOST, IOT_DEVICE_ID, IOT_DEVICE_KEY, onDirectMethod);
#endif
  xTaskCreatePinnedToCore(networkTask, "network", 8192, nullptr, 1, nullptr, 0);
}

// Refresh what the next poll reports (spot states, barriers whose sensor is stuck).
void updateReport() {
  char s[sizeof(spotReport)], f[sizeof(faultReport)] = "";
  spots.report(s, sizeof(s));
  size_t used = 0;
  for (Barrier* b : barriers) {
    if (!b->faulted()) continue;
    int w = snprintf(f + used, sizeof(f) - used, "%s%s", used ? "," : "", b->target());
    if (w < 0 || used + (size_t)w >= sizeof(f)) break;
    used += w;
  }
  portENTER_CRITICAL(&reportMux);
  memcpy(spotReport, s, sizeof(s));
  memcpy(faultReport, f, sizeof(f));
  portEXIT_CRITICAL(&reportMux);
}

void loop() {
  spots.update();                            // LEDs follow their own sensors, WiFi or not
  for (Barrier* b : barriers) b->update();   // never blocks: arms lower on time whatever the network does
  if (millis() - lastReportAt >= 100) {
    lastReportAt = millis();
    updateReport();
  }

  Command c;
  while (xQueueReceive(commandQueue, &c, 0) == pdTRUE) {
    bool ok = runCommand(c.target, c.action, c.holdMs);   // act first, report after
    Serial.printf("[cmd] %s %s %lu ms -> %s\n", c.target, c.action, (unsigned long)c.holdMs, ok ? "done" : "ignored");
    AckItem item = {};
    strlcpy(item.id, c.id, sizeof(item.id));
    item.ok = ok;
    xQueueSend(ackQueue, &item, 0);
  }

  if (WiFi.status() != WL_CONNECTED && millis() - lastWifiTry > WIFI_RETRY_MS) {
    lastWifiTry = millis();
    Serial.printf("[wifi] still not connected (status %d), starting over\n", WiFi.status());
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);   // arms stay closed and nothing is polled until WiFi is back
  }
}

// iothub.h - the node's link to Azure IoT Hub over MQTT with TLS (USE_IOT_HUB 1 in config.h).
//
// Same protocol as backend/tools/device_simulator.py, which stands in for the board in tests:
// - signs in with a SAS token made from the device key (needs the time, so NTP first);
// - receives "barrier" direct methods on $iothub/methods/POST/<method>/?$rid=<rid> and answers on
//   $iothub/methods/res/<status>/?$rid=<rid> once the command has run;
// - sends {"spots":"P1-01:1,...","faults":"barrier-P1"} when something changes and every 60 s
//   otherwise, to stay well under the Free tier's 8,000 messages a day.
//
// Only the network task calls into this class.

#pragma once

#include <PubSubClient.h>
#include <WiFiClientSecure.h>
#include <time.h>

#include "mbedtls/base64.h"
#include "mbedtls/md.h"

// DigiCert Global Root G2: the root of IoT Hub's server certificates (valid until 2038).
static const char IOT_HUB_ROOT_CA[] = R"PEM(
-----BEGIN CERTIFICATE-----
MIIDjjCCAnagAwIBAgIQAzrx5qcRqaC7KGSxHQn65TANBgkqhkiG9w0BAQsFADBh
MQswCQYDVQQGEwJVUzEVMBMGA1UEChMMRGlnaUNlcnQgSW5jMRkwFwYDVQQLExB3
d3cuZGlnaWNlcnQuY29tMSAwHgYDVQQDExdEaWdpQ2VydCBHbG9iYWwgUm9vdCBH
MjAeFw0xMzA4MDExMjAwMDBaFw0zODAxMTUxMjAwMDBaMGExCzAJBgNVBAYTAlVT
MRUwEwYDVQQKEwxEaWdpQ2VydCBJbmMxGTAXBgNVBAsTEHd3dy5kaWdpY2VydC5j
b20xIDAeBgNVBAMTF0RpZ2lDZXJ0IEdsb2JhbCBSb290IEcyMIIBIjANBgkqhkiG
9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuzfNNNx7a8myaJCtSnX/RrohCgiN9RlUyfuI
2/Ou8jqJkTx65qsGGmvPrC3oXgkkRLpimn7Wo6h+4FR1IAWsULecYxpsMNzaHxmx
1x7e/dfgy5SDN67sH0NO3Xss0r0upS/kqbitOtSZpLYl6ZtrAGCSYP9PIUkY92eQ
q2EGnI/yuum06ZIya7XzV+hdG82MHauVBJVJ8zUtluNJbd134/tJS7SsVQepj5Wz
tCO7TG1F8PapspUwtP1MVYwnSlcUfIKdzXOS0xZKBgyMUNGPHgm+F6HmIcr9g+UQ
vIOlCsRnKPZzFBQ9RnbDhxSJITRNrw9FDKZJobq7nMWxM4MphQIDAQABo0IwQDAP
BgNVHRMBAf8EBTADAQH/MA4GA1UdDwEB/wQEAwIBhjAdBgNVHQ4EFgQUTiJUIBiV
5uNu5g/6+rkS7QYXjzkwDQYJKoZIhvcNAQELBQADggEBAGBnKJRvDkhj6zHd6mcY
1Yl9PMWLSn/pvtsrF9+wX3N3KjITOYFnQoQj8kVnNeyIv/iPsGEMNKSuIEyExtv4
NeF22d+mQrvHRAiGfzZ0JFrabA0UWTW98kndth/Jsw1HKj2ZL7tcu7XUIOGZX1NG
Fdtom/DzMNU+MeKNhJ7jitralj41E6Vf8PlwUHBHQRFXGU7Aj64GxJUTFy8bJZ91
8rGOmaFvE7FBcf6IKshPECBV1/MUReXgRPTqh5Uykw7+U0b6LJ3/iyK5S9kJRaTe
pLiaWN0bfVKfjllDiIGknibVb63dDcY3fe0Dkhvld1927jyNxF1WW6LZZm6zNTfl
MrY=
-----END CERTIFICATE-----
)PEM";

// rid = request id of the direct method, method name, JSON payload.
typedef void (*DirectMethodHandler)(const char* rid, const char* method, const uint8_t* payload, size_t len);

class IotHubLink {
 public:
  static constexpr unsigned long HEARTBEAT_MS = 60000;
  static constexpr unsigned long RETRY_MS = 5000;
  static constexpr time_t TOKEN_TTL_S = 3600;

  void begin(const char* host, const char* deviceId, const char* keyBase64, DirectMethodHandler handler) {
    host_ = host;
    deviceId_ = deviceId;
    key_ = keyBase64;
    handler_ = handler;
    instance_ = this;
    tls_.setCACert(IOT_HUB_ROOT_CA);
    mqtt_.setClient(tls_);
    mqtt_.setServer(host_, 8883);
    mqtt_.setBufferSize(1024);
    mqtt_.setKeepAlive(60);
    mqtt_.setSocketTimeout(10);
    mqtt_.setCallback(onMessage);
    snprintf(username_, sizeof(username_), "%s/%s/?api-version=2021-04-12", host_, deviceId_);
    snprintf(telemetryTopic_, sizeof(telemetryTopic_), "devices/%s/messages/events/$.ct=application%%2Fjson&$.ce=utf-8",
             deviceId_);
    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
  }

  // Keeps the connection up and sends the report when it changed or the heartbeat is due.
  void loop(const char* spots, const char* faults) {
    if (!mqtt_.connected() || time(nullptr) > tokenExpiry_ - 300) {
      if (millis() - lastAttempt_ < RETRY_MS && lastAttempt_ != 0) return;
      lastAttempt_ = millis();
      if (!connect()) return;
    }
    mqtt_.loop();
    bool changed = strcmp(spots, lastSpots_) != 0 || strcmp(faults, lastFaults_) != 0;
    if (changed || millis() - lastReportAt_ >= HEARTBEAT_MS) {
      char body[200];
      snprintf(body, sizeof(body), "{\"spots\":\"%s\",\"faults\":\"%s\"}", spots, faults);
      if (mqtt_.publish(telemetryTopic_, body)) {
        strlcpy(lastSpots_, spots, sizeof(lastSpots_));
        strlcpy(lastFaults_, faults, sizeof(lastFaults_));
        lastReportAt_ = millis();
        Serial.printf("[iot] report %s\n", body);
      }
    }
  }

  // Answer a direct method once its command has run. status: 200 done, 4xx refused.
  void sendMethodResult(const char* rid, bool ok, int status = 0) {
    if (!mqtt_.connected()) return;
    char topic[64];
    snprintf(topic, sizeof(topic), "$iothub/methods/res/%d/?$rid=%s", status ? status : (ok ? 200 : 400), rid);
    mqtt_.publish(topic, ok ? "{\"ok\":true}" : "{\"ok\":false}");
    Serial.printf("[iot] method %s -> %s\n", rid, ok ? "ok" : "failed");
  }

  bool connected() { return mqtt_.connected(); }

 private:
  bool connect() {
    time_t now = time(nullptr);
    if (now < 1700000000) {  // no NTP time yet: a token would be rejected
      Serial.println("[iot] waiting for the time from NTP");
      return false;
    }
    tokenExpiry_ = now + TOKEN_TTL_S;
    if (!makeToken(tokenExpiry_)) return false;
    if (mqtt_.connected()) mqtt_.disconnect();  // renewing the token means reconnecting
    if (!mqtt_.connect(deviceId_, username_, password_)) {
      Serial.printf("[iot] connect failed, state %d\n", mqtt_.state());
      return false;
    }
    mqtt_.subscribe("$iothub/methods/POST/#");
    lastSpots_[0] = '\x01';  // force a report right after connecting
    Serial.printf("[iot] connected to %s as %s\n", host_, deviceId_);
    return true;
  }

  // SharedAccessSignature sr=<url-encoded host/devices/id>&sig=<url-encoded base64 HMAC>&se=<expiry>
  bool makeToken(time_t expiry) {
    char resource[160], encodedResource[240], toSign[300];
    snprintf(resource, sizeof(resource), "%s/devices/%s", host_, deviceId_);
    urlEncode(resource, encodedResource, sizeof(encodedResource));
    snprintf(toSign, sizeof(toSign), "%s\n%ld", encodedResource, (long)expiry);

    unsigned char key[64];
    size_t keyLen = 0;
    if (mbedtls_base64_decode(key, sizeof(key), &keyLen, (const unsigned char*)key_, strlen(key_)) != 0) {
      Serial.println("[iot] IOT_DEVICE_KEY is not valid base64");
      return false;
    }
    unsigned char mac[32];
    const mbedtls_md_info_t* sha256 = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    if (mbedtls_md_hmac(sha256, key, keyLen, (const unsigned char*)toSign, strlen(toSign), mac) != 0) return false;

    unsigned char sig[64];
    size_t sigLen = 0;
    mbedtls_base64_encode(sig, sizeof(sig), &sigLen, mac, sizeof(mac));
    sig[sigLen] = 0;
    char encodedSig[128];
    urlEncode((const char*)sig, encodedSig, sizeof(encodedSig));
    snprintf(password_, sizeof(password_), "SharedAccessSignature sr=%s&sig=%s&se=%ld", encodedResource, encodedSig,
             (long)expiry);
    return true;
  }

  static void urlEncode(const char* in, char* out, size_t size) {
    static const char hex[] = "0123456789ABCDEF";
    size_t o = 0;
    for (; *in && o + 4 < size; in++) {
      unsigned char c = (unsigned char)*in;
      if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
        out[o++] = (char)c;
      } else {
        out[o++] = '%';
        out[o++] = hex[c >> 4];
        out[o++] = hex[c & 15];
      }
    }
    out[o] = 0;
  }

  // $iothub/methods/POST/<method>/?$rid=<rid>
  static void onMessage(char* topic, uint8_t* payload, unsigned int length) {
    static const char prefix[] = "$iothub/methods/POST/";
    if (!instance_ || strncmp(topic, prefix, sizeof(prefix) - 1) != 0) return;
    const char* method = topic + sizeof(prefix) - 1;
    const char* slash = strchr(method, '/');
    const char* rid = strstr(topic, "$rid=");
    if (!slash || !rid) return;
    char name[32], requestId[16];
    size_t nameLen = (size_t)(slash - method) < sizeof(name) - 1 ? (size_t)(slash - method) : sizeof(name) - 1;
    memcpy(name, method, nameLen);
    name[nameLen] = 0;
    strlcpy(requestId, rid + 5, sizeof(requestId));
    instance_->handler_(requestId, name, payload, length);
  }

  WiFiClientSecure tls_;
  PubSubClient mqtt_;
  const char* host_ = "";
  const char* deviceId_ = "";
  const char* key_ = "";
  DirectMethodHandler handler_ = nullptr;
  char username_[160] = "";
  char password_[400] = "";
  char telemetryTopic_[160] = "";
  char lastSpots_[96] = "";
  char lastFaults_[48] = "";
  time_t tokenExpiry_ = 0;
  unsigned long lastAttempt_ = 0;
  unsigned long lastReportAt_ = 0;
  static IotHubLink* instance_;
};

IotHubLink* IotHubLink::instance_ = nullptr;

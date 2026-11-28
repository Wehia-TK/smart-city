// spots.h - parking spot sensors (TCRT5000, LOW = car) and their red/green LEDs.
//
// Each fitted spot is debounced: a reading only counts once it has been stable for 300 ms. The
// LEDs follow the spot's own sensor right here on the node (red = car, green = free), so they keep
// working with no WiFi. report() gives the states for the server's poll: "P1-01:1,P1-02:0".
#pragma once

#include <Arduino.h>

struct SpotConfig {
  const char* id;
  uint8_t sensorPin, greenPin, redPin;
};

constexpr uint32_t SPOT_DEBOUNCE_MS = 300;

class Spots {
 public:
  static constexpr size_t MAX = 8;

  // fittedCsv: the spots that have a sensor, e.g. "P1-01,P1-03". Others are not read, not reported,
  // and their LEDs stay off (an unconnected input would otherwise flicker between taken and free).
  // commonAnode: true for RGB LEDs whose common (long) leg goes to 3V3; a colour then lights when its
  // pin is LOW. false for common-cathode LEDs (long leg to GND, colour lights when its pin is HIGH).
  void begin(const SpotConfig* cfg, size_t n, const char* fittedCsv, bool commonAnode = false) {
    n_ = n < MAX ? n : MAX;
    on_ = commonAnode ? LOW : HIGH;
    off_ = commonAnode ? HIGH : LOW;
    for (size_t i = 0; i < n_; i++) {
      cfg_[i] = cfg[i];
      fitted_[i] = listed(fittedCsv, cfg[i].id);
      digitalWrite(cfg_[i].greenPin, off_);   // set the level first so the LED never flashes on
      digitalWrite(cfg_[i].redPin, off_);
      pinMode(cfg_[i].greenPin, OUTPUT);
      pinMode(cfg_[i].redPin, OUTPUT);
      if (fitted_[i]) {
        // GPIO 34-39 are input-only with no pull-up; the TCRT5000 module has its own on its output.
        pinMode(cfg_[i].sensorPin, cfg_[i].sensorPin >= 34 ? INPUT : INPUT_PULLUP);
        raw_[i] = car_[i] = readCar(i);
        changedAt_[i] = millis();
        showLeds(i);
        Serial.printf("[spot] %s %s at boot (sensor GPIO %u, green GPIO %u, red GPIO %u)\n", cfg_[i].id,
                      car_[i] ? "taken" : "free", cfg_[i].sensorPin, cfg_[i].greenPin, cfg_[i].redPin);
      }
    }
  }

  void update() {
    uint32_t now = millis();
    for (size_t i = 0; i < n_; i++) {
      if (!fitted_[i]) continue;
      bool raw = readCar(i);
      if (raw != raw_[i]) {
        raw_[i] = raw;
        changedAt_[i] = now;
      } else if (raw != car_[i] && now - changedAt_[i] >= SPOT_DEBOUNCE_MS) {
        car_[i] = raw;
        showLeds(i);
        Serial.printf("[spot] %s %s\n", cfg_[i].id, raw ? "taken" : "free");
      }
    }
  }

  // Wiring check at boot: each fitted spot shows red, then green, one spot at a time, then the LEDs go
  // back to their real state. A wrong colour or a dark step points at that spot's wires.
  void selfTest(uint32_t stepMs = 600) {
    for (size_t i = 0; i < n_; i++) {
      if (!fitted_[i]) continue;
      Serial.printf("[test] %s should be RED now\n", cfg_[i].id);
      digitalWrite(cfg_[i].redPin, on_);
      digitalWrite(cfg_[i].greenPin, off_);
      delay(stepMs);
      Serial.printf("[test] %s should be GREEN now\n", cfg_[i].id);
      digitalWrite(cfg_[i].redPin, off_);
      digitalWrite(cfg_[i].greenPin, on_);
      delay(stepMs);
      digitalWrite(cfg_[i].greenPin, off_);
    }
    for (size_t i = 0; i < n_; i++)
      if (fitted_[i]) showLeds(i);
  }

  // Writes "P1-01:1,P1-02:0" for the fitted spots (1 = car). Returns the length written.
  size_t report(char* out, size_t len) const {
    size_t used = 0;
    if (len) out[0] = '\0';
    for (size_t i = 0; i < n_; i++) {
      if (!fitted_[i]) continue;
      int w = snprintf(out + used, len - used, "%s%s:%d", used ? "," : "", cfg_[i].id, car_[i] ? 1 : 0);
      if (w < 0 || used + (size_t)w >= len) break;
      used += w;
    }
    return used;
  }

 private:
  static bool listed(const char* csv, const char* id) {
    size_t idLen = strlen(id);
    for (const char* p = csv; p && *p;) {
      const char* end = strchr(p, ',');
      size_t partLen = end ? (size_t)(end - p) : strlen(p);
      while (partLen && *p == ' ') { p++; partLen--; }
      if (partLen == idLen && strncmp(p, id, idLen) == 0) return true;
      p = end ? end + 1 : nullptr;
    }
    return false;
  }

  bool readCar(size_t i) const { return digitalRead(cfg_[i].sensorPin) == LOW; }

  void showLeds(size_t i) {
    digitalWrite(cfg_[i].greenPin, car_[i] ? off_ : on_);
    digitalWrite(cfg_[i].redPin, car_[i] ? on_ : off_);
  }

  uint8_t on_ = HIGH, off_ = LOW;
  SpotConfig cfg_[MAX] = {};
  bool fitted_[MAX] = {}, raw_[MAX] = {}, car_[MAX] = {};
  uint32_t changedAt_[MAX] = {};
  size_t n_ = 0;
};

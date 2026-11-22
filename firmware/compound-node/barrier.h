// barrier.h - one servo barrier arm, driven by commands from the server.
//
// Non-blocking: open() lifts the arm and sets a close time, update() lowers it when the time is
// up. Call update() on every pass through loop(); there is no delay() here, so network polling
// and other modules keep running while a barrier is up.
#pragma once

#include <Arduino.h>
#include <ESP32Servo.h>

constexpr int BARRIER_CLOSED_DEG = 0;
constexpr int BARRIER_OPEN_DEG = 90;
constexpr uint32_t BARRIER_MIN_HOLD_MS = 1000;   // node-local limits: the server cannot hold it
constexpr uint32_t BARRIER_MAX_HOLD_MS = 15000;  // open for longer than this, or for no time

class Barrier {
 public:
  // pin: GPIO of the servo signal wire. target: the command target this barrier answers to,
  // e.g. "barrier-P1". The string must outlive the Barrier (use a literal).
  void begin(uint8_t pin, const char* target) {
    target_ = target;
    servo_.setPeriodHertz(50);
    servo_.attach(pin, 500, 2400);
    servo_.write(BARRIER_CLOSED_DEG);   // always start closed
    open_ = false;
  }

  bool handles(const char* target) const { return target != nullptr && strcmp(target, target_) == 0; }

  // Lift the arm and hold it for holdMs (clamped). Already open: restart the hold, do not stack.
  void open(uint32_t holdMs) {
    if (holdMs < BARRIER_MIN_HOLD_MS) holdMs = BARRIER_MIN_HOLD_MS;
    if (holdMs > BARRIER_MAX_HOLD_MS) holdMs = BARRIER_MAX_HOLD_MS;
    if (!open_) {
      servo_.write(BARRIER_OPEN_DEG);
      open_ = true;
    }
    closeAt_ = millis() + holdMs;
  }

  // Lower the arm once the hold has run out. The signed subtraction keeps this correct when
  // millis() wraps around (about every 49 days).
  void update() {
    if (open_ && (int32_t)(millis() - closeAt_) >= 0) {
      servo_.write(BARRIER_CLOSED_DEG);
      open_ = false;
    }
  }

  bool isOpen() const { return open_; }
  const char* target() const { return target_; }

 private:
  Servo servo_;
  const char* target_ = "";
  bool open_ = false;
  uint32_t closeAt_ = 0;
};

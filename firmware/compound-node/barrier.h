// barrier.h - one servo barrier arm, driven by commands from the server, with an optional car
// interlock (IR sensor in the road under the arm) and an optional exit sensor (IR sensor on the
// inside, which opens the arm for a leaving car without a scan).
//
// Non-blocking: call update() on every pass through loop(). There is no delay() here, so the
// network and the other modules keep running while an arm is up. All of the safety logic lives
// here, on the node: it keeps working with no WiFi.
#pragma once

#include <Arduino.h>
#include <ESP32Servo.h>

constexpr int BARRIER_CLOSED_DEG = 0;
constexpr int BARRIER_OPEN_DEG = 90;
constexpr uint32_t BARRIER_MIN_HOLD_MS = 1000;      // node-local limits on what the server can ask for
constexpr uint32_t BARRIER_MAX_HOLD_MS = 15000;
constexpr uint32_t BARRIER_DEFAULT_HOLD_MS = 5000;  // used for exits
constexpr uint32_t BARRIER_CLEAR_MS = 1000;         // the lane must be clear this long before the hold counts
constexpr uint32_t BARRIER_REOPEN_WINDOW_MS = 1000; // after lowering, a car seen within this window lifts it again
constexpr uint32_t BARRIER_FAULT_MS = 60000;        // blocked this long while up = sensor fault (arm stays up)
constexpr uint32_t EXIT_DEBOUNCE_MS = 300;

class Barrier {
 public:
  // servoPin: servo signal. target: the command target, e.g. "barrier-P1" (must outlive the Barrier).
  // interlockPin / exitPin: TCRT5000 outputs (LOW = car), or -1 when not fitted. Unfitted pins are
  // never read, so a missing sensor can neither hold an arm up nor open it.
  void begin(uint8_t servoPin, const char* target, int8_t interlockPin = -1, int8_t exitPin = -1) {
    target_ = target;
    interlock_ = interlockPin;
    exit_ = exitPin;
    if (interlock_ >= 0) pinMode(interlock_, INPUT_PULLUP);
    if (exit_ >= 0) pinMode(exit_, INPUT_PULLUP);
    if (interlock_ >= 0)
      Serial.printf("[barrier] %s under-arm sensor (GPIO %d) at boot: %s\n", target_, interlock_,
                    digitalRead(interlock_) == LOW ? "CAR" : "clear");
    if (exit_ >= 0)
      Serial.printf("[barrier] %s exit sensor (GPIO %d) at boot: %s\n", target_, exit_,
                    digitalRead(exit_) == LOW ? "CAR" : "clear");
    servo_.setPeriodHertz(50);
    servo_.attach(servoPin, 500, 2400);
    if (carUnderArm()) {
      // Rebooted (e.g. a brown-out) with a car under the arm: never drop it on the car. Stay up;
      // update() lowers it once the lane has been clear for 1 s plus the hold.
      servo_.write(BARRIER_OPEN_DEG);
      open_ = true;
      holdMs_ = BARRIER_DEFAULT_HOLD_MS;
      holdFrom_ = millis() + BARRIER_CLEAR_MS;
      wasBlocked_ = true;
      blockedSince_ = millis();
      Serial.printf("[barrier] %s car under the arm at boot: staying up\n", target_);
    } else {
      servo_.write(BARRIER_CLOSED_DEG);   // otherwise always start closed
      open_ = false;
    }
  }

  bool handles(const char* target) const { return target != nullptr && strcmp(target, target_) == 0; }

  // Lift the arm and hold it for holdMs (clamped). Already open: restart the hold, do not stack.
  void open(uint32_t holdMs) {
    if (holdMs < BARRIER_MIN_HOLD_MS) holdMs = BARRIER_MIN_HOLD_MS;
    if (holdMs > BARRIER_MAX_HOLD_MS) holdMs = BARRIER_MAX_HOLD_MS;
    if (!open_) {
      servo_.write(BARRIER_OPEN_DEG);
      open_ = true;
      Serial.printf("[barrier] %s up\n", target_);
    }
    holdMs_ = holdMs;
    holdFrom_ = millis();
  }

  void update() {
    uint32_t now = millis();
    bool blocked = carUnderArm();
    if (blocked && !wasBlocked_) blockedSince_ = now;
    wasBlocked_ = blocked;

    updateExit(now);

    if (open_) {
      if (blocked) {
        holdFrom_ = now + BARRIER_CLEAR_MS;   // the hold only starts once the lane has been clear for 1 s
      } else if ((int32_t)(now - (holdFrom_ + holdMs_)) >= 0) {
        servo_.write(BARRIER_CLOSED_DEG);
        open_ = false;
        closedAt_ = now;
        Serial.printf("[barrier] %s down\n", target_);
      }
    } else if (blocked && closedAt_ != 0 && now - closedAt_ < BARRIER_REOPEN_WINDOW_MS) {
      Serial.printf("[barrier] %s car under the arm while lowering: back up\n", target_);
      open(BARRIER_DEFAULT_HOLD_MS);
    }

    bool interlockStuck = open_ && blocked && now - blockedSince_ >= BARRIER_FAULT_MS;
    bool exitStuck = exitCar_ && now - exitArrivedAt_ >= BARRIER_FAULT_MS;
    bool fault = interlockStuck || exitStuck;
    if (fault != faulted_) {
      Serial.printf("[barrier] %s %s\n", target_,
                    !fault ? "sensors ok again" : interlockStuck ? "FAULT: sensor under the arm blocked for 60 s"
                                                                 : "FAULT: exit sensor blocked for 60 s");
    }
    faulted_ = fault;
  }

  bool isOpen() const { return open_; }
  bool faulted() const { return faulted_; }   // reported to the server; the arm stays up meanwhile
  const char* target() const { return target_; }

 private:
  bool carUnderArm() const { return interlock_ >= 0 && digitalRead(interlock_) == LOW; }

  // A car arriving at the exit sensor opens the arm; while it waits there the arm stays up.
  void updateExit(uint32_t now) {
    if (exit_ < 0) return;
    bool raw = digitalRead(exit_) == LOW;
    if (raw != exitRaw_) {
      exitRaw_ = raw;
      exitChangedAt_ = now;
    } else if (raw != exitCar_ && now - exitChangedAt_ >= EXIT_DEBOUNCE_MS) {
      exitCar_ = raw;
      if (exitCar_) {
        exitArrivedAt_ = now;
        Serial.printf("[barrier] %s exit: car leaving\n", target_);
        open(BARRIER_DEFAULT_HOLD_MS);
      }
    }
    // A car waiting at the exit keeps the arm up, but only up to the 15 s cap: a stuck or
    // over-sensitive exit sensor must not hold the gate open for anyone. The interlock still
    // protects a car that is actually under the arm, and a sensor stuck for 60 s is reported.
    if (exitCar_ && open_ && now - exitArrivedAt_ < BARRIER_MAX_HOLD_MS && (int32_t)(holdFrom_ - now) < 0) {
      holdFrom_ = now;
    }
  }

  Servo servo_;
  const char* target_ = "";
  int8_t interlock_ = -1, exit_ = -1;
  bool open_ = false, wasBlocked_ = false, faulted_ = false;
  bool exitRaw_ = false, exitCar_ = false;
  uint32_t holdMs_ = BARRIER_DEFAULT_HOLD_MS, holdFrom_ = 0, closedAt_ = 0, blockedSince_ = 0, exitChangedAt_ = 0,
           exitArrivedAt_ = 0;
};

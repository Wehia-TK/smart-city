// Copy this file to config.h (same folder) and fill it in. config.h is git-ignored.
#pragma once

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// Laptop demo:  "http://<laptop-ip>:5000"  (the address start-demo.bat prints)
// Hosted app:   "https://your-app.example.com"  (no trailing slash)
#define SERVER_URL "http://192.168.1.50:5000"

#define DEVICE_ID "gate-node-01"
#define DEVICE_KEY "demo-device-key"   // hosted app: the value set in SC_DEVICE_KEYS

// ---- Azure IoT Hub instead of HTTP polling (1 = on). Needs the PubSubClient library.
// Host, device id and key come from scripts/iot-device.ps1. With 1, SERVER_URL and DEVICE_KEY
// are not used.
#define USE_IOT_HUB 0
#define IOT_HUB_HOST "iot-sc-platform-neu-xxxx.azure-devices.net"
#define IOT_DEVICE_ID "staging-gate-node-01"
#define IOT_DEVICE_KEY "c2VjcmV0LWRldmljZS1rZXk="   // base64, as IoT Hub gives it

#define POLL_INTERVAL_MS 1000   // laptop demo. Hosted app: use 2000 or more, polls use the app's shared Redis quota (see README)
#define HTTP_TIMEOUT_MS 2000    // hosted app: use 10000, a sleeping Vercel function can take seconds to answer

// HTTPS: paste the server's root certificate (PEM) between the quotes below. Only if you cannot,
// set ALLOW_INSECURE_TLS to 1 for a demo: the device key is then not protected from interception.
#define ALLOW_INSECURE_TLS 0
static const char ROOT_CA[] = "";

// ---- Barriers: servo signal pins
#define PIN_BARRIER_GATE 21
#define PIN_BARRIER_P1 18

// ---- Barrier sensors (TCRT5000 modules, output LOW = car, powered from 3.3 V)
// Interlock: in the road under the arm; the arm never lowers onto a car.
// Exit: on the inside, before the arm; a car arriving there lifts the arm with no scan.
#define PIN_INTERLOCK_GATE 25
#define PIN_INTERLOCK_P1 26
#define PIN_EXIT_GATE 27
#define PIN_EXIT_P1 15
// Set to 1 only once that sensor is wired. Unfitted sensors are never read.
#define INTERLOCK_GATE_FITTED 0
#define INTERLOCK_P1_FITTED 0
#define EXIT_GATE_FITTED 0
#define EXIT_P1_FITTED 0

// ---- Parking spots: {id, sensor pin, green LED pin, red LED pin}
// One RGB LED per spot, each colour leg through its own resistor from its pin (220 ohm red, 100-150 ohm
// green); the blue leg is not connected. Common anode (long leg to 3V3): LED_COMMON_ANODE 1, a colour
// lights when its pin is LOW. Common cathode (long leg to GND): LED_COMMON_ANODE 0.
// With common-anode LEDs, P1-04's red leg on GPIO 2 can sit high at boot: if an upload won't start,
// hold BOOT while it says Connecting.
#define LED_COMMON_ANODE 1
// LED wiring check at boot: 1 = red/green once per spot, 2 = loop forever (no WiFi, no barriers), 0 = off.
#define LED_SELF_TEST 1
#define SPOT_TABLE { {"P1-01", 32, 23, 22}, {"P1-02", 33, 19, 4}, {"P1-03", 13, 16, 17}, {"P1-04", 14, 5, 2} }
// Spots that have a sensor wired, comma separated, e.g. "P1-01,P1-02,P1-03,P1-04". Others are not
// read or reported, and their LEDs stay off.
#define SPOTS_FITTED ""

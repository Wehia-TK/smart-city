// Copy this file to config.h (same folder) and fill it in. config.h is git-ignored.
#pragma once

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// Laptop demo:  "http://<laptop-ip>:5000"  (the address start-demo.bat prints)
// Hosted app:   "https://your-app.example.com"
#define SERVER_URL "http://192.168.1.50:5000"

#define DEVICE_ID "gate-node-01"
#define DEVICE_KEY "demo-device-key"   // hosted app: the value set in SC_DEVICE_KEYS

#define POLL_INTERVAL_MS 1000   // laptop demo. Hosted app: use 2000 or more, polls use the app's shared Redis quota (see README)
#define HTTP_TIMEOUT_MS 2000    // a TLS handshake can take longer: raise this for https if polls time out

// HTTPS: paste the server's root certificate (PEM) between the quotes below. Only if you cannot,
// set ALLOW_INSECURE_TLS to 1 for a demo: the device key is then not protected from interception.
#define ALLOW_INSECURE_TLS 0
static const char ROOT_CA[] = "";

// Servo signal pins (output-capable GPIOs). Analog sensors added later must use ADC1 (GPIO 32-39).
#define PIN_BARRIER_GATE 21
#define PIN_BARRIER_P1 18
#define PIN_BARRIER_P2 19

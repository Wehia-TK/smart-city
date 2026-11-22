# Smart Compound: Hardware per Module (Bill of Materials, Egypt)

> Prices are in EGP. They were checked on **2026-10-16** at two Egyptian shops that list prices online:
>
> - **M** = [Makers Electronics](https://makerselectronics.com) (Alexandria, ships across Egypt)
> - **F** = [Future Electronics Egypt](https://store.fut-electronics.com) (Abbassia, Cairo)
>
> Where the two shops differ, the table uses the cheaper one. Lines marked **est.** are my estimates, because I couldn't find a listing for them.
> Prices in Egypt change often, so check again before ordering. Plan for one demo station per module, as in [system-design.md](system-design.md) §3.

## Design rules for every station

- **One ESP32 DevKit (30-pin) per station.** It connects straight to Azure IoT Hub over MQTT/TLS.
- **Analog sensors go on ADC1 only** (GPIO 32–39). ADC2 doesn't work while WiFi is on.
- **No 220 V anywhere in the demo.** The loads are 5 V/12 V (LEDs, fan, pump), so nothing on the bench is dangerous to touch. The relay boards are the same ones that would switch real loads.
- **Safety logic runs on the node:** gate beam interlock, traffic-light interlock, gas buzzer, and pump max-run timer.

---

## 1. Gate & access (`gate-01`)

The barrier opens when the app or the guard grants access. The IR beam stops it closing on a car, and a guard button opens it locally.

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board 30-pin (WiFi + BT) | 1 | 260 | 260 | F |
| MG996R metal-gear servo (barrier arm) | 1 | 180 | 180 | F |
| IR obstacle sensor (the "beam": car under the barrier) | 1 | 25 | 25 | M |
| 22 mm momentary push button (guard's local open) | 1 | 50 | 50 | M |
| LCD 16×2 with I2C ("Welcome · C-302") | 1 | 119 | 119 | F |
| Red + green 5 mm LEDs, buzzer 5 V | 1 set | 12 | 12 | F |
| **Subtotal** | | | **646** | |
| *Optional:* ESP32-CAM (OV2640) + CAM-MB USB programmer, for a camera at the gate instead of the laptop webcam | 1 | 570 | 570 | M |

## 2. Smart parking + lot barrier (`parking-01`)

Spot sensors for a scale-model lot (4 spots shown), plus the P1 barrier that only lifts for a reservation.

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| HC-SR04 ultrasonic sensor (one per spot) | 4 | 40 | 160 | M |
| SG90 micro servo (lot barrier) | 1 | 75 | 75 | M |
| Red/green LED per spot (free/occupied) | 8 | 1 | 8 | F |
| **Subtotal** | | | **503** | |

> **Gate and parking on one ESP32 (`gate-node-01`).** The first software step runs the main gate barrier and the P1/P2 lot barriers from a single board (`firmware/compound-node/`). That drops one ESP32 (−260) and adds one more SG90 for the P2 barrier (+75), so §1 + §2 cost **964** instead of 1,149. Power the three servos from a 5 V supply of at least 3 A (the MG996R alone can draw about 2.5 A stalled). The gate's IR beam, guard button and LCD stay on this node as later modules.

> HC-SR04 echo pins output 5 V. Add a 1 kΩ / 2 kΩ divider on each one before it reaches the ESP32 (3.3 V).

## 3. Environmental monitoring (`env-01`)

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| DHT22 temperature & humidity (precise) | 1 | 285 | 285 | F |
| MQ-135 air quality sensor | 1 | 90 | 90 | F |
| MQ-2 smoke/gas sensor (drives the gas alarm) | 1 | 55 | 55 | M |
| Buzzer + red LED (local alarm, works offline) | 1 set | 11 | 11 | F |
| **Subtotal** | | | **701** | |

> Cheaper option: a DHT11 (45, M) instead of the DHT22 brings this to **461**, but it's less accurate (±2 °C, whole-number readings).
> The MQ sensors need 5 V for their heaters, and their analog output goes above 3.3 V, so they need a resistor divider into ADC1.

## 4. Unit control + energy meter (`unit-101`)

The relays switch the apartment's "devices" from the app. The current sensor makes the energy card in My Home show real readings.

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| 4-channel 5 V relay module (lights ×3 + AC) | 1 | 120 | 120 | M |
| ACS712 5 A current sensor (energy meter) | 1 | 80 | 80 | M |
| SG90 servo (door lock) | 1 | 75 | 75 | M |
| Reed switch module + magnet (window open/closed) | 1 | 30 | 30 | M |
| LEDs as room lights | 4 | 1 | 4 | F |
| 12 V DC fan 80 mm (stands in for the AC) | 1 | 150 | 150 | M |
| **Subtotal** | | | **719** | |

## 5. Street lights (`lights-01`)

Lights come on by LDR and schedule, then brighten when the PIR sees activity. This matches the adaptive lamps in the 3D map.

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| LDR + 10 kΩ resistor | 1 | 5 | 5 | M |
| PIR motion sensor HC-SR501 | 1 | 45 | 45 | M |
| IRF520 MOSFET module (PWM dimming) | 1 | 45 | 45 | M |
| White 5 mm straw-hat LEDs (lamp heads) | 6 | 1 | 6 | F |
| **Subtotal** | | | **361** | |

## 6. Traffic lights (`traffic-01`)

A two-way junction with an interlocked state machine. The side road gets green only when an IR sensor sees a waiting car, matching the demand-actuated lights in the 3D map.

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| Red / yellow / green 5 mm LEDs (2 heads) | 6 | 1 | 6 | F |
| IR obstacle sensor (car waiting on each approach) | 2 | 25 | 50 | M |
| 220 Ω resistors | 6 | — | 10 | est. |
| **Subtotal** | | | **326** | |

> **Saving:** street lights and traffic lights can share one ESP32 as a single "street" station. Combined that costs **427** instead of 687.

## 7. Irrigation (`irrigation-01`), runs on a schedule

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| ESP32 dev board | 1 | 260 | 260 | F |
| IRF520 MOSFET module (switches the pump) | 1 | 45 | 45 | M |
| Mini water pump (5–6 V) | 1 | 65 | 65 | F |
| Soil moisture sensor (display only) | 1 | 40 | 40 | M |
| Silicone tube 1 m + small tank | 1 | 40 | 40 | est. |
| **Subtotal** | | | **450** | |

> For a real-looking valve, swap the pump for a 12 V ½″ solenoid valve (175, M). It needs water pressure, so a pump is easier on a table.

## 8. Waste collection

Software only: a schedule plus reminders. **0 EGP.**

## 9. Shared: power, wiring, prototyping

| Part | Qty | Unit | Total | Shop |
|---|---|---|---|---|
| Breadboard 840 points (one per station) | 7 | 60 | 420 | F |
| LM2596 adjustable buck converter (12 V → 5 V for servos, MQ heaters, relays) | 3 | 80 | 240 | F |
| 12 V 2 A wall adapter (DC jack) | 2 | 150 | 300 | est. |
| Jumper wire kit (350 pcs) | 1 | 170 | 170 | M |
| Male-female jumpers | 40 | 1.5 | 60 | F |
| Resistor assortment, extra LEDs | 1 | 60 | 60 | est. |
| Micro-USB data cables (flashing/powering ESP32s) | 4 | 40 | 160 | est. |
| **Subtotal** | | | **1,410** | |

> Servos and MQ heaters draw current spikes that reset an ESP32 running from USB. Power them from the buck converter, not the ESP32's 5 V pin, and connect all the grounds together.

---

## Total

| Module | EGP |
|---|---|
| 1. Gate & access | 646 |
| 2. Parking + lot barrier | 503 |
| 3. Environment | 701 |
| 4. Unit control + energy | 719 |
| 5. Street lights | 361 |
| 6. Traffic lights | 326 |
| 7. Irrigation | 450 |
| 8. Waste | 0 |
| 9. Shared power & wiring | 1,410 |
| **All stations** | **5,116** |
| Spares: 2 extra ESP32s + ~10% for burnt/missing parts | ~1,050 |
| **Budget to plan for** | **≈ 6,200 EGP** |

**Ways to spend less:**

- Street and traffic lights on one ESP32: −260
- Gate and parking on one ESP32: −185 (see the note under §2)
- DHT11 instead of DHT22: −240
- Keep the laptop webcam instead of an ESP32-CAM: the ESP32-CAM isn't included in the total anyway

**Not priced:** the scale-model base (foam board, acrylic, glue) and a multimeter / soldering iron if the team doesn't own them.

**Cloud cost is zero at demo scale.** Azure IoT Hub F1 (8,000 messages a day) and AI Vision F0 are free tiers. App Service B1 and PostgreSQL B1ms come out of the student credit ([system-design.md](system-design.md) §11).

**Buying tips:**

- Both shops sell the same ESP32 30-pin board (260–280). Order everything from one shop to pay delivery once.
- Future Electronics is next to Ain Shams Engineering in Abbassia, so you can pick up in person.
- Test every ESP32 and HC-SR04 the day it arrives. These are the parts most likely to be dead on arrival.

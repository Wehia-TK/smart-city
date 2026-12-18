# Professor Demo: Run Guide

## Before the meeting

1. **Same WiFi:** the laptop and phone must be on the same network. Bring a phone hotspot as a backup, and connect the laptop to it.
2. Double-click **`start-demo.bat`**. The window prints two addresses:
   - **Laptop:** `http://localhost:5000`. Use this address for security and admin, because the webcam only works on `localhost`.
   - **Phone:** `http://<laptop-ip>:5000`. Open this in Chrome on the phone for the resident app.
3. The first time it runs, **Windows Firewall will ask about Python.** Allow it on *private networks*, or the phone can't connect. On university WiFi (a "public" network), use the hotspot instead.
4. On the laptop, sign in as **Officer Khaled** (security) and allow camera access. On the phone, sign in as **Omar Hassan** (unit owner). To show the admin view, open a second laptop tab and sign in as **Compound Admin**.
5. Tap **Reset demo data** on the login screen so you start from a clean state.

> All demo accounts are one-tap buttons on the login screen. Data is kept in `backend/demo_server/data.json`, so it survives a server restart.

## Suggested script (~8 minutes)

| # | Who | Show | What to say |
|---|---|---|---|
| 1 | Phone | **Home**: greeting, 3D compound map with the unit highlighted, live parking and environment cards | "Each resident sees their own unit. Parking and environment data come from the IoT nodes. They're simulated for now." |
| 2 | Phone | **My gate pass** → QR code with a countdown | "Personal codes refresh every 30 seconds, so a screenshot stops working." |
| 3 | Laptop | Hold the phone up to the webcam → **ACCESS GRANTED · Owner of C-302**, and the barrier lifts on the 3D map | Access control works end to end. |
| 4 | Phone | **Access → Invite visitor** → name, 1 day → QR | "Each unit can have at most 5 active visitor passes. The admin can change the limit." |
| 5 | Laptop | Scan the visitor QR → granted. Then revoke it on the phone and scan again → **denied: revoked** | The resident stays in control. |
| 6 | Phone | **Uber / Careem** → ride pass. Scan it twice → the second scan is **denied: single-use** | Ride passes work for one entry only. |
| 7 | Phone | Invite visitors until **5 / 5** → the button disables | The invite limit in action. |
| 8 | Laptop | **Deliveries** → Talabat, unit C-302 → **Notify resident**. Phone pops up the approval → **Let them in** → it shows in the gate log | Replaces the IIC chatbot delivery flow. |
| 9 | Phone | **Household → Register a person** (driver) → show their QR → scan it → granted. Remove them → scan → **denied** | Registering people to a unit, each with their own QR. |
| 10 | Phone | **My Home**: tap lights, door, window and AC in the 3D model, and the switches change to match | Unit control. On real hardware these become ESP32 relays. |
| 11 | Phone | **Home** → tap a padel court on the 3D map → the booking sheet opens → pick a time → book | "Courts are booked straight from the map. Each unit can hold 3 upcoming bookings." |
| 12 | Phone | **Club** → See membership plans → Family Club → subscribe. The card shows who's covered (family, not staff) | Memberships. Members get 20% off courts. |
| 13 | Laptop | Security → switch the scanner to **Clubhouse** → scan the resident's personal QR → **WELCOME TO THE CLUB**. Scan a non-member → **NO CLUB ACCESS** | One personal pass works for both the gate and the gym. |
| 14 | Laptop | **Admin** tab: overview stats, 3D map with live parking, **Facilities** (court schedule, utilisation, membership revenue), gate log, invite limit setting | The management dashboard. |
| 15 | Laptop → Phone | Admin → **Notices** → post "Pool reopens tomorrow" → the phone chimes and shows it, and it's listed on Home | Management can reach every resident at once. |
| 16 | Phone | **My Home** → energy card. Turn on the AC and watch the live kW jump and today's kWh climb | "This is where the ESP32 current sensor plugs in." |
| 17 | Laptop → Phone | Admin → **Safety** → Gas leak · Building C → Raise. The phone goes full-screen red with a siren, the map shows Building C pulsing red → tap **I'm safe** → the admin sees 1/4 accounted for → **Resolve** | The full IoT story: sensor → cloud → people. In production the MQ-135 gas node raises this automatically. |
| 18 | Laptop | Admin → **Analytics**: gate traffic by hour, court bookings by day, memberships by plan | Management insight. |
| 19 | Phone → Laptop | **Access → Parking**: the unit's own underground space (B1-C302; villas get their driveway), the gated lot **P1** with its 4 spots, and open lot **P3** by the gate (no reservation). **Reserve a spot** → pick the visitor invited in step 4. On the laptop, keep the scanner on **Main gate** and scan the visitor's parking QR → **denied: scan it at the parking lot gate**. Switch to **Parking P1** → **BARRIER UP · P1-0x**. A car drives through the lot barrier into that spot on the 3D map | "Parking is free. Every unit has its own garage space. The gated lot takes one reservation per household plus one per invited visitor, and its barrier only opens for them. With the access node running, each P1 spot shows its real state from an IR sensor." |
| 20 | Phone → Laptop | **Unit → Repairs → Report a problem** (Plumbing, "Bathroom tap dripping"). Admin → **Maintenance** → Assign technician → Start work → Complete with a EGP 250 fee. The phone gets a notification at each step | Work orders with a full audit trail. |
| 21 | Phone | **Unit → Bills**: this month's breakdown (service charge, court, parking, repair fee), the statement, **Pay** (demo, no card). Admin → **Billing** shows outstanding, billed and collected | "Everything a resident pays for goes on one monthly bill for the unit." |
| 22 | — | Open **`docs/Smart-Compound-Architecture.pdf`** (one page) | "This is what's built, what's simulated, and how each part becomes ESP32 + Azure." |

### The live 3D gate (works alongside steps 4–8)

- The security console's map starts **at the main gate**. When a resident creates a visitor or Uber pass, or security registers a courier, **a car drives up and queues at the closed barrier** with a label ("Visitor · Hana → C-302").
- Scanning the pass, or **tapping the car → Check pass**, lifts the barrier and that car drives to its building. A denied pass makes the car turn around and leave. **Open gate manually** lets the front car in.
- Residents who scan in walk from the gate to their building. Gym check-ins walk into the clubhouse.
- Point out: **adaptive traffic lights** (the side road only gets green when a car is waiting; they can never show conflicting greens), **people crossing at zebras with cars giving way**, and at **night** (moon button) **street lamps that brighten as cars and people pass**.

> Step 3 now also shows the visitor-arrival notification: when the guard scans a visitor's QR, the resident's phone says "*Name* just arrived".
> Choosing a scanner location (Main gate, Clubhouse, Parking P1) also moves the 3D camera there.

### Real barriers (optional, needs the ESP32 node)

With `firmware/compound-node/` flashed and online, a granted scan also lifts the matching servo: the main gate for gate scans (and for **Open gate manually** and an approved courier), P1 for lot scans. The scanner result shows `barrier: queued`, or `offline` if the node isn't polling (the scan still works either way). Clubhouse scans and denied scans move nothing.

- **Spots:** put a model car on a P1 spot: its LED turns red on the board straight away, and within a few seconds the app and the 3D map show it taken. Lift it off: green and free.
- **No closing on a car:** hold a car under a lifted arm: it stays up, and lowers about 6 s after the car leaves (1 s of clear lane, then the 5 s hold). If the sensor stays blocked for a minute, the security console warns "barrier sensor blocked".
- **Free exit:** drive a car up to a barrier from the inside: it lifts with no scan.

Setup and wiring are in the sketch's README.

## Be upfront about

- **Environment data and the open lot P3 are simulated** by the server. P1's spots come from the access node's IR sensors when it's online.
- This server is a **demo backend**. The real one adds PostgreSQL, Azure IoT Hub and JWT roles (see `docs/system-design.md`).
- **Plate recognition isn't in this demo.** QR is the main entry path, and plates are planned as a proof of concept.

## If something goes wrong

| Problem | Fix |
|---|---|
| Phone can't open the page | Check the firewall prompt (step 3), check both devices are on the same WiFi, or switch to the hotspot |
| Camera says "unavailable" | Open the laptop view at `http://localhost:5000`, not the IP address, and allow the camera in Chrome |
| QR won't scan | Turn up the phone's brightness, hold it 20–30 cm from the camera, or use **paste a pass code** under the scanner |
| Data looks messy | Use **Reset demo data** on the login screen or in Admin → Settings |
| Changed Flutter code | `cd app` then `flutter build web --release`, then restart `start-demo.bat` |

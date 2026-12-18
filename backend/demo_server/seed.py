"""Seed data for the demo. Delete data.json (or POST /api/demo/reset) to restore it.

Compound layout (must match app/web/three/compound.html):
  Phase 1: buildings A-L, 4 floors, 2 units per floor   -> 96 apartments
  Phase 2: buildings M-U, 8 floors, 2 units per floor   -> 144 apartments
           villas V-01..V-14 along the two crescents    -> 14 villas
Unit code = <building>-<floor><unit>, e.g. C-302 = building C, floor 3, unit 02. Villas are V-<nn>.
"""

import random
import time
from datetime import date, datetime, timedelta

BUILDING_FLOORS = {**{b: 4 for b in "ABCDEFGHIJKL"}, **{b: 8 for b in "MNOPQRSTU"}}
VILLAS = 14
UNITS_PER_FLOOR = 2
DEMO_PASSWORD = "demo123"  # noqa: S105 - published demo accounts
SCHEMA = 7  # bump when the data shape changes; older data files are re-seeded

# Courts open 08:00-23:00 in one-hour slots. Prices in EGP per hour.
FACILITIES = [
    {
        "id": "padel-1",
        "name": "Padel Court 1",
        "type": "padel",
        "price": 300,
        "open": 8,
        "close": 23,
        "capacity": "4 players",
        "location": "Sports area, north of Building B",
    },
    {
        "id": "padel-2",
        "name": "Padel Court 2",
        "type": "padel",
        "price": 300,
        "open": 8,
        "close": 23,
        "capacity": "4 players",
        "location": "Sports area, north of Building C",
    },
    {
        "id": "football",
        "name": "Football Pitch",
        "type": "football",
        "price": 700,
        "open": 8,
        "close": 23,
        "capacity": "5-a-side, 10 players",
        "location": "North of Building A",
    },
]

# Clubhouse & gym plans. "family" covers everyone registered to the unit.
PLANS = [
    {
        "id": "gym-1m",
        "name": "Gym & Clubhouse",
        "scope": "individual",
        "months": 1,
        "price": 900,
        "perks": ["Gym access 6:00-24:00", "Clubhouse lounge", "Pool club", "20% off court bookings"],
    },
    {
        "id": "gym-12m",
        "name": "Gym & Clubhouse · Annual",
        "scope": "individual",
        "months": 12,
        "price": 8640,
        "perks": ["Everything in monthly", "2 months free", "1 personal-training session per month"],
    },
    {
        "id": "family-1m",
        "name": "Family Club",
        "scope": "family",
        "months": 1,
        "price": 1800,
        "perks": ["Owner + family members", "Gym, lounge, pool club", "Kids' activities", "20% off court bookings"],
    },
    {
        "id": "family-12m",
        "name": "Family Club · Annual",
        "scope": "family",
        "months": 12,
        "price": 17280,
        "perks": ["Everything in Family monthly", "2 months free", "Priority court booking"],
    },
]

MAX_UPCOMING_BOOKINGS = 3  # per unit, across all courts

# A typical weekday at the main gate (entries per hour). The analytics chart adds today's
# real scans on top, so the demo compound's handful of entries doesn't look like an empty gate.
TRAFFIC_BASELINE = [3, 1, 1, 0, 1, 4, 14, 38, 52, 31, 22, 24, 27, 25, 30, 41, 47, 55, 49, 36, 28, 21, 12, 6]

# Unit power draw in watts, for the simulated energy monitor.
POWER_W = {"base": 180, "light": 15, "ac_on": 1400, "tv_on": 110}

# Egyptian residential electricity tiers (approximate, EGP per kWh), applied progressively.
TARIFF = [(50, 0.68), (50, 0.78), (100, 0.95), (150, 1.55), (300, 1.95), (350, 2.10), (10**9, 2.23)]

ALERT_KINDS = {
    "gas": {
        "label": "Gas leak",
        "advice": "Leave the building by the stairs. Don't use lifts, light switches or flames.",
    },
    "fire": {"label": "Fire", "advice": "Leave the building by the stairs and gather at the central park."},
    "water": {
        "label": "Water leak",
        "advice": "Water to the building is being shut off. Avoid basement and ground-floor storage.",
    },
}
MEMBER_COURT_DISCOUNT = 0.2

# Parking. Every apartment has one assigned underground space under its building, every villa
# its own driveway; nobody reserves those. On top of that:
#   - gated lot P1 (the scale model's 4 sensed spots): free to use, but the barrier only opens
#     for a reservation inside it. Each unit may hold 1 reservation for the household and 1 per
#     active visitor pass.
#   - open lot P3 by the main gate: no barrier, no reservation, first come first served.
LOTS = {"P1": "Parking P1 · by the clubhouse"}
OPEN_LOTS = {"P3": "Visitor parking P3 · by the main gate"}
LOT_SIZES = {"P1": 4, "P3": 32}

# ESP32 nodes and the modules they host. A module is addressed as "<kind>-<location>"; the scan
# location (gate / P1) picks the barrier; "spots" are the parking spots the node senses.
# Keys come from SC_DEVICE_KEYS, see devices.py.
DEVICES = {"gate-node-01": {"modules": ["barrier-gate", "barrier-P1"], "spots": ["P1-01", "P1-02", "P1-03", "P1-04"]}}
PARKING_EARLY_MIN = 15  # the gate accepts a reservation this many minutes before it starts

# Monthly compound service charge (security, cleaning, landscaping), billed on the 1st.
SERVICE_CHARGE = {"apartment": 1250, "villa": 3000}

MAINTENANCE_CATEGORIES = {
    "plumbing": "Plumbing",
    "electrical": "Electrical",
    "ac": "Air conditioning",
    "carpentry": "Carpentry",
    "painting": "Painting",
    "appliance": "Appliances",
    "pest": "Pest control",
    "other": "Other",
}
TECHNICIANS = [
    {"id": "t-ahmed", "name": "Ahmed Saleh", "skills": ["plumbing", "pest", "other"]},
    {"id": "t-mostafa", "name": "Mostafa Gamal", "skills": ["electrical", "appliance", "other"]},
    {"id": "t-hossam", "name": "Hossam Ezz", "skills": ["ac", "appliance"]},
    {"id": "t-ramy", "name": "Ramy Fouad", "skills": ["carpentry", "painting", "other"]},
]


def home_defaults():
    return {
        "light_living": False,
        "light_bedroom": False,
        "light_kitchen": False,
        "light_bathroom": False,
        "door_locked": True,
        "window_open": False,
        "ac_on": False,
        "ac_temp": 23,
        "tv_on": False,
        "curtains_open": True,
    }


def seed_data():
    now = int(time.time())
    rng = random.Random(7)
    units = {}
    for b, floors in BUILDING_FLOORS.items():
        for f in range(1, floors + 1):
            for n in range(1, UNITS_PER_FLOOR + 1):
                units[f"{b}-{f}{n:02d}"] = {
                    "building": b,
                    "floor": f,
                    "number": n,
                    "phase": 1 if b <= "L" else 2,
                    "type": "3BR" if n == 1 else "2BR",
                }
    for n in range(1, VILLAS + 1):
        units[f"V-{n:02d}"] = {"building": "V", "floor": 0, "number": n, "phase": 2, "type": "Villa"}

    users = [
        {
            "id": "u-omar",
            "name": "Omar Hassan",
            "role": "owner",
            "unit": "C-302",
            "relation": "owner",
            "email": "omar@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0001",
            "demo": True,
        },
        {
            "id": "u-nour",
            "name": "Nour Hassan",
            "role": "member",
            "unit": "C-302",
            "relation": "family",
            "email": "nour@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0002",
            "demo": True,
        },
        {
            "id": "u-ali",
            "name": "Ali Hassan",
            "role": "member",
            "unit": "C-302",
            "relation": "family",
            "email": "",
            "password": "",
            "phone": "",
        },
        {
            "id": "u-samir",
            "name": "Samir Fathy",
            "role": "member",
            "unit": "C-302",
            "relation": "driver",
            "email": "",
            "password": "",
            "phone": "+20 100 000 0004",
        },
        {
            "id": "u-mariam",
            "name": "Mariam Adel",
            "role": "owner",
            "unit": "A-101",
            "relation": "owner",
            "email": "mariam@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0005",
        },
        {
            "id": "u-karim",
            "name": "Karim Nabil",
            "role": "owner",
            "unit": "E-202",
            "relation": "owner",
            "email": "karim@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0006",
        },
        {
            "id": "u-laila",
            "name": "Laila Samir",
            "role": "owner",
            "unit": "P-502",
            "relation": "owner",
            "email": "laila@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0007",
        },
        {
            "id": "u-tarek",
            "name": "Tarek Mansour",
            "role": "owner",
            "unit": "S-701",
            "relation": "owner",
            "email": "tarek@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0008",
        },
        {
            "id": "u-hana",
            "name": "Hana Fawzy",
            "role": "owner",
            "unit": "V-03",
            "relation": "owner",
            "email": "hana@demo.sc",
            "password": DEMO_PASSWORD,
            "phone": "+20 100 000 0009",
            "demo": True,
        },
        {
            "id": "u-guard",
            "name": "Officer Khaled",
            "role": "security",
            "email": "gate@demo.sc",
            "password": DEMO_PASSWORD,
            "demo": True,
        },
        {
            "id": "u-admin",
            "name": "Compound Admin",
            "role": "admin",
            "email": "admin@demo.sc",
            "password": DEMO_PASSWORD,
            "demo": True,
        },
    ]
    for u in users:
        u.setdefault("active", True)

    passes = [
        {
            "id": "p-seed1",
            "type": "visitor",
            "unit": "C-302",
            "created_by": "u-omar",
            "created_by_name": "Omar Hassan",
            "name": "Youssef Ibrahim",
            "plate": "س ع د 4821",
            "company": "",
            "phone": "",
            "valid_from": now - 3600,
            "valid_to": now + 20 * 3600,
            "single_use": False,
            "status": "active",
            "entries": 1,
            "created_at": now - 3600,
        },
        {
            "id": "p-seed2",
            "type": "visitor",
            "unit": "C-302",
            "created_by": "u-omar",
            "created_by_name": "Omar Hassan",
            "name": "Salma Mostafa",
            "plate": "",
            "company": "",
            "phone": "",
            "valid_from": now - 2 * 86400,
            "valid_to": now - 86400,
            "single_use": False,
            "status": "active",
            "entries": 2,
            "created_at": now - 2 * 86400,
        },
    ]

    events = [
        {
            "id": "e-seed3",
            "ts": now - 1800,
            "kind": "qr",
            "decision": "granted",
            "reason": "Owner of C-302",
            "subject": "Omar Hassan",
            "unit": "C-302",
        },
        {
            "id": "e-seed2",
            "ts": now - 3500,
            "kind": "qr",
            "decision": "granted",
            "reason": "Visitor for C-302",
            "subject": "Youssef Ibrahim (⁨س ع د 4821⁩)",
            "unit": "C-302",
        },
        {
            "id": "e-seed1",
            "ts": now - 5400,
            "kind": "qr",
            "decision": "denied",
            "reason": "QR code expired",
            "subject": "",
            "unit": "",
        },
    ]

    deliveries = [
        {
            "id": "d-seed1",
            "unit": "C-302",
            "company": "Talabat",
            "courier": "Hany",
            "note": "",
            "status": "approved",
            "created_at": now - 7200,
            "decided_at": now - 7150,
            "decided_by": "Omar Hassan",
        },
    ]

    parking = [
        {"id": f"{zone}-{i:02d}", "zone": zone, "occupied": zone in OPEN_LOTS and rng.random() < 0.5, "updated_at": now}
        for zone, n in LOT_SIZES.items()
        for i in range(1, n + 1)
    ]

    home = {code: home_defaults() for code in units}
    home["C-302"].update(light_living=True, ac_on=True)

    # Other units' court bookings over the next week, so the slot grid looks lived-in.
    # Evenings are busier than mornings, like a real compound.
    other_units = [c for c in units if c != "C-302"]
    bookings = []
    today = date.today()
    for d in range(8):
        day = (today + timedelta(days=d)).isoformat()
        for fac in FACILITIES:
            for hour in range(fac["open"], fac["close"]):
                busy = 0.55 if hour >= 18 else 0.25 if hour >= 15 else 0.12
                if rng.random() < busy:
                    unit = rng.choice(other_units)
                    bookings.append(
                        {
                            "id": f"b-seed{len(bookings)}",
                            "facility": fac["id"],
                            "unit": unit,
                            "user_id": "",
                            "user_name": f"Unit {unit}",
                            "date": day,
                            "hour": hour,
                            "price": fac["price"],
                            "status": "booked",
                            "created_at": now - 86400,
                        }
                    )

    memberships = [
        {
            "id": "m-seed1",
            "unit": "A-101",
            "plan": "family-1m",
            "member_ids": ["u-mariam"],
            "start": now - 10 * 86400,
            "end": now + 20 * 86400,
            "auto_renew": True,
            "price": 1800,
            "status": "active",
            "created_at": now - 10 * 86400,
        },
        {
            "id": "m-seed2",
            "unit": "P-502",
            "plan": "gym-12m",
            "member_ids": ["u-laila"],
            "start": now - 40 * 86400,
            "end": now + 325 * 86400,
            "auto_renew": True,
            "price": 8640,
            "status": "active",
            "created_at": now - 40 * 86400,
        },
    ]

    announcements = [
        {
            "id": "a-seed2",
            "title": "Padel tournament this Friday",
            "body": "Doubles tournament from 5 pm on both courts. Sign up at the clubhouse reception. Prizes for the top 3 teams!",
            "priority": "info",
            "author": "Compound Admin",
            "created_at": now - 5 * 3600,
        },
        {
            "id": "a-seed1",
            "title": "Water maintenance Tuesday 10:00-12:00",
            "body": "Water will be off in Phase 1 (buildings A-L) while the main valve is serviced. Please store water in advance.",
            "priority": "important",
            "author": "Compound Admin",
            "created_at": now - 26 * 3600,
        },
    ]

    # Billing ledger: every charge to a unit (positive) or refund (negative), and payments.
    charges, payments = [], []
    month_start = int(datetime(today.year, today.month, 1).timestamp())
    last_month = (date(today.year, today.month, 1) - timedelta(days=1)).replace(day=1)
    last_month_start = int(datetime(last_month.year, last_month.month, 1).timestamp())

    def charge(unit, kind, desc, amount, ts, ref=None):
        charges.append(
            {
                "id": f"c-seed{len(charges)}",
                "unit": unit,
                "kind": kind,
                "description": desc,
                "amount": amount,
                "ts": ts,
                "ref": ref,
            }
        )

    occupied = sorted({u["unit"] for u in users if u.get("unit")})
    for unit in occupied:
        fee = SERVICE_CHARGE["villa" if unit.startswith("V-") else "apartment"]
        charge(unit, "service", f"Service charge · {last_month.strftime('%B %Y')}", fee, last_month_start)
        charge(unit, "service", f"Service charge · {today.strftime('%B %Y')}", fee, month_start)
    for m in memberships:
        plan = next(p for p in PLANS if p["id"] == m["plan"])
        charge(m["unit"], "membership", plan["name"], m["price"], m["start"], m["id"])
    # Last month's statements were settled on the 10th.
    for unit in occupied:
        owed = sum(c["amount"] for c in charges if c["unit"] == unit and c["ts"] < month_start)
        if owed:
            payments.append(
                {
                    "id": f"pay-seed{len(payments)}",
                    "unit": unit,
                    "amount": owed,
                    "ts": min(month_start + 9 * 86400, now - 3600),
                    "by": "Bank transfer",
                    "method": "Bank transfer",
                }
            )
    charge("C-302", "court", "Padel Court 1 · last Thursday 19:00", 300, now - 4 * 86400)

    maintenance = [
        {
            "id": "mt-seed1",
            "unit": "C-302",
            "created_by": "u-omar",
            "created_by_name": "Omar Hassan",
            "category": "plumbing",
            "title": "Kitchen sink is leaking",
            "description": "Water drips from the pipe under the sink.",
            "where": "unit",
            "urgency": "normal",
            "preferred": "Afternoon",
            "status": "assigned",
            "technician": "t-ahmed",
            "visit_at": now + 20 * 3600,
            "fee": None,
            "rating": None,
            "created_at": now - 5 * 3600,
            "history": [
                {"ts": now - 5 * 3600, "status": "open", "note": "Request received", "by": "Omar Hassan"},
                {
                    "ts": now - 4 * 3600,
                    "status": "assigned",
                    "note": "Ahmed Saleh will visit tomorrow afternoon",
                    "by": "Compound Admin",
                },
            ],
        },
        {
            "id": "mt-seed2",
            "unit": "A-101",
            "created_by": "u-mariam",
            "created_by_name": "Mariam Adel",
            "category": "ac",
            "title": "Bedroom AC not cooling",
            "description": "",
            "where": "unit",
            "urgency": "normal",
            "preferred": "Morning",
            "status": "done",
            "technician": "t-hossam",
            "visit_at": now - 3 * 86400,
            "fee": 350,
            "rating": 5,
            "created_at": now - 4 * 86400,
            "history": [
                {"ts": now - 4 * 86400, "status": "open", "note": "Request received", "by": "Mariam Adel"},
                {
                    "ts": now - 3 * 86400,
                    "status": "done",
                    "note": "Gas recharged, filter cleaned",
                    "by": "Compound Admin",
                },
            ],
        },
        {
            "id": "mt-seed3",
            "unit": "E-202",
            "created_by": "u-karim",
            "created_by_name": "Karim Nabil",
            "category": "electrical",
            "title": "Corridor light on floor 2 is out",
            "description": "Outside my door.",
            "where": "common",
            "urgency": "normal",
            "preferred": "Any time",
            "status": "open",
            "technician": None,
            "visit_at": None,
            "fee": None,
            "rating": None,
            "created_at": now - 2 * 3600,
            "history": [{"ts": now - 2 * 3600, "status": "open", "note": "Request received", "by": "Karim Nabil"}],
        },
    ]
    charge("A-101", "maintenance", "Bedroom AC not cooling", 350, now - 3 * 86400, "mt-seed2")

    # Another unit's household reservation, so the lot shows a reserved spot.
    reservations = [
        {
            "id": "r-seed1",
            "unit": "A-101",
            "lot": "P1",
            "spot": "P1-03",
            "user_id": "u-mariam",
            "user_name": "Mariam Adel",
            "pass_id": None,
            "guest_name": "",
            "plate": "",
            "start": now - 1800,
            "end": now + 3 * 3600,
            "status": "reserved",
            "entries": 0,
            "created_at": now - 1800,
        },
    ]
    for s in parking:
        if s["id"] == "P1-03":
            s["occupied"] = False

    return {
        "schema": SCHEMA,
        "charges": charges,
        "payments": payments,
        "maintenance": maintenance,
        "reservations": reservations,
        "settings": {"invite_limit": 5},
        "units": units,
        "users": users,
        "passes": passes,
        "alerts": [],
        "announcements": announcements,
        "notifications": [],
        "energy": {},
        "gate_events": events,
        "deliveries": deliveries,
        "parking": parking,
        "home": home,
        "bookings": bookings,
        "memberships": memberships,
    }

"""Smart Compound demo server.

A small Flask API for the professor demo. It shares state between the laptop
(security/admin) and the phone (resident), and serves the Flutter web build from
../../app/build/web when run locally.

Storage:
  - locally: a JSON file (data.json)
  - on Vercel: an Upstash Redis key when KV_REST_API_URL / KV_REST_API_TOKEN (or the
    UPSTASH_REDIS_REST_* equivalents) are set; otherwise /tmp, which is per-instance and
    resets on cold starts, so add the free Upstash integration for a stable demo.

Run:  python app.py            (listens on 0.0.0.0:5000)
"""
import hashlib
import hmac
import json
import math
import os
import random
import threading
import time
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, abort, g, jsonify, request, send_from_directory
from itsdangerous import BadSignature, URLSafeSerializer

from seed import (ALERT_KINDS, FACILITIES, MAX_UPCOMING_BOOKINGS, MEMBER_COURT_DISCOUNT, PLANS, POWER_W, SCHEMA,
                  TARIFF, TRAFFIC_BASELINE, home_defaults, seed_data)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.environ.get("SC_DATA") or ("/tmp/sc-data.json" if os.environ.get("VERCEL")
                                          else os.path.join(HERE, "data.json"))
REDIS_URL = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
REDIS_TOKEN = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
REDIS_KEY = "smart-compound:db"
RELOAD_EVERY = 4            # seconds; serverless instances re-read shared state this often for reads
WEB_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "app", "build", "web"))

SECRET = os.environ.get("SC_SECRET", "demo-secret-change-me")
QR_KEY = hashlib.sha256((SECRET + ":qr").encode()).digest()
MEMBER_QR_TTL = 45          # seconds; the app refreshes the personal QR every 30 s
RIDE_HOURS_DEFAULT = 1
VISITOR_HOURS_DEFAULT = 24

app = Flask(__name__, static_folder=None)
auth = URLSafeSerializer(SECRET, salt="auth")
lock = threading.RLock()


# --------------------------------------------------------------------------- store

def redis(*command):
    """One Upstash REST call, e.g. redis("GET", key)."""
    req = urllib.request.Request(REDIS_URL, data=json.dumps(command).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {REDIS_TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as res:
        return json.loads(res.read())["result"]


def load():
    if REDIS_URL:
        raw = redis("GET", REDIS_KEY)
        data = json.loads(raw) if raw else None
    else:
        data = None
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, encoding="utf8") as f:
                data = json.load(f)
    if not data or data.get("schema") != SCHEMA:
        data = seed_data()
        save(data)
    # Older data predates some devices; fill in any missing ones.
    for state in data["home"].values():
        for k, v in home_defaults().items():
            state.setdefault(k, v)
    return data


def save(data):
    if REDIS_URL:
        redis("SET", REDIS_KEY, json.dumps(data, separators=(",", ":")))
        return
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, DATA_FILE)


DB = load()
_loaded_at = time.time()


@app.before_request
def refresh_shared_state():
    """On Vercel several instances may serve requests; pick up writes made by the others.
    Writes always reload first, reads at most every RELOAD_EVERY seconds."""
    global DB, _loaded_at
    if not REDIS_URL or request.method == "OPTIONS":
        return
    if request.method != "GET" or time.time() - _loaded_at > RELOAD_EVERY:
        with lock:
            DB = load()
            _loaded_at = time.time()


def now():
    return int(time.time())


def commit():
    save(DB)


def user_by_id(uid):
    return next((u for u in DB["users"] if u["id"] == uid), None)


def public_user(u):
    return {k: v for k, v in u.items() if k != "password"}


def pass_status(p):
    if p["status"] in ("revoked", "used"):
        return p["status"]
    if now() > p["valid_to"]:
        return "expired"
    return "active"


def public_pass(p):
    return {**p, "status": pass_status(p)}


def active_visitor_count(unit):
    return sum(1 for p in DB["passes"]
               if p["unit"] == unit and p["type"] == "visitor" and pass_status(p) == "active")


def log_gate(decision, reason, subject="", unit="", kind="qr", **refs):
    """refs: pass_id / delivery_id / user_id, so the live 3D map can animate the right car or person."""
    ev = {"id": uuid.uuid4().hex[:8], "ts": time.time(), "kind": kind, "decision": decision,
          "reason": reason, "subject": subject, "unit": unit, **refs}
    DB["gate_events"].insert(0, ev)
    del DB["gate_events"][200:]
    return ev


# --------------------------------------------------------------------------- QR tokens
# Format: SC1.<type>.<id>.<exp>.<sig>   type: m = household member, p = pass
# Short on purpose so the QR stays low-density and scans easily from a phone screen.

def qr_sign(kind, ident, exp):
    body = f"SC1.{kind}.{ident}.{exp}"
    sig = hmac.new(QR_KEY, body.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{body}.{sig}"


def qr_verify(token):
    parts = (token or "").strip().split(".")
    if len(parts) != 5 or parts[0] != "SC1":
        return None
    body = ".".join(parts[:4])
    sig = hmac.new(QR_KEY, body.encode(), hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(sig, parts[4]):
        return None
    return {"kind": parts[1], "id": parts[2], "exp": int(parts[3])}


# --------------------------------------------------------------------------- auth

def require(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            header = request.headers.get("Authorization", "")
            token = header[7:] if header.startswith("Bearer ") else header
            try:
                uid = auth.loads(token)
            except BadSignature:
                return jsonify(error="Not signed in"), 401
            user = user_by_id(uid)
            if not user or not user.get("active", True):
                return jsonify(error="Not signed in"), 401
            if roles and user["role"] not in roles:
                return jsonify(error="Not allowed for your role"), 403
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco


RESIDENT_ROLES = ("owner", "member")


@app.after_request
def cors(resp):
    # The Flutter dev server runs on another port during development.
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return resp


@app.route("/api/<path:_>", methods=["OPTIONS"])
def preflight(_):
    return "", 204


@app.post("/api/login")
def login():
    body = request.get_json(force=True)
    email = (body.get("email") or "").strip().lower()
    user = next((u for u in DB["users"] if u.get("email", "").lower() == email), None)
    if not user or user.get("password") != body.get("password") or not user.get("active", True):
        return jsonify(error="Invalid email or password"), 401
    return jsonify(token=auth.dumps(user["id"]), user=public_user(user))


@app.get("/api/demo/accounts")
def demo_accounts():
    """Quick-switch accounts for the demo login screen."""
    picks = [u for u in DB["users"] if u.get("demo")]
    return jsonify([{"email": u["email"], "name": u["name"], "role": u["role"],
                     "unit": u.get("unit"), "password": u["password"]} for u in picks])


@app.post("/api/demo/reset")
def demo_reset():
    global DB
    with lock:
        DB = seed_data()
        commit()
    return jsonify(ok=True)


@app.get("/api/health")
def health():
    # "ephemeral" = Vercel without Upstash: every instance keeps its own copy of the data,
    # so changes can appear and disappear between requests.
    storage = "redis" if REDIS_URL else ("ephemeral" if DATA_FILE.startswith("/tmp") else "file")
    return jsonify(ok=True, storage=storage)


@app.get("/api/me")
@require()
def me():
    return jsonify(public_user(g.user))


# --------------------------------------------------------------------------- household

@app.get("/api/unit")
@require(*RESIDENT_ROLES)
def unit_info():
    code = g.user["unit"]
    unit = DB["units"][code]
    members = [public_user(u) for u in DB["users"] if u.get("unit") == code and u.get("active", True)]
    return jsonify(code=code, **unit, members=members,
                   invite_limit=DB["settings"]["invite_limit"],
                   active_invites=active_visitor_count(code))


@app.post("/api/unit/members")
@require("owner")
def add_member():
    body = request.get_json(force=True)
    name = (body.get("name") or "").strip()
    relation = body.get("relation") or "family"
    if not name:
        return jsonify(error="Name is required"), 400
    member = {"id": uuid.uuid4().hex[:8], "name": name, "role": "member", "relation": relation,
              "unit": g.user["unit"], "phone": body.get("phone", ""), "active": True,
              "email": body.get("email", ""), "password": body.get("password", "")}
    with lock:
        DB["users"].append(member)
        commit()
    return jsonify(public_user(member)), 201


@app.delete("/api/unit/members/<uid>")
@require("owner")
def remove_member(uid):
    with lock:
        m = user_by_id(uid)
        if not m or m.get("unit") != g.user["unit"] or m["role"] != "member":
            return jsonify(error="Member not found"), 404
        m["active"] = False   # keep for the gate log; their QR stops working immediately
        commit()
    return jsonify(ok=True)


@app.get("/api/qr/member/<uid>")
@require(*RESIDENT_ROLES)
def member_qr(uid):
    target = user_by_id(uid)
    if not target or target.get("unit") != g.user["unit"]:
        return jsonify(error="Not in your unit"), 404
    if g.user["role"] != "owner" and uid != g.user["id"]:
        return jsonify(error="Only the owner can view other members' QR codes"), 403
    exp = now() + MEMBER_QR_TTL
    return jsonify(token=qr_sign("m", uid, exp), expires_at=exp)


# --------------------------------------------------------------------------- passes

@app.get("/api/passes")
@require(*RESIDENT_ROLES)
def list_passes():
    mine = [public_pass(p) for p in DB["passes"] if p["unit"] == g.user["unit"]]
    mine.sort(key=lambda p: p["created_at"], reverse=True)
    return jsonify(mine)


@app.post("/api/passes")
@require(*RESIDENT_ROLES)
def create_pass():
    body = request.get_json(force=True)
    kind = body.get("type")
    unit = g.user["unit"]
    if kind not in ("visitor", "ride"):
        return jsonify(error="type must be visitor or ride"), 400
    if kind == "visitor" and g.user["role"] != "owner":
        return jsonify(error="Only the unit owner can invite visitors"), 403
    name = (body.get("name") or "").strip()
    if kind == "visitor" and not name:
        return jsonify(error="Visitor name is required"), 400
    if kind == "ride" and body.get("company") not in ("Uber", "Careem"):
        return jsonify(error="company must be Uber or Careem"), 400

    with lock:
        limit = DB["settings"]["invite_limit"]
        if kind == "visitor" and active_visitor_count(unit) >= limit:
            return jsonify(error=f"Invite limit reached: {limit} active visitor passes per unit. "
                                 "Revoke one or wait for it to expire."), 409
        hours = float(body.get("hours") or (VISITOR_HOURS_DEFAULT if kind == "visitor" else RIDE_HOURS_DEFAULT))
        hours = max(0.25, min(hours, 72 if kind == "visitor" else 3))
        start = now()
        p = {"id": uuid.uuid4().hex[:8], "type": kind, "unit": unit, "created_by": g.user["id"],
             "created_by_name": g.user["name"], "name": name or f"{body.get('company')} driver",
             "plate": (body.get("plate") or "").strip(), "company": body.get("company", ""),
             "phone": body.get("phone", ""), "valid_from": start, "valid_to": int(start + hours * 3600),
             "single_use": kind == "ride", "status": "active", "entries": 0, "created_at": start}
        DB["passes"].append(p)
        commit()
    return jsonify(public_pass(p)), 201


@app.delete("/api/passes/<pid>")
@require(*RESIDENT_ROLES)
def revoke_pass(pid):
    with lock:
        p = next((p for p in DB["passes"] if p["id"] == pid and p["unit"] == g.user["unit"]), None)
        if not p:
            return jsonify(error="Pass not found"), 404
        if p["type"] == "visitor" and g.user["role"] != "owner":
            return jsonify(error="Only the unit owner can revoke visitor passes"), 403
        p["status"] = "revoked"
        commit()
    return jsonify(public_pass(p))


@app.get("/api/passes/<pid>/qr")
@require(*RESIDENT_ROLES)
def pass_qr(pid):
    p = next((p for p in DB["passes"] if p["id"] == pid and p["unit"] == g.user["unit"]), None)
    if not p:
        return jsonify(error="Pass not found"), 404
    return jsonify(token=qr_sign("p", pid, p["valid_to"]), expires_at=p["valid_to"])


# --------------------------------------------------------------------------- gate

@app.post("/api/gate/scan")
@require("security", "admin")
def gate_scan():
    body = request.get_json(force=True)
    token = body.get("token", "")
    with lock:
        result = _clubhouse_checkin(token) if body.get("location") == "clubhouse" else _decide(token)
        commit()
    return jsonify(result)


def _clubhouse_checkin(token):
    """The same personal QR that opens the gate also checks members into the gym/clubhouse."""
    data = qr_verify(token)
    if not data:
        return log_gate("denied", "Invalid or tampered QR code", kind="club")
    if now() > data["exp"]:
        return log_gate("denied", "QR code expired", kind="club")
    if data["kind"] != "m":
        return log_gate("denied", "Visitor passes don't include clubhouse access", kind="club")
    u = user_by_id(data["id"])
    if not u or not u.get("active", True):
        return log_gate("denied", "Resident access removed", kind="club")
    m = membership_for(u)
    if not m:
        return log_gate("denied", "No active clubhouse membership", u["name"], u["unit"], kind="club", user_id=u["id"])
    plan = plan_by_id(m["plan"])
    until = datetime.fromtimestamp(m["end"]).strftime("%d %b")
    return log_gate("granted", f"{plan['name']} · until {until}", u["name"], u["unit"], kind="club", user_id=u["id"])


def _decide(token):
    data = qr_verify(token)
    if not data:
        return log_gate("denied", "Invalid or tampered QR code")
    if now() > data["exp"]:
        return log_gate("denied", "QR code expired")

    if data["kind"] == "m":
        u = user_by_id(data["id"])
        if not u or not u.get("active", True):
            return log_gate("denied", "Resident access removed")
        label = "Owner" if u["role"] == "owner" else (u.get("relation") or "member").capitalize()
        return log_gate("granted", f"{label} of {u['unit']}", u["name"], u["unit"], user_id=u["id"])

    if data["kind"] == "p":
        p = next((p for p in DB["passes"] if p["id"] == data["id"]), None)
        if not p:
            return log_gate("denied", "Unknown pass")
        status = pass_status(p)
        subject = p["name"] + (f" (⁨{p['plate']}⁩)" if p["plate"] else "")
        if status == "revoked":
            return log_gate("denied", "Pass revoked by resident", subject, p["unit"], pass_id=p["id"])
        if status == "used":
            return log_gate("denied", "Single-use pass already used", subject, p["unit"], pass_id=p["id"])
        if status == "expired":
            return log_gate("denied", "Pass expired", subject, p["unit"], pass_id=p["id"])
        p["entries"] += 1
        if p["single_use"]:
            p["status"] = "used"
        what = f"{p['company']} ride" if p["type"] == "ride" else "Visitor"
        notify(p["unit"], "arrival",
               f"Your {p['company']} driver is at the gate" if p["type"] == "ride" else f"{p['name']} just arrived",
               "Entered through the main gate" + (f" · {p['plate']}" if p["plate"] else ""))
        return log_gate("granted", f"{what} for {p['unit']}", subject, p["unit"], pass_id=p["id"])

    return log_gate("denied", "Unknown QR type")


@app.get("/api/gate/events")
@require("security", "admin")
def gate_events():
    return jsonify(DB["gate_events"][:50])


def gate_queue(viewer):
    """Who is waiting outside the gate right now: visitor/ride passes that haven't entered yet
    and couriers waiting for the resident's answer. Oldest first, at most 6."""
    t = now()
    staff = viewer["role"] in ("security", "admin")
    own = viewer.get("unit")
    items = []
    for p in DB["passes"]:
        if pass_status(p) != "active" or p["valid_from"] > t or p["entries"] > 0:
            continue
        items.append({"id": f"p:{p['id']}", "kind": p["type"], "unit": p["unit"], "company": p["company"],
                      "plate": p["plate"] if staff or p["unit"] == own else "",
                      "name": p["name"] if staff or p["unit"] == own else "", "since": p["created_at"]})
    for d in DB["deliveries"]:
        if d["status"] == "pending":
            items.append({"id": f"d:{d['id']}", "kind": "delivery", "unit": d["unit"], "company": d["company"],
                          "plate": "", "name": d["courier"] if staff or d["unit"] == own else "", "since": d["created_at"]})
    return sorted(items, key=lambda i: i["since"])[:6]


@app.get("/api/gate/live")
@require()
def gate_live():
    """Feed for the live 3D map: the queue outside the gate and gate events since `since`.
    Residents get no names except for their own unit's visitors."""
    since = request.args.get("since", type=float)
    staff = g.user["role"] in ("security", "admin")
    events = []
    if since is not None:
        for e in DB["gate_events"]:
            if e["ts"] <= since:
                break
            events.append({k: e.get(k) for k in ("id", "ts", "kind", "decision", "unit", "pass_id", "delivery_id", "user_id")}
                          | ({"subject": e["subject"]} if staff else {}))
    return jsonify(now=time.time(), queue=gate_queue(g.user), events=list(reversed(events)))


@app.get("/api/gate/pass/<pid>")
@require("security", "admin")
def gate_pass(pid):
    """Details and QR for a car waiting at the gate (tapped in the 3D view)."""
    p = next((p for p in DB["passes"] if p["id"] == pid), None)
    if not p:
        return jsonify(error="Pass not found"), 404
    return jsonify(public_pass(p) | {"token": qr_sign("p", pid, p["valid_to"])})


@app.post("/api/gate/open")
@require("security", "admin")
def gate_manual():
    reason = request.get_json(force=True).get("reason") or "Manual open"
    with lock:
        ev = log_gate("granted", reason, g.user["name"], kind="manual")
        commit()
    return jsonify(ev)


# --------------------------------------------------------------------------- deliveries

@app.post("/api/deliveries")
@require("security", "admin")
def delivery_arrived():
    body = request.get_json(force=True)
    unit = (body.get("unit") or "").strip().upper()
    if unit not in DB["units"]:
        return jsonify(error=f"Unit {unit} does not exist"), 400
    d = {"id": uuid.uuid4().hex[:8], "unit": unit, "company": body.get("company") or "Delivery",
         "courier": body.get("courier") or "", "note": body.get("note") or "",
         "status": "pending", "created_at": now(), "decided_at": None, "decided_by": None}
    with lock:
        DB["deliveries"].insert(0, d)
        commit()
    return jsonify(d), 201


@app.get("/api/deliveries")
@require()
def list_deliveries():
    if g.user["role"] in RESIDENT_ROLES:
        items = [d for d in DB["deliveries"] if d["unit"] == g.user["unit"]]
    else:
        items = DB["deliveries"]
    return jsonify(items[:50])


@app.post("/api/deliveries/<did>/respond")
@require(*RESIDENT_ROLES)
def delivery_respond(did):
    approve = bool(request.get_json(force=True).get("approve"))
    with lock:
        d = next((d for d in DB["deliveries"] if d["id"] == did and d["unit"] == g.user["unit"]), None)
        if not d:
            return jsonify(error="Delivery not found"), 404
        if d["status"] != "pending":
            return jsonify(error=f"Already {d['status']}"), 409
        d["status"] = "approved" if approve else "rejected"
        d["decided_at"] = now()
        d["decided_by"] = g.user["name"]
        subject = f"{d['company']} courier" + (f" {d['courier']}" if d["courier"] else "")
        log_gate("granted" if approve else "denied",
                 f"Delivery {'approved' if approve else 'rejected'} by {g.user['name']}",
                 subject, d["unit"], kind="delivery", delivery_id=d["id"])
        commit()
    return jsonify(d)


# --------------------------------------------------------------------------- unit control

@app.get("/api/home")
@require(*RESIDENT_ROLES)
def home_state():
    return jsonify(DB["home"][g.user["unit"]])


@app.post("/api/home")
@require(*RESIDENT_ROLES)
def home_set():
    body = request.get_json(force=True)
    with lock:
        state = DB["home"][g.user["unit"]]
        settle_energy(g.user["unit"])
        for k, v in body.items():
            if k not in state:
                return jsonify(error=f"Unknown device {k}"), 400
            if k == "ac_temp":
                v = max(16, min(30, int(v)))
            elif not isinstance(v, bool):
                return jsonify(error=f"{k} must be true/false"), 400
            state[k] = v
        DB["energy"][g.user["unit"]]["watts"] = unit_power(state)["total"]
        commit()
    return jsonify(state)


# --------------------------------------------------------------------------- live mock telemetry

@app.get("/api/parking")
@require()
def parking():
    with lock:
        for s in DB["parking"]:
            if random.random() < 0.04:
                s["occupied"] = not s["occupied"]
                s["updated_at"] = now()
    free = sum(1 for s in DB["parking"] if not s["occupied"])
    return jsonify(spots=DB["parking"], free=free, total=len(DB["parking"]))


@app.get("/api/env")
@require()
def env():
    t = time.time()
    day = math.sin(t / 3600 * math.pi / 12)
    return jsonify(
        ts=now(),
        temp_c=round(27 + 4 * day + random.uniform(-0.3, 0.3), 1),
        humidity=round(48 - 8 * day + random.uniform(-1, 1)),
        aqi=round(42 + 10 * math.sin(t / 300) + random.uniform(-3, 3)),
        gas_ppm=round(180 + 25 * math.sin(t / 420) + random.uniform(-8, 8)),
    )


# --------------------------------------------------------------------------- facilities & bookings

def facility_by_id(fid):
    return next((f for f in FACILITIES if f["id"] == fid), None)


def plan_by_id(pid):
    return next((p for p in PLANS if p["id"] == pid), None)


def membership_status(m):
    return "active" if now() <= m["end"] else "ended"


def is_family(user):
    """Family plans cover the owner and family members, not household staff (drivers, nannies...)."""
    return user.get("relation") in ("owner", "family")


def membership_for(user):
    """Active membership covering this person (family plans cover the whole unit)."""
    for m in DB["memberships"]:
        if m["unit"] != user.get("unit") or membership_status(m) != "active":
            continue
        if user["id"] in m["member_ids"] or (plan_by_id(m["plan"])["scope"] == "family" and is_family(user)):
            return m
    return None


def slot_start(day, hour):
    return int(datetime.fromisoformat(day).replace(hour=hour).timestamp())


def booking_upcoming(b):
    return b["status"] == "booked" and slot_start(b["date"], b["hour"]) + 3600 > now()


def court_price(fac, user):
    return round(fac["price"] * (1 - MEMBER_COURT_DISCOUNT)) if membership_for(user) else fac["price"]


@app.get("/api/facilities")
@require()
def list_facilities():
    member = g.user["role"] in RESIDENT_ROLES and membership_for(g.user) is not None
    return jsonify([{**f, "member_price": round(f["price"] * (1 - MEMBER_COURT_DISCOUNT)), "is_member": member}
                    for f in FACILITIES])


@app.get("/api/facilities/<fid>/slots")
@require()
def facility_slots(fid):
    fac = facility_by_id(fid)
    if not fac:
        return jsonify(error="Unknown facility"), 404
    day = request.args.get("date") or date.today().isoformat()
    taken = {b["hour"]: b for b in DB["bookings"]
             if b["facility"] == fid and b["date"] == day and b["status"] == "booked"}
    slots = []
    for hour in range(fac["open"], fac["close"]):
        b = taken.get(hour)
        if b and b["unit"] == g.user.get("unit"):
            status = "mine"
        elif b:
            status = "booked"
        elif slot_start(day, hour) <= now():
            status = "past"
        else:
            status = "free"
        slots.append({"hour": hour, "status": status, "booking_id": b["id"] if status == "mine" else None})
    return jsonify(date=day, facility=fac, slots=slots)


@app.get("/api/bookings")
@require()
def list_bookings():
    if g.user["role"] in RESIDENT_ROLES:
        items = [b for b in DB["bookings"] if b["unit"] == g.user["unit"] and b["status"] == "booked"]
    else:
        day = request.args.get("date") or date.today().isoformat()
        items = [b for b in DB["bookings"] if b["date"] == day and b["status"] == "booked"]
    items = sorted(items, key=lambda b: (b["date"], b["hour"]))
    out = []
    for b in items:
        fac = facility_by_id(b["facility"])
        out.append({**b, "facility_name": fac["name"], "facility_type": fac["type"], "upcoming": booking_upcoming(b)})
    return jsonify(out)


@app.post("/api/bookings")
@require(*RESIDENT_ROLES)
def create_booking():
    body = request.get_json(force=True)
    fac = facility_by_id(body.get("facility"))
    if not fac:
        return jsonify(error="Unknown facility"), 400
    day = body.get("date") or ""
    try:
        hour = int(body.get("hour", -1))
        d = date.fromisoformat(day)
    except (TypeError, ValueError):
        return jsonify(error="date must be YYYY-MM-DD and hour a number"), 400
    if not fac["open"] <= hour < fac["close"]:
        return jsonify(error=f"{fac['name']} is open {fac['open']}:00-{fac['close']}:00"), 400
    if d > date.today() + timedelta(days=7):
        return jsonify(error="Bookings open 7 days in advance"), 400
    if slot_start(day, hour) <= now():
        return jsonify(error="That time has already started"), 400
    with lock:
        if any(b["facility"] == fac["id"] and b["date"] == day and b["hour"] == hour and b["status"] == "booked"
               for b in DB["bookings"]):
            return jsonify(error="Sorry, someone just booked that slot"), 409
        mine = [b for b in DB["bookings"] if b["unit"] == g.user["unit"] and booking_upcoming(b)]
        if len(mine) >= MAX_UPCOMING_BOOKINGS:
            return jsonify(error=f"Each unit can hold {MAX_UPCOMING_BOOKINGS} upcoming bookings. "
                                 "Cancel one or play one first."), 409
        b = {"id": uuid.uuid4().hex[:8], "facility": fac["id"], "unit": g.user["unit"], "user_id": g.user["id"],
             "user_name": g.user["name"], "date": day, "hour": hour, "price": court_price(fac, g.user),
             "status": "booked", "created_at": now()}
        DB["bookings"].append(b)
        commit()
    return jsonify({**b, "facility_name": fac["name"], "facility_type": fac["type"], "upcoming": True}), 201


@app.delete("/api/bookings/<bid>")
@require(*RESIDENT_ROLES)
def cancel_booking(bid):
    with lock:
        b = next((b for b in DB["bookings"] if b["id"] == bid and b["unit"] == g.user["unit"]), None)
        if not b or b["status"] != "booked":
            return jsonify(error="Booking not found"), 404
        if slot_start(b["date"], b["hour"]) <= now():
            return jsonify(error="This booking has already started"), 409
        b["status"] = "cancelled"
        commit()
    return jsonify(ok=True)


# --------------------------------------------------------------------------- memberships

def public_membership(m):
    plan = plan_by_id(m["plan"])
    covered = [public_user(u) for u in DB["users"] if u.get("unit") == m["unit"] and u.get("active", True)
               and (u["id"] in m["member_ids"] or (plan["scope"] == "family" and is_family(u)))]
    return {**m, "status": membership_status(m), "plan_info": plan, "covered": covered}


@app.get("/api/memberships/plans")
@require()
def membership_plans():
    return jsonify(PLANS)


@app.get("/api/memberships")
@require(*RESIDENT_ROLES)
def my_memberships():
    items = [public_membership(m) for m in DB["memberships"] if m["unit"] == g.user["unit"]]
    items.sort(key=lambda m: (m["status"] != "active", -m["created_at"]))
    mine = membership_for(g.user)
    return jsonify(memberships=items, my_membership=public_membership(mine) if mine else None)


@app.post("/api/memberships")
@require("owner")
def subscribe():
    body = request.get_json(force=True)
    plan = plan_by_id(body.get("plan"))
    if not plan:
        return jsonify(error="Unknown plan"), 400
    unit = g.user["unit"]
    with lock:
        if plan["scope"] == "individual":
            member = user_by_id(body.get("member_id") or g.user["id"])
            if not member or member.get("unit") != unit or not member.get("active", True):
                return jsonify(error="Choose someone registered to your unit"), 400
            if membership_for(member):
                return jsonify(error=f"{member['name']} is already covered by an active membership"), 409
            member_ids = [member["id"]]
        else:
            if any(m["unit"] == unit and membership_status(m) == "active"
                   and plan_by_id(m["plan"])["scope"] == "family" for m in DB["memberships"]):
                return jsonify(error="Your household already has a family membership"), 409
            member_ids = []
        start = now()
        m = {"id": uuid.uuid4().hex[:8], "unit": unit, "plan": plan["id"], "member_ids": member_ids,
             "start": start, "end": start + plan["months"] * 30 * 86400, "auto_renew": True,
             "price": plan["price"], "status": "active", "created_at": start}
        DB["memberships"].append(m)
        commit()
    return jsonify(public_membership(m)), 201


@app.post("/api/memberships/<mid>/autorenew")
@require("owner")
def membership_autorenew(mid):
    on = bool(request.get_json(force=True).get("on"))
    with lock:
        m = next((m for m in DB["memberships"] if m["id"] == mid and m["unit"] == g.user["unit"]), None)
        if not m:
            return jsonify(error="Membership not found"), 404
        m["auto_renew"] = on   # off = runs until its end date, then stops
        commit()
    return jsonify(public_membership(m))


# --------------------------------------------------------------------------- notifications & announcements

def notify(unit, kind, title, body):
    DB["notifications"].append({"id": uuid.uuid4().hex[:8], "unit": unit, "kind": kind, "title": title,
                                "body": body, "ts": time.time()})
    del DB["notifications"][:-200]


@app.get("/api/notifications")
@require(*RESIDENT_ROLES)
def notifications():
    """New arrivals for my unit and new announcements since `since` (server time).
    The first call (no `since`) returns nothing but the server's clock, so old items aren't replayed."""
    since = request.args.get("since", type=float)
    now_ts = time.time()
    if since is None:
        return jsonify(now=now_ts, items=[])
    items = [n for n in DB["notifications"] if n["unit"] == g.user["unit"] and n["ts"] > since]
    items += [{"id": a["id"], "kind": "announcement", "title": a["title"], "body": a["body"], "ts": a["created_at"]}
              for a in DB["announcements"] if a["created_at"] > since]
    return jsonify(now=now_ts, items=sorted(items, key=lambda n: n["ts"]))


@app.get("/api/announcements")
@require()
def list_announcements():
    return jsonify(sorted(DB["announcements"], key=lambda a: -a["created_at"])[:20])


@app.post("/api/admin/announcements")
@require("admin")
def post_announcement():
    body = request.get_json(force=True)
    title = (body.get("title") or "").strip()
    if not title:
        return jsonify(error="A title is required"), 400
    a = {"id": uuid.uuid4().hex[:8], "title": title, "body": (body.get("body") or "").strip(),
         "priority": "important" if body.get("priority") == "important" else "info",
         "author": g.user["name"], "created_at": time.time()}
    with lock:
        DB["announcements"].append(a)
        commit()
    return jsonify(a), 201


@app.delete("/api/admin/announcements/<aid>")
@require("admin")
def delete_announcement(aid):
    with lock:
        DB["announcements"] = [a for a in DB["announcements"] if a["id"] != aid]
        commit()
    return jsonify(ok=True)


# --------------------------------------------------------------------------- emergency alerts

def alert_residents(a):
    """Residents living in the alert's building (villas count as building V)."""
    return [u for u in DB["users"] if u["role"] in RESIDENT_ROLES and u.get("active", True)
            and DB["units"].get(u.get("unit"), {}).get("building") == a["building"]]


def public_alert(a, viewer=None):
    affected = alert_residents(a)
    out = {**a, "label": ALERT_KINDS[a["kind"]]["label"], "advice": ALERT_KINDS[a["kind"]]["advice"],
           "affected": len(affected), "safe_count": sum(1 for u in affected if u["id"] in a["safe"])}
    if viewer is not None:
        out["me_safe"] = viewer["id"] in a["safe"]
    if viewer is None or viewer["role"] in ("admin", "security"):
        out["residents"] = [{"name": u["name"], "unit": u["unit"], "safe": u["id"] in a["safe"]} for u in affected]
    return out


@app.get("/api/alerts/active")
@require()
def active_alerts():
    items = [a for a in DB["alerts"] if a["active"]]
    if g.user["role"] in RESIDENT_ROLES:
        mine = DB["units"].get(g.user["unit"], {}).get("building")
        items = [a for a in items if a["building"] == mine]
    return jsonify([public_alert(a, g.user) for a in items])


@app.post("/api/alerts/<aid>/safe")
@require(*RESIDENT_ROLES)
def mark_safe(aid):
    with lock:
        a = next((a for a in DB["alerts"] if a["id"] == aid and a["active"]), None)
        if not a:
            return jsonify(error="This alert has ended"), 404
        if g.user["id"] not in a["safe"]:
            a["safe"].append(g.user["id"])
        commit()
    return jsonify(public_alert(a, g.user))


@app.get("/api/admin/alerts")
@require("admin", "security")
def admin_alerts():
    return jsonify([public_alert(a) for a in sorted(DB["alerts"], key=lambda a: -a["created_at"])[:20]])


@app.post("/api/admin/alerts")
@require("admin")
def raise_alert():
    body = request.get_json(force=True)
    kind, building = body.get("kind"), (body.get("building") or "").upper()
    if kind not in ALERT_KINDS:
        return jsonify(error="Unknown alert type"), 400
    if not any(u["building"] == building for u in DB["units"].values()):
        return jsonify(error=f"Building {building} doesn't exist"), 400
    with lock:
        if any(a["active"] and a["building"] == building for a in DB["alerts"]):
            return jsonify(error=f"Building {building} already has an active alert"), 409
        a = {"id": uuid.uuid4().hex[:8], "kind": kind, "building": building, "active": True, "safe": [],
             "source": body.get("source") or "Manual trigger (admin)", "created_by": g.user["name"],
             "created_at": time.time(), "resolved_at": None}
        DB["alerts"].append(a)
        commit()
    return jsonify(public_alert(a)), 201


@app.post("/api/admin/alerts/<aid>/resolve")
@require("admin")
def resolve_alert(aid):
    with lock:
        a = next((a for a in DB["alerts"] if a["id"] == aid), None)
        if not a:
            return jsonify(error="Alert not found"), 404
        a["active"] = False
        a["resolved_at"] = time.time()
        commit()
    return jsonify(public_alert(a))


# --------------------------------------------------------------------------- energy (simulated meter)

def unit_power(state):
    lights = sum(1 for k, v in state.items() if k.startswith("light_") and v) * POWER_W["light"]
    ac = POWER_W["ac_on"] if state.get("ac_on") else 0
    tv = POWER_W["tv_on"] if state.get("tv_on") else 0
    return {"base": POWER_W["base"], "lights": lights, "ac": ac, "tv": tv,
            "total": POWER_W["base"] + lights + ac + tv}


def morning_kwh(now_dt):
    """Usage so far today before anything was tracked: a light overnight + morning profile."""
    h = now_dt.hour + now_dt.minute / 60
    return round(0.22 * h + (0.9 if h > 7 else 0), 3)


def energy_now(unit):
    """kWh used today, from the last settled reading plus the current draw since then. Reads don't write."""
    today = date.today().isoformat()
    e = DB["energy"].get(unit)
    t = time.time()
    if not e or e["day"] != today:
        return morning_kwh(datetime.now()), unit_power(DB["home"][unit])["total"]
    return e["kwh"] + e["watts"] * (t - e["ts"]) / 3.6e6, e["watts"]


def settle_energy(unit):
    kwh, watts = energy_now(unit)
    DB["energy"][unit] = {"day": date.today().isoformat(), "kwh": kwh, "ts": time.time(), "watts": watts}


def tariff_cost(kwh):
    cost, left = 0.0, kwh
    for size, price in TARIFF:
        take = min(left, size)
        cost += take * price
        left -= take
        if left <= 0:
            break
    return cost


@app.get("/api/energy")
@require(*RESIDENT_ROLES)
def energy():
    unit = g.user["unit"]
    kwh_today, _ = energy_now(unit)
    power = unit_power(DB["home"][unit])
    history = []
    for back in range(6, 0, -1):
        d = date.today() - timedelta(days=back)
        rng = random.Random(f"{unit}:{d.isoformat()}")
        history.append({"date": d.isoformat(), "kwh": round(8 + rng.random() * 7 + (5 if rng.random() < 0.35 else 0), 2)})
    history.append({"date": date.today().isoformat(), "kwh": round(kwh_today, 2)})
    month_kwh = round(sum(h["kwh"] for h in history[:-1]) / 6 * 30)
    month_cost = tariff_cost(month_kwh)
    rate = month_cost / month_kwh if month_kwh else 0
    return jsonify(power_w=power, kwh_today=round(kwh_today, 3), cost_today=round(kwh_today * rate, 2),
                   history=history, month_kwh=month_kwh, month_cost=round(month_cost),
                   note="Estimate using Egyptian residential tiers")


# --------------------------------------------------------------------------- admin

@app.get("/api/admin/analytics")
@require("admin")
def admin_analytics():
    now_dt = datetime.now()
    midnight = datetime.combine(date.today(), datetime.min.time()).timestamp()
    real = [0] * 24
    for e in DB["gate_events"]:
        if e["ts"] >= midnight and e["decision"] == "granted" and e["kind"] != "club":
            real[datetime.fromtimestamp(e["ts"]).hour] += 1
    entries = [{"hour": h, "typical": TRAFFIC_BASELINE[h], "today": real[h]} for h in range(now_dt.hour + 1)]
    days = []
    for i in range(7):
        d = (date.today() + timedelta(days=i)).isoformat()
        counts = {f["id"]: sum(1 for b in DB["bookings"] if b["date"] == d and b["facility"] == f["id"] and b["status"] == "booked")
                  for f in FACILITIES}
        days.append({"date": d, **counts})
    plans = []
    for plan in PLANS:
        active = [m for m in DB["memberships"] if m["plan"] == plan["id"] and membership_status(m) == "active"]
        plans.append({"name": plan["name"], "count": len(active), "revenue": sum(m["price"] for m in active)})
    residents = [u for u in DB["users"] if u["role"] in RESIDENT_ROLES and u.get("active", True)]
    return jsonify(entries_by_hour=entries, bookings_next_7=days, facilities=[{"id": f["id"], "name": f["name"]} for f in FACILITIES],
                   memberships_by_plan=plans, occupied_units=len({u["unit"] for u in residents}), units=len(DB["units"]))


@app.get("/api/admin/facilities")
@require("admin")
def admin_facilities():
    day = request.args.get("date") or date.today().isoformat()
    month_ago = now() - 30 * 86400
    schedule = []
    for fac in FACILITIES:
        booked = sorted((b for b in DB["bookings"] if b["facility"] == fac["id"] and b["date"] == day
                         and b["status"] == "booked"), key=lambda b: b["hour"])
        schedule.append({"facility": fac, "bookings": booked,
                         "utilisation": round(len(booked) / (fac["close"] - fac["open"]) * 100)})
    active = [m for m in DB["memberships"] if membership_status(m) == "active"]
    return jsonify(
        date=day, schedule=schedule,
        active_memberships=len(active),
        family_memberships=sum(1 for m in active if plan_by_id(m["plan"])["scope"] == "family"),
        membership_revenue_30d=sum(m["price"] for m in DB["memberships"] if m["created_at"] >= month_ago),
        court_revenue_today=sum(b["price"] for s in schedule for b in s["bookings"]),
        memberships=[public_membership(m) for m in sorted(active, key=lambda m: -m["created_at"])],
    )



@app.get("/api/admin/overview")
@require("admin")
def admin_overview():
    residents = [u for u in DB["users"] if u["role"] in RESIDENT_ROLES and u.get("active", True)]
    active = [p for p in DB["passes"] if pass_status(p) == "active"]
    today = now() - 86400
    return jsonify(units=len(DB["units"]), occupied_units=len({u["unit"] for u in residents}),
                   residents=len(residents), active_passes=len(active),
                   entries_24h=sum(1 for e in DB["gate_events"] if e["ts"] > today and e["decision"] == "granted"),
                   denied_24h=sum(1 for e in DB["gate_events"] if e["ts"] > today and e["decision"] == "denied"),
                   pending_deliveries=sum(1 for d in DB["deliveries"] if d["status"] == "pending"),
                   invite_limit=DB["settings"]["invite_limit"])


@app.get("/api/admin/units")
@require("admin")
def admin_units():
    out = []
    for code, u in sorted(DB["units"].items()):
        members = [public_user(m) for m in DB["users"] if m.get("unit") == code and m.get("active", True)]
        out.append({"code": code, **u, "members": members, "active_invites": active_visitor_count(code)})
    return jsonify(out)


@app.put("/api/admin/settings")
@require("admin")
def admin_settings():
    limit = int(request.get_json(force=True).get("invite_limit", 0))
    if not 1 <= limit <= 50:
        return jsonify(error="invite_limit must be between 1 and 50"), 400
    with lock:
        DB["settings"]["invite_limit"] = limit
        commit()
    return jsonify(DB["settings"])


# --------------------------------------------------------------------------- web app

@app.get("/")
@app.get("/<path:path>")
def web(path="index.html"):
    if path.startswith("api/"):
        abort(404)
    if not os.path.isdir(WEB_DIR):
        return ("Flutter web build not found. Run `flutter build web` in app/.", 503)
    full = os.path.join(WEB_DIR, path)
    if os.path.isfile(full):
        return send_from_directory(WEB_DIR, path)
    return send_from_directory(WEB_DIR, "index.html")


if __name__ == "__main__":
    import socket
    port = int(os.environ.get("PORT", 5000))
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))   # no traffic is sent; this just picks the LAN interface
        lan_ip = s.getsockname()[0]
        s.close()
    except OSError:
        lan_ip = "<laptop-ip>"
    print("\n  Smart Compound demo server")
    print(f"  Laptop (security/admin, camera works here): http://localhost:{port}")
    print(f"  Phone on the same WiFi (resident app):      http://{lan_ip}:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)

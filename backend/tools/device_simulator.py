"""Pretend to be an ESP32 access node on Azure IoT Hub, for testing without the hardware.

It speaks the same MQTT protocol as the firmware with USE_IOT_HUB (firmware/compound-node/iothub.h):
- connects with a SAS token made from the device's connection string;
- answers the "barrier" direct method ({"target", "action", "hold_s"}) like the node would;
- sends {"spots": "P1-01:1,...", "faults": "..."} when a spot changes and every 60 s otherwise.

    pip install -r backend/tools/requirements.txt
    python backend/tools/device_simulator.py --connection-string "HostName=...;DeviceId=staging-gate-node-01;SharedAccessKey=..."

Get the connection string from scripts/iot-device.ps1. --flip-every makes a random spot change
state every few seconds, so the parking screen has something to show.
"""

import argparse
import base64
import hashlib
import hmac
import json
import random
import ssl
import time
import urllib.parse

API_VERSION = "2021-04-12"
HEARTBEAT_S = 60  # same as the firmware: report on change, otherwise once a minute
TOKEN_TTL_S = 3600
SPOTS = ("P1-01", "P1-02", "P1-03", "P1-04")
TARGETS = ("barrier-gate", "barrier-P1")


def parse_device_connection_string(value):
    parts = dict(p.split("=", 1) for p in value.strip().split(";") if "=" in p)
    missing = {"HostName", "DeviceId", "SharedAccessKey"} - parts.keys()
    if missing:
        raise ValueError(f"device connection string is missing {', '.join(sorted(missing))}")
    return parts["HostName"], parts["DeviceId"], parts["SharedAccessKey"]


def device_sas_token(host, device_id, key_b64, expiry):
    resource = urllib.parse.quote(f"{host}/devices/{device_id}", safe="")
    signature = base64.b64encode(
        hmac.new(base64.b64decode(key_b64), f"{resource}\n{int(expiry)}".encode(), hashlib.sha256).digest()
    )
    return f"SharedAccessSignature sr={resource}&sig={urllib.parse.quote(signature, safe='')}&se={int(expiry)}"


def mqtt_username(host, device_id):
    return f"{host}/{device_id}/?api-version={API_VERSION}"


def telemetry_topic(device_id):
    # content type and encoding as message properties, so Event Grid passes the body on as JSON
    return f"devices/{device_id}/messages/events/$.ct=application%2Fjson&$.ce=utf-8"


def parse_method_topic(topic):
    """$iothub/methods/POST/<method>/?$rid=<rid> -> (method, rid), or None."""
    prefix = "$iothub/methods/POST/"
    if not topic.startswith(prefix):
        return None
    method, _, query = topic[len(prefix) :].partition("/?")
    rid = urllib.parse.parse_qs(query).get("$rid", [""])[0]
    return method, rid


def method_response_topic(status, rid):
    return f"$iothub/methods/res/{status}/?$rid={rid}"


def handle_method(method, payload, barriers):
    """What the node does with a direct method: (status, reply)."""
    if method != "barrier":
        return 404, {"ok": False, "error": f"unknown method {method}"}
    target, action = payload.get("target"), payload.get("action")
    if action != "open" or target not in TARGETS:
        return 400, {"ok": False, "error": "unsupported command"}
    barriers[target] = time.time() + float(payload.get("hold_s", 5))
    return 200, {"ok": True}


def report_body(spots, faults=()):
    return {"spots": ",".join(f"{sid}:{int(bool(v))}" for sid, v in spots.items()), "faults": ",".join(faults)}


def main():  # pragma: no cover - needs a real hub
    import paho.mqtt.client as mqtt

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--connection-string", required=True, help="device connection string")
    parser.add_argument("--flip-every", type=float, default=0, help="seconds between random spot changes (0 = never)")
    args = parser.parse_args()

    host, device_id, key = parse_device_connection_string(args.connection_string)
    spots = dict.fromkeys(SPOTS, False)
    barriers = {}
    state = {"dirty": True, "last_report": 0.0}

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2, client_id=device_id, protocol=mqtt.MQTTv311, clean_session=True
    )
    client.username_pw_set(
        mqtt_username(host, device_id), device_sas_token(host, device_id, key, time.time() + TOKEN_TTL_S)
    )
    client.tls_set(cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS_CLIENT)

    def on_connect(c, userdata, flags, reason_code, properties):
        print(f"[mqtt] connected as {device_id}: {reason_code}")
        c.subscribe("$iothub/methods/POST/#", qos=0)
        state["dirty"] = True

    def on_message(c, userdata, msg):
        parsed = parse_method_topic(msg.topic)
        if not parsed:
            return
        method, rid = parsed
        try:
            payload = json.loads(msg.payload or b"{}")
        except ValueError:
            payload = {}
        status, reply = handle_method(method, payload, barriers)
        print(f"[method] {method} {payload} -> {status}")
        c.publish(method_response_topic(status, rid), json.dumps(reply), qos=0)

    client.on_connect, client.on_message = on_connect, on_message
    client.connect(host, 8883, keepalive=60)
    client.loop_start()
    next_flip = time.time() + args.flip_every if args.flip_every else None
    try:
        while True:
            now = time.time()
            if next_flip and now >= next_flip:
                sid = random.choice(SPOTS)
                spots[sid] = not spots[sid]
                print(f"[spot] {sid} -> {'car' if spots[sid] else 'free'}")
                state["dirty"], next_flip = True, now + args.flip_every
            for target, until in list(barriers.items()):
                if now >= until:
                    print(f"[barrier] {target} lowered")
                    del barriers[target]
            if client.is_connected() and (state["dirty"] or now - state["last_report"] >= HEARTBEAT_S):
                client.publish(telemetry_topic(device_id), json.dumps(report_body(spots)), qos=1)
                state["dirty"], state["last_report"] = False, now
                print(f"[report] {report_body(spots)}")
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()

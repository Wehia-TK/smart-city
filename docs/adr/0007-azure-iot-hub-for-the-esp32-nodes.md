# 0007. Azure IoT Hub (Free) for the ESP32 nodes

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

The ESP32 nodes poll the API over HTTPS once a second for commands and report spot states inside
each poll. The command queue and heartbeats live in Redis. This works, but it is not how
production IoT systems connect devices: there is no per-device identity beyond a shared key list,
commands wait for the next poll, and polling generates about 86,400 requests a day per node.

## Decision drivers

- Per-device identity and credentials
- Commands delivered immediately, with a confirmed reply
- Fits within a free tier at demo scale
- Matches the system design (nodes connect directly to IoT Hub, no local broker)

## Options considered

1. **Azure IoT Hub, Free tier (F1)**: MQTT, direct methods for commands, Event Grid for reports
2. **IoT Hub Standard S1**
3. **Keep HTTP polling** against the API
4. **Azure Event Grid MQTT broker**

## Decision

We use **Azure IoT Hub on the Free tier**:

- nodes connect over **MQTT with TLS** using per-device credentials
- the API sends barrier commands as **direct methods**, which return the node's reply in the
  same call (no separate acknowledgement endpoint)
- spot changes and device connect/disconnect events reach the API through **Event Grid** webhooks
- nodes report **only on change plus a 60-second heartbeat**, to stay under the Free tier's
  8,000 messages a day
- device ids are prefixed per environment (`staging-gate-node-01`, `prod-gate-node-01`) on the one
  shared hub

The firmware keeps HTTP polling behind a build setting (`USE_IOT_HUB`) as a fallback.

## Consequences

**Good**

- Real device identities, encrypted connections and immediate commands
- No polling load on the API; the API can scale down

**Bad, and what we do about it**

- Firmware rewrite for MQTT and token renewal; done behind a build flag with the HTTP path kept
- Only one Free hub per subscription, and it cannot be upgraded in place; staging and production
  share it, separated by device id prefix
- The 8,000 messages/day limit includes commands; an alert is set on daily message usage

## Pros and cons of the options

### IoT Hub S1

- Good: 400,000 messages a day
- Bad: fixed monthly fee for capacity we do not need

### Keep HTTP polling

- Good: already works
- Bad: no device identity, slow commands, constant load

### Event Grid MQTT broker

- Good: pay per operation
- Bad: no direct methods or device twins; less IoT-specific tooling

## Links

- [System design, messaging](../system-design.md)
- [0010. One shared platform for staging and production](0010-shared-platform-for-staging-and-production.md)

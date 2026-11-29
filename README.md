# BTHome Plus (experimental)

Bidirectional Bluetooth for Home Assistant: standard BTHome v2 sensor advertisements and authenticated GATT control. Independent experimental project.

**Project paused:** the proof of concept works, but interactive response and event delivery are not acceptable yet. See the [experiment retrospective and alternatives](docs/experiment-retrospective.md) before extending this design.

## Install

Requires HA 2026.11+ and matching Tag firmware v0.3.1.

1. In Settings → Marketplace, add https://github.com/jongsgit/bthome-plus and install/update BTHome Plus. Restart HA if requested.
2. Power a new/unpaired Tag. Select **Add** on the discovered BTHome Plus device and **Submit**. Automatic commissioning completes in one flow with no Tag button press, color comparison, YAML or bindkey entry.
3. The device exposes temperature, humidity, pressure, voltage, acceleration, button events and RGB LED control.

Ignore the separate native BTHome discovery to avoid duplicate sensors. If upgrading from v0.2.0, flash matching v0.3.1 firmware. Existing configured devices retain their keys. If the Tag has an old saved key but no HA entry, hold its button for five seconds and release to authorize re-pairing. Normal first setup needs no button. If an incomplete proposal blocks setup, retry Submit after 30–45 seconds; no restart needed.

## Security

Automatic initial setup uses trust on first use (TOFU): only commission unpaired devices in a trusted environment. Ephemeral P-256 ECDH protects against passive interception, but does **not** authenticate the identity of the first controller or defend against an active nearby MITM. An unpaired Tag may be claimed by another nearby client. The derived 128-bit key is committed only after a fresh authenticated PING; commands/responses use HMAC-SHA256 truncated to 64 bits. Once paired, a physical five-second hold is required to allow a replacement key. The existing key remains valid until the replacement is saved. Telemetry and metadata are public and unauthenticated; not suitable as sole safety inputs. No independent security review.

This repository distributes the HA integration only. Physical commissioning and bidirectional operation have been demonstrated with HA 0.3.2 and Tag firmware 0.3.1, but latency and event reliability remain unacceptable for interactive use.

## Development

Run `python3 -m unittest discover -s tests -v`. Releases are generated from the integration manifest version after tests pass.

## Responsive prototype (0.3.1)

Connectable advertising uses a 100–120 ms interval; telemetry and metadata alternate every 400 ms. Button events immediately prioritize the metadata counter. Advertising is rescheduled promptly after disconnect. This bench profile increases radio activity and is not intended as the final coin-cell power configuration. Existing keys and wire format are unchanged; HA 0.3.1 also supports previously commissioned v0.3.0 devices. HA logs connection, GATT and disconnect durations for commands. Actual end-to-end latency depends on proxy scheduling and RF conditions.

## HA 0.3.2 recovery

HA-only update; retain Tag firmware 0.3.1. Read live pairing state on the same connection before choosing new ECDH or candidate-key recovery. Discard a stale candidate when the device is ready for a new proposal. Report stage-specific errors and log per-stage timings. Disconnect failures do not invalidate an authenticated success. No firmware or wire-format changes. If a flow is abandoned after the Tag saves a key, physical re-pair may still be required. Integration tests simulate state and connection cleanup; actual radio stability remains to be verified.

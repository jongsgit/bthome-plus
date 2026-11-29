# BTHome Plus (experimental)

A local, bidirectional Bluetooth integration for Home Assistant, using standard unencrypted BTHome v2 sensor advertisements and a separate authenticated GATT service for device properties and commands. This is an independent experiment, not an official extension of BTHome or a Nordic Semiconductor product.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jongsgit&repository=bthome-plus&category=integration)

## Install

Requires Home Assistant 2026.11 or newer and a compatible device running **BTHome Plus Tag firmware v0.2.0**. Use an active ESPHome Bluetooth Proxy or a connectable local Bluetooth adapter. No YAML, Samba, RTT or manual bindkey entry is required.

1. Open the Marketplace link above, or go to **Settings → Marketplace → Add from link** and enter `https://github.com/jongsgit/bthome-plus`.
2. Connect GitHub if prompted, choose Integration if necessary, and install BTHome Plus. Restart Home Assistant if requested.
3. Open **Settings → Devices & services** and select the discovered BTHome Plus Tag. Alternatively select **Add integration → BTHome Plus (experimental)**.
4. Hold the physical Tag button for five seconds and release. The RGB LED blinks blue. Select Submit.
5. Compare all six LED colors with the sequence displayed by HA. The Tag repeats the sequence with a long pause. **Only if they match**, briefly press and release the Tag button, then select Submit in HA.
6. HA verifies an authenticated PING before saving the entry. The device's entities are available in the device page.

If the sequence differs, cancel and start again. If the two-minute window expires, reopen it. To commission again after a full device erase, remove the existing HA config entry, then repeat the procedure. An existing Tag key is not replaced until physical confirmation.

Native BTHome may also discover the same device's standard advertisements. Ignore the native BTHome discovery if you use BTHome Plus, to avoid duplicate entities.

## Supported device

The first experimental profile is the nRF54L15 Tag. It exposes temperature, humidity, pressure, supply voltage, acceleration magnitude, button events and an RGB LED select (off plus seven colors). Sensor readings update approximately every 30 seconds. The LED property returns an authenticated acknowledgement; the LED state resets to off after device restart. Multiple presses may coalesce into one event with a press_count attribute. Sensor errors make the associated sensor unavailable.

This repository distributes the Home Assistant integration only. Compatible device firmware is required separately; a standard BTHome-only device does not implement the control service. Tag firmware v0.1.0 is not supported by this commissioning flow.

## Security and status

- Ephemeral P-256 ECDH with public-key commitments and six-color short authentication string (about 17 bits). Physical verification is necessary to mitigate active MITM. The 128-bit derived key is stored by the Tag and HA; it is not transmitted in cleartext.
- Commands and responses use HMAC-SHA256 truncated to 64 bits, a fresh single-use challenge and a transaction ID. No BLE link-layer encryption is required by the protocol. Standard BTHome sensor advertisements and metadata are public and unauthenticated; do not use them as sole safety-critical inputs.
- This is v0.2.0 experimental software. Protocol unit tests and the matching firmware build passed; physical end-to-end commissioning through HA has not yet been confirmed. No independent security review has been performed.
- Report issues here without including keys, config-entry storage, or identifying information.

## Development

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components/bthome_plus
```

Marketplace reads the root `hacs.json` (the historical filename is still required) and installs the single integration folder. Releases are published from main after tests pass, using the manifest version. Bump the manifest version for future releases.

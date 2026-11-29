# Experiment retrospective and next steps

**Status: paused, 29 November 2026.** HA integration 0.3.2 / nRF54L15 Tag firmware 0.3.1. This is a functional proof of concept, not a production-ready interactive control transport. No decision has been made to implement version 0.4.0. The experiment should be resumed only after comparing the alternative architectures below.

## Original objective

Build an extensible, low-power, bidirectional Home Assistant device framework on Nordic SoCs. A new device should be discovered and commissioned through the UI without manually entering keys, editing YAML, reading RTT output or installing custom proxy firmware. A device profile should describe sensors, events, writable properties and actions; the application should be separable from the radio transport.

The first demonstrator uses temperature, humidity, pressure, supply voltage, acceleration, button events and RGB LED control on the nRF54L15 Tag.

## What was achieved

| Version | Outcome |
| --- | --- |
| 0.1.0 | Standard BTHome sensor advertisements plus custom metadata and authenticated GATT control. Manual key provisioning was unsuitable for the intended UX. |
| 0.2.0 | ECDH commissioning with physical button and six-color comparison. Proposal reached the confirmation step, but the interaction was unnecessarily complex and abandoned flows could block setup. |
| 0.3.0 | Automatic initial commissioning using ephemeral P-256 ECDH and authenticated PING. HA entities, sensors, button and LED control were demonstrated. A Tag power cycle was required in one test before normal operation resumed. |
| 0.3.1 | Advertising interval reduced from 500–550 ms to 100–120 ms; metadata/telemetry alternation reduced from 2 s to 400 ms; button metadata prioritized; redundant GATT schema read removed from normal commands; restart/retry handling adjusted. These changes did not resolve unacceptable interactive latency. |
| HA 0.3.2 | Recovery based on live pairing state on one connection, stage-specific diagnostics and safe cleanup. Automatic commissioning and bidirectional operation confirmed again in the physical setup. |

Builds and protocol tests passed, including mocked commissioning recovery tests. These do not establish radio reliability, security assurance, battery life or event delivery guarantees.

## Field observations

The test used an ESPHome ESP32 Bluetooth proxy and Home Assistant 2026.11. Measurements below are derived from timestamped proxy logs, not from a controlled latency benchmark. Raw household logs, addresses and configuration are deliberately omitted from this public repository.

| Observation | Measured result |
| --- | --- |
| Two failed connection-open attempts | Approximately 20.05 and 20.07 seconds; status 133, cancellation reason 0x100 |
| Successful connection opens, representative sequence | 0.311 s, 2.212 s, 8.445 s, 0.973 s, 2.331 s, 4.064 s |
| Time from connection open to disconnect request for four subsequent short transactions | 0.523 s, 0.756 s, 0.734 s, 0.752 s |
| Successful service discovery in one case | 15 ms |
| Earlier commissioning errors | GATT error 133 on challenge and last public-key fragment; challenge also rejected with ATT status 8 during candidate recovery |
| Button experience | Some presses registered only after several seconds; others not visibly registered |
| LED experience | Commands succeeded but with several seconds of variable delay |

The short transaction durations include the entire connected period until the disconnect request; they are not isolated ATT round-trip measurements. Button latency and event loss rate were not instrumented. No percentile or battery-life claim is warranted.

## Conclusions and open causes

* Connection setup is a measured latency bottleneck. The current design creates a new GATT connection for each command, so optimizing HMAC or removing one GATT read cannot eliminate the multi-second connection delay.
* Advertising stops while the Tag is connected. The tested proxy also pauses normal scanning while initiating connections. A button event sent only via advertising cannot be delivered in those intervals. Multiple presses may become one HA event carrying a delta rather than distinct events.
* Advertising payloads alternate and the metadata counter is necessary to infer missed packets within a boot. A faster nominal interval does not guarantee timely delivery through scanning, filtering, cache/deduplication and callback layers. Individual layers need instrumentation.
* Restarting the Tag restored communication in an earlier test. An advertising lifecycle/restart defect remains possible but has not been established as the root cause. The cause of variable connection establishment time and generic GATT errors remains unresolved. Radio conditions, proxy scheduling and firmware behavior all remain candidates.
* HA recovery previously tried a stale candidate before reading live state, causing unnecessary reconnects; 0.3.2 corrects that code path. If HA abandons a flow after the Tag commits a key, physical authorization may still be required to recover.
* The automatic first-owner flow is TOFU. It is vulnerable to a nearby active first claimant or MITM. Telemetry and button metadata are unauthenticated. Production security requires a separate review and an authenticated commissioning mechanism appropriate to the chosen architecture.

## Why BTHome may not be the right foundation

[BTHome](https://bthome.io/format/) is an efficient BLE broadcast format for sensors and button events. It is not a general bidirectional device application protocol. Most of this experiment's complexity comes from adding a proprietary control/commissioning/recovery layer and coupling it to broadcast delivery. This does not establish that native BTHome is inherently slow or unreliable: its performance must be measured independently with a minimal standard-only button/sensor baseline.

For a generic device framework, separate the application model (properties, events, actions, capabilities, versioned descriptors) from the transport. Reuse the Tag drivers and application semantics regardless of the protocol selected.

## Alternatives to evaluate before further development

| Architecture | Strength | Constraint |
| --- | --- | --- |
| Native BTHome only | Existing HA integration, simple connectionless battery sensors and buttons | No general HA-to-device property/action transport |
| Persistent BLE GATT via existing ESPHome proxy | Reuses hardware, firmware and commissioning work; notifications plus authenticated commands on an established link | Consumes a connection slot per connected node; reconnect, RF and Wi-Fi coexistence; current proxy behavior remains a risk |
| Dedicated Nordic BLE central/gateway with MQTT or HA integration | Control over scan/connection policy, buffering, delivery acknowledgements, retry and measurement | Additional gateway/host software and provisioning/security responsibility |
| Zigbee | Established bidirectional low-power device model, coordinator and native HA ecosystem | Coordinator needed; map profile to supported clusters, validate device-specific integration and sleepy end-device polling latency |
| Matter over Thread | Standardized bidirectional application model, discovery/commissioning and security; native HA integration | Thread border router and Matter controller, greater stack/resource complexity; validate device types, Tag target memory and sleepy-device responsiveness |
| Custom BLE or 802.15.4 transport behind a gateway | Full flexibility for generic properties/events/actions and performance policies | Highest protocol maintenance/security/interoperability burden |

The nRF54L15 supports BLE, Thread/Matter, Zigbee and proprietary 2.4 GHz protocols, according to Nordic's [product documentation](https://www.nordicsemi.com/Products/nRF54L15). Nordic provides [Matter over Thread](https://nrfconnectdocs.nordicsemi.com/addons/ncs-matter/latest/setup.html) and [Zigbee development software](https://www.nordicsemi.com/Products/Wireless/Zigbee/Development-software). This confirms SoC/platform support, not that a specific stack configuration has been built or measured on the Tag. [HA Matter documentation](https://www.home-assistant.io/integrations/matter/) and [ESPHome Bluetooth proxy documentation](https://esphome.io/components/bluetooth_proxy/) describe the controller and proxy requirements.

## Recommended next experiment

Compare three small reference implementations before investing in a generalized SDK or further extending BTHome Plus:

1. Native BTHome button-only baseline through the existing proxy, with standard event/packet-ID semantics and controlled event bursts.
2. Standard/simple bidirectional reference: Zigbee button + controllable LED and/or Matter over Thread equivalents, subject to board and HA infrastructure support.
3. BLE persistent GATT reference, preferably compare the ESPHome proxy against a dedicated Nordic central. Notifications for every button event and sensor changes; authenticated command acknowledgements; automatic reconnect and sequence-based recovery. Avoid permanent links for low-power sensor-only profiles.

Suggested acceptance criteria (targets, not achieved results): measure at least 100 isolated button events and LED commands, plus bursts, with timestamps at device, gateway/proxy and HA. Report median/p95/max, lost/duplicate events, reconnect time, idle and active current, and performance with several nodes. Aim for button-to-HA p95 <100 ms and HA-to-LED p95 <150 ms for an interactive, connected profile; acknowledgement p95 <200 ms and zero missed events in the controlled stable-link trial. Record power and range tradeoffs; sleepy devices may need separate targets. Verify commissioning and recovery without manual key entry or repeated restarts.

**Recommendation:** keep this repository as a reference and do not commit to BTHome Plus as the generic framework until the comparison is complete. Keep BTHome as a potential sensor-only transport rather than assuming it must be the foundation for interactive nodes.

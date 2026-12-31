# MDD Sim Gateway – router fork

VoWiFi (calls and SMS over Wi-Fi calling) running **inside a 5G router**, with the voice delivered to any SIP softphone, IP phone or PBX.

This is an independent, experimental fork of [lovitus/mdd-sim-gateway](https://github.com/lovitus/mdd-sim-gateway), based on commit [`b857dc2`](https://github.com/lovitus/mdd-sim-gateway/commit/b857dc2). It is not endorsed by the original authors, by any carrier or by any hardware vendor. The original documentation is kept in [README.zh-CN.md](README.zh-CN.md) (Chinese).

## Why this fork exists

The original project is a complete gateway: a server (MDD Core), a web interface, and agents that read SIM cards from USB readers and modems on other computers. A 5G router already has everything in one box: the SIM, the modem, the internet connection and a Linux system. This fork makes the VoWiFi provider work there on its own.

```text
carrier ←— IPsec tunnel, SIP, AMR voice —→ mdd-vowifi ←→ mdd-sip ←— SIP, G.722/G.711 —→ softphone or PBX
                                              ↑
                                         mdd-aka-at ←— AT commands —→ SIM in the router
```

## What is different

**Two new programs**

| Program | What it does | Guide |
|---|---|---|
| `mdd-aka-at` | Lets the provider use a SIM that is reachable only through AT commands. Can also store received SMS in a file. | [AT SIM bridge](docs/fork/AT_SIM_BRIDGE.md) |
| `mdd-volte` | Experimental: offers the calls of the router's own modem (VoLTE) to `mdd-sip`, instead of VoWiFi. TP-Link NX620v only. | [VoLTE line](docs/fork/VOLTE_LINE.md) |
| `mdd-sip` | A SIP extension with G.722 wideband, PCMA and PCMU, for outgoing and incoming calls. | [SIP extension](docs/fork/SIP_EXTENSION.md) |

**Changes to the VoWiFi provider**

| Problem | Change |
|---|---|
| Behind carrier-grade NAT the tunnel opened but nothing came back | NAT detection is always announced |
| An empty inner DNS address (`::`) from the carrier ended the connection | It is ignored |
| Deregistration was refused with status 500 | Renewals and deregistrations offer new security parameters, as 3GPP requires |
| Renewal happened one minute before expiry, with no time to retry | It happens ten minutes before |
| A single lost packet left the line or the tunnel open at the carrier | Unanswered deregistration and teardown are retried |
| One repeated or damaged packet, or a moment without network, closed the tunnel | Both count as lost packets |
| If the tunnel closed during a call, the line stayed blocked | The call is released, and `mdd-sip` restarts the line |
| Some incoming calls made the provider status invalid | Call identifiers from the carrier are translated |
| The microphone stayed open while the carrier confirmed a hangup | Audio stops at once, in both directions |
| Choppy sound while the other person was silent | The gaps are filled with comfort noise |
| Wideband calls were always reduced to 8 kHz | Clients can ask for 16 kHz audio |

[CHANGES.md](docs/fork/CHANGES.md) explains each change, the reason for it and how it was tested.

MDD Core, the web interface, the desktop and Android agents and the installers are unchanged. This fork does not use them on the router and has not tested them.

## Status

Tested in December 2026 with one line of one Brazilian carrier (724-11) on a TP-Link NX620v (ARM64 Linux):

| Test | Result |
|---|---|
| Registration and deregistration | worked |
| Outgoing and incoming calls, sound in both directions | worked |
| Receiving SMS | worked |
| One registration renewal after 50 minutes | worked |
| Staying connected for 70 minutes | worked once with the current code; an earlier version lost the tunnel after 63 minutes, see below |
| Incoming call after 63 minutes, past the first renewal | answered, and audio with sound was received without packet loss |
| Staying connected for several hours | not tested |
| `mdd-sip` with an Android phone, over VoWiFi and VoLTE | outgoing and incoming calls worked |
| 16 kHz audio on a real call | not tested, simulated carrier only |
| Sending SMS | the carrier accepted it, then reported it as not delivered (cause 0x44); reason unknown |

Memory use on the router was about 28 MB for the provider at its peak and 9 MB for `mdd-aka-at`.

### Known problems

- **An earlier version lost the tunnel after about 63 minutes, just as a call was answered.** The cause was not recorded. Two defects that could explain it were then fixed, and the next 70-minute test passed. One pass does not prove that they were the cause. If the tunnel closes again, the log will name the reason.
- **Key renewal requested by the carrier is still refused**, as in the original project. If the carrier then closes the tunnel, the line has to connect again. The provider's own key renewal is off by default; setting `network.rekey_minutes` and `network.ike_rekey_minutes` may avoid this, but has not been tried here.
- **The provider sends voice at the lowest AMR rate** the carrier allows, unless the carrier asks for more.

Do not rely on this software for unattended use.

## Build

Go 1.26.3 or newer. The provider needs `libopencore-amrnb`, `libopencore-amrwb` and `libvo-amrwbenc`; without cgo it builds, but only with G.711, which many carriers do not accept.

```sh
cd providers/vowifi-go
CGO_ENABLED=1 go build -trimpath -o mdd-vowifi ./cmd/mdd-vowifi
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -o mdd-aka-at ./cmd/mdd-aka-at
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -o mdd-sip ./cmd/mdd-sip
```

To build the provider for a router, use a C cross-compiler for its architecture and link statically. This fork publishes no binaries.

## Before you use it

- **Never rely on it for emergency calls.** `mdd-sip` refuses emergency numbers.
- Use only your own line, and only where your carrier allows it. Carriers may refuse devices they have not approved.
- Use the device's real IMEI. This fork was not made to disguise a device or its location.
- Calls are charged according to your plan.
- While the line is registered over VoWiFi, SMS may be delivered to this software instead of the modem.
- Configuration files hold the line's identity and access tokens. Keep them private (mode `0600`) and never publish them.

## License

GPL-3.0-only, except `providers/vowifi-go`, which is AGPL-3.0-only. Both new programs are part of that directory and are therefore AGPL-3.0-only. See [LICENSE](LICENSE), [NOTICE](NOTICE), [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) and [LICENSE-NOTICE.md](providers/vowifi-go/LICENSE-NOTICE.md). The files modified by this fork are listed in [CHANGES.md](docs/fork/CHANGES.md).

Thanks to the authors of [mdd-sim-gateway](https://github.com/MddIdd/mdd-sim-gateway), its [Go version](https://github.com/lovitus/mdd-sim-gateway) and [vowifi-go](https://github.com/boa-z/vowifi-go), on which all of this depends.

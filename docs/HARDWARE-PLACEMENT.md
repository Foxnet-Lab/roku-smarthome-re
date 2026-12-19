# Hub & Bridge Hardware Placement

## Hardware on hand

| Device | SoC / CPU | RAM | Flash | Radios | Ports | Custom FW | Notes |
|---|---|---|---|---|---|---|---|
| **Boost Celero 5G+** (2024) | MediaTek MT6879 (Dimensity 8100-class), 8-core up to 2.5 GHz, arm64 | 6 GB (some SKUs 4) | 256 GB | 5G, WiFi 6E, BT 5.1 | USB-C | No (carrier device, no community ROM) | Built-in battery = UPS; 5G = independent WAN |
| **Netgear R6400** (v1) | Broadcom BCM4708A0, dual Cortex-A9 @ 800 MHz (ARMv7) | 256 MB | 128 MB NAND | AC1750 (WiFi 5) | 5× GbE, USB 3.0 + USB 2.0 | **Excellent** — DD-WRT / FreshTomato / OpenWrt (older) | The only box that can run a real Linux service stack on the router itself |
| **TP-Link Archer C5400X** (v1) | Broadcom (quad-core ~1.8 GHz) | 1 GB | 16 GB | AC5400 tri-band | 8× GbE (1 WAN + 2.5G?) | **None** (Broadcom; OpenWrt unsupported, DD-WRT unclear) | Fastest WiFi + most RAM of the routers, but stock-only |

## Recommended topology

```
                       INTERNET
                          │
              ┌───────────┴───────────┐
              │  Netgear R6400        │  ← FLASH FreshTomato or DD-WRT
              │  (edge router)        │     runs: firewall/NAT, WireGuard,
              │                       │     mediamtx (via Entware/USB),
              │  LAN: 4× GbE          │     ffmpeg remux, dnsmasq/wireguard
              └───────┬───────┬───────┘
                      │       │  USB3 drive ( recordings / media cache )
                      │       │
        ┌─────────────┘       └──────────────┐
        │                                    │
┌───────┴──────────────┐            ┌────────┴──────────────┐
│ TP-Link Archer C5400X│            │ Boost Celero 5G+      │
│ (WiFi backbone,      │            │ (custom hub + bridge, │
│  stock firmware)     │            │  Termux + aiortc +    │
│  AP-mode or its own  │            │  mediamtx; 5G backup  │
│  LAN segment behind  │            │  WAN; battery UPS)    │
│  the R6400           │            └───────────┬───────────┘
└──────────┬───────────┘                        │ WiFi-6E / 5G
           │                                    │
     WiFi clients (phones, laptops)      Living room camera (CS1000X)
                                         192.168.x.x — same LAN as hub
```

## Role assignments

### 1) Netgear R6400 → **Edge router + service host** (needs one-time firmware flash)

Why it wins this role: it's the **only** device here with real 3rd-party firmware
support, which turns a 800 MHz router into a service box via Entware on USB.

What to run on it:
- **NAT/firewall + WireGuard** — remote access to the hub/cameras without port-forwards
- **mediamtx (RTSP)** — actually feasible? 256 MB RAM / 800 MHz dual-core is tight.
  mediamtx itself is Go and light (~20-50 MB RSS); it can proxy RTSP *without*
  transcoding. Verdict: **yes for RTSP ingest/proxy**, **no for transcoding**.
- **ffmpeg remux** (H.264 passthrough, `-c copy`) — OK on 800 MHz for 1080p.
- **chrony / dnsmasq / DNS blocklist** — trivial.
- USB 3.0 port → SSD for recordings via mediamtx `record: yes`.

Flash target: **FreshTomato ARM** (better maintained for R6400 than DD-WRT today;
both work). Keep a recovery tftp plan: Netgear recovery mode + tftp2 always works.

### 2) TP-Link Archer C5400X → **WiFi backbone / AP** (stock firmware)

- No usable custom firmware (Broadcom, no OpenWrt; DD-WRT builds absent).
- Its 16 GB flash and 1 GB RAM are wasted in AP mode, but its tri-band WiFi is the
  best radio here — use it to serve clients and the camera.
- Put it **behind** the R6400: R6400 WAN port is the C5400X LAN (or run it as AP
  via its own AP mode if stock firmware supports, else double-NAT with statics).
- Disable its DHCP when used as AP.

### 3) Boost Celero 5G+ → **The custom hub + bridge** (the interesting one)

This is where our Roku bridge lives. Despite being "just a phone":

- **Termux + pip** runs `aiortc` (WebRTC) and `mediamtx` (RTSP server) natively —
  same stack we validated on the x86 bridge, arm64 binaries exist for both.
- **Always-on duty**: disable battery optimization for Termux, keep plugged in,
  use `termux-wake-lock`. The 5000 mAh battery is a built-in UPS for power cuts.
- **5G modem = independent WAN path**: if the ISP dies, the hub still has internet
  for the one cloud call per stream start (and can even serve the LAN via
  WiFi-tethering in a pinch).
- **Storage**: 256 GB onboard → recordings cache.
- **Camera adjacency**: put it on the same LAN as the camera (via the C5400X WiFi
  or R6400 LAN) → WebRTC picks the `typ host` LAN candidate → local streaming.

Role split inside the phone:
- `roku-bridge` (aiortc): one WebRTC session per camera → publishes to local RTSP
- `mediamtx`: RTSP server on :8554, records to disk, fan-out to any viewer
- `Termux:Boot`: starts both on boot

## Failure modes & mitigations

| Failure | Mitigation |
|---|---|
| ISP outage | Phone's 5G WAN keeps hub online (cloud calls still work); R6400 is single-WAN so LAN survives internally |
| Power cut | Phone battery = UPS for the hub only; routers die — add a small UPS later if needed |
| Phone sleep/Doze kills WebRTC | `termux-wake-lock` + disable battery optimization + keep plugged |
| Router firmware brick (R6400 flash) | Netgear recovery tftp procedure is well-documented; keep stock .chk image |
| Camera reboots / stream dies | Bridge auto-reconnects: fresh /streams mint (no rate limit) → new signaling → new DTLS session |
| Cloud outage / no internet | Established WebRTC session keeps flowing; NEW sessions need the cloud call (no offline signaling path) |

## Boot order & configs (implementation checklist)

1. Flash FreshTomato/DD-WRT on R6400; set static LAN IP, enable Entware, mount USB
2. Install mediamtx + ffmpeg + wireguard on R6400 (Entware)
3. Archer C5400X: AP mode (or static LAN + DHCP off), SSID segmentation
4. Celero 5G+: install Termux + Termux:Boot + python/aiortc/mediamtx; wake-lock;
   battery optimization off; bridge repo cloned; `Termux:Boot` script starts bridge+mediamtx
5. Camera: static DHCP reservation on R6400; same subnet as phone
6. Test matrix: LAN-direct WebRTC (verify srflx not selected), RTSP playback from
   second device, 24 h soak, WAN-outage drill

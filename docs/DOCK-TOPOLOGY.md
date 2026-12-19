# Hub Docking & Network Topology — Celero 5G+ + R6400

## Concept

Couple the Celero 5G+ (headless hub, no root) to a **powered USB-C dock with RJ45
(ethernet), PD pass-through charging, and HDMI**, then run ethernet to the
**FreshTomato/DD-WRT-flashed R6400** acting as a **smart-managed switch**. This
gives the hub a wired, low-latency, DHCP-reserved path to the camera and the LAN,
while freeing the phone's WiFi radio and 5G modem for their backup/auxiliary roles.

## Why this coupling is the right call (no root constraints)

| Problem without dock | Solved by dock |
|---|---|
| Phone WiFi is the only LAN path; Doze/Battery Saver throttles WiFi when screen off | Wired eth0: no Doze throttling on ethernet; Android treats ethernet as a full network interface |
| WiFi power management breaks long-lived WebRTC sessions | Ethernet link stays up 24/7; wake-locks only needed for CPU, not connectivity |
| 5G data wasted on LAN traffic | 5G becomes pure fallback WAN for the one cloud call when ISP dies |
| Camera traffic (100 Mbps+ bursts) over WiFi competes with clients | Dedicated 1 GbE run to the R6400 → camera stays on the C5400X WiFi or its own LAN port |
| No remote console when something hangs | HDMI out (DisplayPort alt-mode) + USB keyboard via dock = emergency console, or scrcpy over ethernet |

## Dock requirements (buy list)

Minimum viable dock for the Celero 5G+:

| Feature | Requirement | Why |
|---|---|---|
| Ethernet | USB-C → RJ45 **with ASIX AX88179 or RTL8156 chipset** | Android 13 ships in-kernel drivers for ASIX/Realtek; generic adapters with ax88179a firmware are plug-and-play |
| Power | **PD 3.0 pass-through**, ≥30 W input, ≥25 W to phone | phone charges at full 20 W rate while docked; no battery drain during sustained streaming |
| HDMI | DisplayPort alt-mode | optional console/monitor — phone supports DP alt-mode output (7" FHD+ screen mirrors out) |
| USB-A | ≥1 port | emergency adb/keyboard |
| Build | non-powered-hub friendly | avoid docks that back-power the phone when unplugged — check for "charging only" switch |

Known-good chipset families for Android 13 ethernet:
- ASIX AX88179A / AX88179 (most universal, in-kernel since 4.x)
- Realtek RTL8156B / RTL8152 (in-kernel, r8152 driver)
- Avoid: chipset-less "charging hub" adapters and micro-B OTG dongles.

## Network remapping on the R6400 (smart-switch behavior)

FreshTomato/DD-WRT expose VLAN + port mapping that stock Netgear firmware
cannot. Plan after flashing FreshTomato:

### Physical port plan (R6400)

```
Port 1 (WAN)     ← modem/ONT (internet uplink)
Port 2 (LAN)     ← Celero 5G+ dock RJ45        [VLAN 10 - "hub"]
Port 3 (LAN)     ← TP-Link C5400X backbone     [VLAN 1  - "main LAN"]
Port 4 (LAN)     ← spare / IP cam hardwire     [VLAN 20 - "cam"]
Port 5 (LAN)     ← spare                       [VLAN 1  - "main LAN"]
```

VLAN remap (FreshTomato GUI: Advanced → VLAN):

| VLAN | Ports | Purpose |
|---|---|---|
| 1 (default) | WAN up, port 3, port 5 | main LAN, DHCP from R6400 |
| 10 | port 2 | hub VLAN — static route to camera, isolated or bridged |
| 20 | port 4 | camera/IoT VLAN — can be firewalled from main LAN |

This gives you "remap from high to low ports" — i.e. any physical port can be
reassigned to any VLAN at will from the GUI, which is the smart-switch behavior
you asked for. Additionally:

- **Port mirroring**: FreshTomato supports mirroring a VLAN's traffic to another
  port (useful for sniffing the camera's LAN traffic from a laptop without
  disrupting the bridge).
- **Static DHCP reservations**: pin the camera (MAC 7C67AB518819), the phone's
  eth0 MAC (read from `ip link` in Termux once docked), and the C5400X WAN.
- **Firewall zones**: VLAN 20 (camera) can be restricted to only talk to the hub
  VLAN 10 + internet (RTSP/WebRTC), not the main LAN — good hygiene.
- **WireGuard** on FreshTomato: remote access to the hub/LAN without port forwards.

### FreshTomato specifics for R6400

- Build: FreshTomato ARM `freshtomato-r6400` (or `-v2` matching hardware revision)
- USB: enable USB 3.0 port for a SSD/HDD — mount `/opt` for Entware → mediamtx,
  ffmpeg, wireguard, chrony. 128 MB flash is too small for extras, so Entware
  lives on USB.
- Services worth enabling: dnsmasq (DNS+DHCP), nginx (optional status page),
  WireGuard server.

## Celero 5G+ (Termux, no-root) setup on the dock

```bash
# 1. Verify ethernet interface once docked
ip addr show        # look for eth0 (or r_ether0 / usb_rndis0 depending on kernel naming)
# if eth0 present: Android 13 manages it via EthernetManager; set static IP in
#   Settings → Network → Ethernet (or accept DHCP; then reserve it on R6400)

# 2. Termux packages for the bridge
pkg update
pkg install python git clang libffi openssl rust binutils
pip install aiortc websockets aiohttp httpx

# 3. mediamtx (arm64 Go binary, runs fine under Termux)
curl -L https://github.com/bluenviron/mediamtx/releases/latest/download/mediamtx_v<ver>_linux_arm64v8.0.tar.gz | tar xz

# 4. Wake-lock + boot script
termux-wake-lock
# Termux:Boot entry: ~/.termux/boot/start-bridge.sh
```

`start-bridge.sh`:
```bash
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
pkill -f mediamtx
~/bin/mediamtx ~/mediamtx.yml &
python ~/roku-smarthome-re/tools/roku_bridge.py --persistent &
```

## Network map (final state)

| Device | Interface | IP | Notes |
|---|---|---|---|
| R6400 | WAN port 1 | DHCP from ISP | FreshTomato edge |
| R6400 | LAN br0 | 192.168.0.1/24 (or keep existing plan) | DHCP server |
| Celero 5G+ | dock eth0 | static/DHCP-reserved (e.g. .50) | hub + bridge, VLAN 10 |
| Celero 5G+ | 5G modem | carrier IP | backup WAN only |
| Archer C5400X | WAN→R6400 port 3 | static (e.g. .2) or AP mode | WiFi backbone, no DHCP |
| Camera CS1000X | WiFi (C5400X) | DHCP-reserved (e.g. .8) | VLAN 20 or main |
| mediamtx on phone | tcp/8554 | exposed on LAN | RTSP for viewers |
| mediamtx on R6400 | tcp/8554 | optional proxy | if phone is down |

## Failure modes

| Failure | Behavior |
|---|---|
| Dock power loss | phone on battery → bridge keeps running (battery UPS), ethernet link drops → WiFi failover optional |
| R6400 reboot | camera + hub re-DHCP; bridge reconnects automatically |
| ISP outage | 5G WAN keeps cloud-signaling alive; LAN streaming unaffected |
| Phone Doze | prevented by dock power + wake-lock; ethernet not throttled |

## Open items

- Confirm Celero 5G+ USB-C supports **DisplayPort alt-mode + data** (some budget
  phones wire USB-C for charge-only; test with the dock before buying, or use a
  PD-trigger + separate ethernet adapter combo).
- Confirm the phone's kernel exposes `eth0` under Android 13 for USB-C ethernet
  (ASIX/RTL8156 in-kernel drivers are present in stock kernels for most MTK
  devices, but carrier kernels sometimes trim them).
- If charge-only USB-C: fall back to **WiFi 6E to the C5400X** with a wake-lock
  and static lease, or a RNDIS/NCM bridge over USB-C to the R6400's USB port
  (FreshTomato can treat phone-tether as WAN).

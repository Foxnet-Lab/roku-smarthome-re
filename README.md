# Roku Smart Home — Reverse Engineering

Full protocol, API, and security reference for the **Roku Smart Home** platform
(Wyze-derived), reverse-engineered from a live **Roku Indoor Camera SE (CS1000X)**.

## What's here

- **[SPEC.md](SPEC.md)** — the complete spec: cloud API, WebRTC streaming protocol,
  signaling JWT trust anchor, local device surface, TUTK/Gwell mobile stack,
  command plane, full camera function map, security assessment, and every dead end
  documented so nobody repeats them.

## Headline findings

- **WebRTC streaming is LAN-direct** — the camera offers `typ host` candidates on
  its LAN IP at top ICE priority. Only signaling touches cloud; media never leaves
  your network.
- **The camera has no TLS and no certificate.** Trust is cloud-issued JWTs
  (RS256/RSA-1024) + ephemeral per-session DTLS. Local TCP 8888 is a proprietary
  key-exchange requiring a per-device `ENR` secret held by Roku's cloud.
- **No forgery path.** The signaling JWT rejected every tested attack
  (alg=none, HS256 downgrade, payload tampering, empty sig) with a proper
  golang-jwt-style verifier and JWKS lookup.
- **The Kalay root chain (CVE-2023-6321/22/23/24) is patched** on current firmware
  (3.0.2.7095, Jan 2024) — documented here as historical context with the full
  Bitdefender chain reproduced.
- **Streaming function map** for the CS1000X: 12 commands, 20 settings, 5 state
  event subscriptions — all verified against the live API.
- **Cross-flash to Wyze firmware is dead** (signed SD updates, incompatible
  builds); **Thingino** open-source firmware is the viable escape path but needs a
  secure-boot bypass (active porting, see thingino-firmware#1279).

## Reproduction

See SPEC.md Appendix A. Requires Python 3.10+, `aiortc`, `playwright`, and a
one-time manual login to capture the `ks.session` cookie.

## Status

Research snapshot 2026-12-19. Camera firmware `FD7.20E00085A` (v7.2.0).

## Legal

Research on owned hardware/accounts for interoperability and security purposes.
Not affiliated with Roku, Wyze, or ThroughTek.

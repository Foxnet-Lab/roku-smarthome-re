#!/usr/bin/env python3
"""
Establish a WebRTC session with the Living room camera from this PC.
Steps:
 1. Get a FRESH stream session (sessionId + signalToken + TURN creds) via browser eval
 2. aiortc RTCPeerConnection with those TURN servers
 3. createOffer (recvonly video, sendrecv audio) -> send to signaling endpoint
 4. Log the camera's ICE candidates as they arrive -> determines LAN vs relay
"""
import asyncio, json, sys, urllib.request, ssl, re, os

# --- fetch fresh session via the browser (browse MCP eval runs in our authed tab) ---
# This script gets the session JSON passed in as argv (produced by the browser).
session = json.loads(sys.argv[1])
SIGNAL_URL = session["signalingUrl"]
TOKEN = session["signalToken"]
DEVICE_ID = session["deviceId"]
SERVERS = session["servers"]

from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration, RTCIceServer

async def main():
    ice_servers = [RTCIceServer(
        urls=s["url"],
        username=s.get("username"),
        credential=s.get("credential"),
    ) for s in SERVERS]
    pc = RTCPeerConnection(RTCConfiguration(iceServers=ice_servers))

    candidates_seen = []
    @pc.on("icecandidate")
    def on_cand(c):
        if c:
            candidates_seen.append(("local", c.candidate))
            print("LOCAL CAND:", c.candidate, flush=True)

    @pc.on("track")
    def on_track(track):
        print(f"TRACK: {track.kind} {track.id}", flush=True)

    @pc.on("connectionstatechange")
    async def on_state():
        print("PC STATE:", pc.connectionState, flush=True)

    @pc.on("iceconnectionstatechange")
    async def on_ice():
        print("ICE STATE:", pc.iceConnectionState, flush=True)

    pc.addTransceiver("video", direction="recvonly")
    pc.addTransceiver("audio", direction="sendrecv")

    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    # wait a moment for ICE gathering
    await asyncio.sleep(3)
    sdp_offer = pc.localDescription.sdp
    print("--- OFFER SDP (first 600 chars) ---", flush=True)
    print(sdp_offer[:600], flush=True)

    # POST to signaling endpoint
    body = json.dumps({
        "signalingUrl": SIGNAL_URL,
        "remotePayload": {"action": "offer", "deviceId": DEVICE_ID, "sdp": sdp_offer},
    }).encode()
    # NOTE: signaling goes to webrtc-service.aspen.rokuapi.net — different origin than my.roku.com,
    # so browser fetch would be CORS-blocked. Use direct request with the token as Bearer.
    req = urllib.request.Request(SIGNAL_URL, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {TOKEN}",
        "User-Agent": "Mozilla/5.0",
    }, method="POST")
    ctx = ssl.create_default_context()
    try:
        r = urllib.request.urlopen(req, timeout=20, context=ctx)
        answer_text = r.read().decode()
        print("--- SIGNAL STATUS:", r.status, flush=True)
        answer = json.loads(answer_text)
        print("--- ANSWER keys:", list(answer.keys()), flush=True)
        sdp_answer = answer.get("sdp") or answer.get("answer") or answer_text
        if isinstance(sdp_answer, str) and sdp_answer.startswith("v="):
            await pc.setRemoteDescription(RTCSessionDescription(sdp=sdp_answer, type="answer"))
            print("ANSWER SET. Waiting for media/candidates...", flush=True)
            # dump remote candidates
            await asyncio.sleep(8)
            try:
                stats = await pc.getStats()
                for report in stats.values():
                    if getattr(report, "type", "") == "candidate-pair" and getattr(report, "state", "") == "succeeded":
                        print("ACTIVE PAIR:", report, flush=True)
            except Exception as e:
                print("stats err:", e, flush=True)
            await asyncio.sleep(5)
        else:
            print("ANSWER BODY:", answer_text[:500], flush=True)
    except urllib.error.HTTPError as e:
        print("SIGNAL HTTP", e.code, e.read()[:300], flush=True)

    await pc.close()

asyncio.run(main())

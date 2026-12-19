import asyncio, json, ssl, urllib.request, urllib.error, sys
from aiortc import RTCPeerConnection, RTCSessionDescription, RTCConfiguration, RTCIceServer

session = json.loads(sys.argv[1])
SIGNAL_URL = session["signalingUrl"]
TOKEN = session["signalToken"]
DEVICE_ID = session["deviceId"]
SERVERS = session["servers"]

async def main():
    ice = [RTCIceServer(urls=s["url"], username=s.get("username"), credential=s.get("credential")) for s in SERVERS]
    pc = RTCPeerConnection(RTCConfiguration(iceServers=ice))
    local_cands, remote_cands = [], []
    @pc.on("icecandidate")
    def on_cand(c):
        if c: local_cands.append(c.candidate); print("LOCAL:", c.candidate[:80], flush=True)
    @pc.on("track")
    def on_track(t): print("TRACK:", t.kind, flush=True)
    @pc.on("iceconnectionstatechange")
    async def _(): print("ICE:", pc.iceConnectionState, flush=True)
    @pc.on("connectionstatechange")
    async def _(): print("PC:", pc.connectionState, flush=True)

    pc.addTransceiver("video", direction="recvonly")
    pc.addTransceiver("audio", direction="sendrecv")
    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    await asyncio.sleep(2)
    sdp_o = pc.localDescription.sdp

    body = json.dumps({"signalingUrl": SIGNAL_URL,
        "remotePayload": {"action":"offer","deviceId":DEVICE_ID,"sdp":sdp_o}}).encode()
    req = urllib.request.Request(SIGNAL_URL, data=body, headers={
        "Content-Type":"application/json",
        "Authorization": "Bearer "+TOKEN,
        "User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        "Accept":"application/json, text/plain, */*",
        "Origin":"https://my.roku.com",
        "Referer":"https://my.roku.com/",
    }, method="POST")
    ctx = ssl.create_default_context()
    try:
        r = urllib.request.urlopen(req, timeout=30, context=ctx)
        answer = json.loads(r.read().decode())
        print("SIGNAL OK, keys:", list(answer.keys()), flush=True)
        sdp_a = answer.get("sdp")
        if sdp_a:
            print("--- ANSWER SDP ---", flush=True)
            print(sdp_a[:1200], flush=True)
            await pc.setRemoteDescription(RTCSessionDescription(sdp=sdp_a, type="answer"))
            print("ANSWER SET — waiting 12s for ICE/media...", flush=True)
            await asyncio.sleep(12)
            # check remote candidates from the answer SDP
            for line in sdp_a.split("\n"):
                if "a=candidate" in line:
                    remote_cands.append(line)
                    print("REMOTE CAND:", line.strip()[:110], flush=True)
            try:
                stats = await pc.getStats()
                for rep in stats.values():
                    if getattr(rep, "type","") in ("candidate-pair","inbound-rtp") and getattr(rep, "state", "succeeded")=="succeeded" or getattr(rep, "type","")=="inbound-rtp":
                        d = {k: getattr(rep, k) for k in ["type","state","bytesReceived","candidateType","ip","port","localCandidateId","remoteCandidateId"] if hasattr(rep,k)}
                        if d: print("STAT:", d, flush=True)
            except Exception as e:
                print("stats err:", e, flush=True)
    except urllib.error.HTTPError as e:
        print("SIGNAL HTTP", e.code, e.read()[:300], flush=True)
    except Exception as e:
        print("SIGNAL ERR:", type(e).__name__, str(e)[:150], flush=True)
    await pc.close()

asyncio.run(main())

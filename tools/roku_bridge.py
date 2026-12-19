#!/usr/bin/env python3
"""
Roku Smart Home bridge — Phase 1: device list + camera discovery via the web API.

Usage:
  python3 roku_bridge.py --cookie "<paste ks.session Cookie header>"

Once the cookie is saved by roku-smarthome's own `login` CLI, run without args:
  python3 roku_bridge.py
"""
import sys, json, argparse, uuid
import urllib.request, ssl

LEAVES_URL = "https://my.roku.com/smarthome/api/v1/leaves"
ORIGIN = "https://my.roku.com"

def http_get(url, cookie_header):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": ORIGIN,
        "Referer": ORIGIN + "/smarthome",
        "Cookie": cookie_header,
        "x-request-id": str(uuid.uuid4()),
    })
    ctx = ssl.create_default_context()
    r = urllib.request.urlopen(req, timeout=15, context=ctx)
    return json.loads(r.read().decode())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cookie", help="full Cookie header from my.roku.com/smarthome DevTools")
    args = ap.parse_args()

    if args.cookie:
        from roku_smarthome.client import parse_cookie_header
        cookies = parse_cookie_header(args.cookie)
        if "ks.session" not in cookies:
            print("ERROR: no ks.session cookie in the provided header", file=sys.stderr)
            sys.exit(2)
        cookie_header = args.cookie
    else:
        # try the file the roku-smarthome CLI saves
        import pathlib, os
        p = pathlib.Path(os.path.expanduser("~/.config/roku-smarthome/cookies.json"))
        if not p.exists():
            print("No cookie. Pass --cookie '<Cookie header>' or run: roku-smarthome login", file=sys.stderr)
            sys.exit(2)
        data = json.loads(p.read_text())
        cookie_header = data.get("cookie") or data.get("Cookie") or "; ".join(f"{k}={v}" for k, v in data.items())

    data = http_get(LEAVES_URL, cookie_header)
    leaves = data.get("leaves") or data.get("data") or data
    print(json.dumps(leaves, indent=2)[:4000])

    # summarize cameras
    items = leaves if isinstance(leaves, list) else leaves.get("memberLeaves", [])
    def walk(xs, depth=0):
        for x in xs:
            name = x.get("name") or x.get("displayName")
            typ = x.get("type") or x.get("leafType")
            print("  " * depth + f"- {name} [{typ}] id={x.get('id') or x.get('leafId')} "
                  f"online={x.get('online')} model={x.get('model')}")
            if x.get("memberLeaves"):
                walk(x["memberLeaves"], depth + 1)
    print("\n=== DEVICES ===")
    walk(items)

if __name__ == "__main__":
    main()

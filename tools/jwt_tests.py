#!/usr/bin/env python3
"""Decode/crack tests on the signaling JWT: alg, kid, signature structure."""
import json, base64, sys

def b64d(s):
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s)

tok = sys.argv[1]
h, p, sig = tok.split(".")
header = json.loads(b64d(h))
payload = json.loads(b64d(p))
sig_bytes = b64d(sig)
print("header:", header)
print("payload:", payload)
print("sig bytes:", len(sig_bytes), "bytes =", len(sig_bytes)*8, "bits")
print("alg:", header["alg"], "| kid:", header["kid"])
# RS256 = RSA PKCS1v1.5 + SHA256. Key ID "Q-20260401-1775063126" suggests key rotation 2026-04-01.
# 256-bit sig => RSA-2048. Not forgeable.

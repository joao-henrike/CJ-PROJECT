#!/usr/bin/env python3
"""Verify the effective public Compose contract without starting any tunnel."""
import json
import sys

cfg = json.load(sys.stdin)
services = cfg["services"]
assert set(services) == {"public-showcase", "cloudflared"}
assert set(cfg["networks"]) == {"showcase_net", "tunnel_egress"}
assert cfg["networks"]["showcase_net"]["internal"] is True
assert not cfg["networks"]["tunnel_egress"].get("internal", False)
for name, item in services.items():
    assert not item.get("ports") and not item.get("privileged"), name
    assert not item.get("network_mode") and not item.get("env_file"), name
    assert not item.get("environment") and not item.get("secrets"), name
    assert item["read_only"] and "ALL" in item["cap_drop"], name
    assert item["user"] not in {"0", "0:0", "root"}, name
    assert "no-new-privileges:true" in item["security_opt"], name
assert set(services["public-showcase"]["networks"]) == {"showcase_net"}
tunnel = services["cloudflared"]
assert set(tunnel["networks"]) == {"showcase_net", "tunnel_egress"}
assert not tunnel.get("volumes")
assert tunnel["profiles"] == ["public"]
assert tunnel["command"] == ["tunnel", "--no-autoupdate", "--url", "http://public-showcase:8080"]
mounts = services["public-showcase"]["volumes"]
allowed = {"/app/scripts/serve-public-showcase.py", "/app/public-showcase/index.html",
           "/app/assets/readme/cj-bank-master.svg", "/app/assets/readme/architecture.svg"}
assert len(mounts) == len(allowed)
assert {m["target"] for m in mounts} == allowed
assert all(m["type"] == "bind" and m["read_only"] and m["source"].endswith(m["target"][4:])
           for m in mounts)
print("PASS: isolated Compose publication contract")

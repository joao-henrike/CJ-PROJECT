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
showcase = services["public-showcase"]
assert not showcase.get("volumes")
assert showcase["build"]["dockerfile"] == "public-showcase/Dockerfile"
assert showcase["command"] == ["python", "-B", "/app/scripts/serve-public-showcase.py", "--container", "--port", "8080"]
print("PASS: isolated Compose publication contract")

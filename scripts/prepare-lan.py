#!/usr/bin/env python3
"""Validate explicit private LAN address and generate only a local TLS-edge config."""
import argparse
import ipaddress
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PRIVATE = tuple(ipaddress.ip_network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def select(ip, interfaces):
    addr = ipaddress.IPv4Address(ip)
    if not any(addr in net for net in PRIVATE):
        raise ValueError("Use an RFC1918 IPv4 assigned to the lab LAN.")
    matches = []
    for interface in interfaces:
        name = interface.get("ifname", "")
        if name.startswith(("lo", "docker", "br-", "veth", "tun", "tap", "wg", "tailscale")):
            continue
        for item in interface.get("addr_info", []):
            if item.get("family") == "inet" and item.get("local") == str(addr):
                subnet = ipaddress.IPv4Network(f"{addr}/{item['prefixlen']}", strict=False)
                if not any(subnet.subnet_of(net) for net in PRIVATE) or subnet.prefixlen < 16:
                    raise ValueError("Connected subnet must be private and /16 or narrower.")
                matches.append(subnet)
    if len(matches) != 1:
        raise ValueError("IP must be assigned to one non-Docker LAN interface.")
    return str(addr), str(matches[0])


def render(text, subnet):
    token = "    server_name _;"
    if text.count(token) != 1:
        raise ValueError("TLS-edge source changed; review LAN adaptation.")
    return text.replace(token, f"    server_name cjbank.com;\n"
                               f"    allow {subnet};\n"
                               "    deny all;\n"
                               '    if ($host != "cjbank.com") { return 421; }')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ip", nargs="?")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        sample = [{"ifname": "eth0", "addr_info": [{"family": "inet", "local": "192.168.10.20", "prefixlen": 24}]}]
        assert select("192.168.10.20", sample) == ("192.168.10.20", "192.168.10.0/24")
        for bad in ("8.8.8.8", "192.168.10.21", "127.0.0.1"):
            try:
                select(bad, sample)
            except ValueError:
                pass
            else:
                raise AssertionError("unexpected accepted address")
        result = render((ROOT / "apps/tls-edge/nginx.conf").read_text(), "192.168.10.0/24")
        assert "allow 192.168.10.0/24;" in result and "deny all;" in result and "server_name cjbank.com;" in result
        print("PASS: LAN address validation and nginx contract")
        return
    if not args.ip:
        parser.error("provide the IPv4 explicitly")
    interfaces = json.loads(subprocess.check_output(["ip", "-j", "-4", "addr", "show"], text=True))
    ip, subnet = select(args.ip, interfaces)
    path = ROOT / "infra/.local-ca/lan-nginx.conf"
    content = render((ROOT / "apps/tls-edge/nginx.conf").read_text(), subnet)
    path.write_text(content)
    path.chmod(0o644)
    print(ip, subnet)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)

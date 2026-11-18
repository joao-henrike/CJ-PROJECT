#!/usr/bin/env python3
"""Serve only the isolated, read-only CJ BANK academic showcase.

Never forwards requests to the private banking application or its APIs.
No credentials, user input, cookies, database access, or dynamic file serving.
"""
from __future__ import annotations

import argparse
import http.client
import os
from pathlib import Path
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "/": ("public-showcase/index.html", "text/html; charset=utf-8"),
    "/brand.svg": ("assets/readme/cj-bank-master.svg", "image/svg+xml"),
    "/architecture.svg": ("assets/readme/architecture.svg", "image/svg+xml"),
}


def make_server(port: int, bind: str = "127.0.0.1") -> HTTPServer:
    # Preload only explicitly approved files; no path construction from requests.
    resources = {}
    for route, (name, mime) in FILES.items():
        p = ROOT / name
        if p.is_symlink() or p.resolve() != p or not p.is_file():
            raise RuntimeError("Invalid showcase asset: " + name)
        data = p.read_bytes()
        if len(data) > 2_000_000:
            raise RuntimeError("Showcase asset exceeds size limit: " + name)
        resources[route] = (data, mime)

    class Handler(BaseHTTPRequestHandler):
        server_version = "CJBankShowcase"
        sys_version = ""
        def setup(self):
            self.request.settimeout(5)
            super().setup()
        def log_message(self, *_args):
            # Do not retain visitor IPs, headers or query strings.
            pass
        def reply(self, status, data, mime, body=True):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Robots-Tag", "noindex, nofollow")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.send_header("Connection", "close")
            self.end_headers()
            if body:
                self.wfile.write(data)
            self.close_connection = True
        def read_only(self, body=True):
            resource = resources.get(self.path)
            if resource is None:
                self.reply(404, b"Not found\n", "text/plain", body)
            else:
                self.reply(200, *resource, body)
        def do_GET(self):
            self.read_only()
        def do_HEAD(self):
            self.read_only(False)
        def reject(self):
            self.reply(405, b"Method not allowed\n", "text/plain")
        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_CONNECT = do_TRACE = reject

    return HTTPServer((bind, port), Handler)


def check():
    with make_server(0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            cases = [
                ("GET", "/", 200), ("HEAD", "/", 200),
                ("GET", "/brand.svg", 200), ("GET", "/architecture.svg", 200),
                ("GET", "/api/auth/health", 404), ("GET", "/login.html", 404),
                ("GET", "/cadastro.html", 404), ("GET", "/metrics", 404),
                ("GET", "/grafana", 404), ("GET", "/.env", 404),
                ("GET", "/infra/.env", 404), ("GET", "/../.env", 404),
                ("GET", "/%2e%2e/.env", 404), ("GET", "/?data=1", 404),
                ("POST", "/", 405), ("CONNECT", "127.0.0.1:3306", 405),
            ]
            for method, path, expected in cases:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    conn.request(method, path)
                    res = conn.getresponse()
                    body = res.read()
                    if res.status != expected:
                        raise AssertionError(f"{method} {path}: {res.status}, expected {expected}")
                    if res.getheader("Cache-Control") != "no-store":
                        raise AssertionError("missing no-store")
                    if method == "GET" and path == "/" and b"fict" not in body:
                        raise AssertionError("missing academic disclosure")
                finally:
                    conn.close()
            print(f"PASS: {len(cases)} showcase route/security checks")
        finally:
            server.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--local", action="store_true")
    modes.add_argument("--container", action="store_true",
                       help="serve on the isolated Docker network; never publish host ports")
    modes.add_argument("--publish", action="store_true",
                       help="publish ONLY the isolated showcase using cloudflared")
    parser.add_argument("--port", type=int, default=18787)
    args = parser.parse_args()
    if args.check:
        check()
        return
    if os.geteuid() == 0:
        parser.error("run as an ordinary user, not sudo")
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    executable = shutil.which("cloudflared") if args.publish else None
    if args.publish and not executable:
        parser.error("install cloudflared from https://developers.cloudflare.com/tunnel/downloads/")
    if args.publish and any((Path.home() / ".cloudflared" / name).exists()
                            for name in ("config.yaml", "config.yml")):
        parser.error("existing Cloudflare config found; use a separately configured Quick Tunnel environment without changing your existing config")
    check()
    bind = "0.0.0.0" if args.container else "127.0.0.1"
    with make_server(args.port, bind) as server:
        print(f"CJ BANK showcase: http://{bind}:{server.server_port}", flush=True)
        print("Read-only academic site; no private services are forwarded.", flush=True)
        if not args.publish:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            return
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        proc = None
        try:
            print("The temporary HTTPS URL ending in trycloudflare.com appears below.", flush=True)
            proc = subprocess.Popen([executable, "tunnel", "--no-autoupdate",
                                     "--url", f"http://127.0.0.1:{server.server_port}"])
            returncode = proc.wait()
            if returncode:
                raise SystemExit(returncode)
        except KeyboardInterrupt:
            pass
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            server.shutdown()
            thread.join()
            print("Showcase stopped.", flush=True)


if __name__ == "__main__":
    main()

"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "../../..");
const mobile = path.resolve(__dirname, "..");
const { resolveApiBaseUrl } = require("../api-endpoint");
const { buildPaymentTag, parsePaymentTag } = require("../banking-logic");

test("fail closed on HTTP and malformed API origins", () => {
  assert.equal(resolveApiBaseUrl("https://127.0.0.1:8443/"), "https://127.0.0.1:8443");
  assert.equal(resolveApiBaseUrl("https://192.168.1.50:8443"), "https://192.168.1.50:8443");
  for (const url of ["http://localhost:8080", "ftp://localhost", "",
    "https://u:p@localhost", "https://localhost/path", "https://localhost/?secret=1",
    "https://localhost/#frag", "bad string"]) {
    assert.throws(() => resolveApiBaseUrl(url), url);
  }
});

test("mobile retains every critical backend integration and confirmation", () => {
  const src = fs.readFileSync(path.join(mobile, "App.js"), "utf8");
  for (const route of ["/api/auth/login", "/api/auth/signup", "/api/accounts/me",
    "/api/accounts/cards", "/api/accounts/cards/payments", "/api/payments/create",
    "/api/pix/keys", "/api/pix/transfers", "/api/accounts/transfers"]) {
    assert.ok(src.includes(route), "Missing endpoint: " + route);
  }
  for (const route of ["/api/auth/signup/start", "/api/auth/signup/verify", "/api/auth/signup/resend"]) {
    assert.ok(src.includes(route), "Missing verified email signup route: " + route);
  }
  assert.ok(!src.includes('request("/api/auth/signup",'), "Legacy signup must not bypass email verification");
  assert.ok(src.includes("signupChallengeId"));
  assert.ok(src.includes('setSignupCode(v.replace(/\\D/g, "").slice(0, 6))'));
  assert.ok(src.includes("NfcManager.isSupported()"));
  assert.ok(src.includes("NfcManager.ndefHandler.writeNdefMessage(bytes)"));
  assert.ok(src.includes("Idempotency-Key"));
  assert.ok(src.includes('kind: "nfc"'));
  assert.ok(src.includes("NfcTech.Ndef"));
  assert.ok(src.includes("Confirmar e pagar"));
  assert.ok(src.includes("onPress: () => payNfc(payment)"));
  assert.ok(src.includes("AccessibilityInfo.isReduceMotionEnabled()"));
  assert.ok(!src.includes('useState("teste123")'));
});

test("NDEF payment remains a fictitious, validated operation", () => {
  const fixture = buildPaymentTag({ amountCents: 1250, merchant: "Loja Teste", requestId: "NFC-1" });
  const decoded = parsePaymentTag(fixture);
  assert.equal(decoded.amountCents, 1250);
  assert.equal(decoded.destination, "BILLERS-0");
  assert.equal(decoded.merchant, "Loja Teste");
});

test("Android only trusts user-installed CA in debug builds", () => {
  const cfg = JSON.parse(fs.readFileSync(path.join(mobile, "app.json"), "utf8"));
  assert.ok(cfg.expo.plugins.includes("./plugins/withCjNetworkSecurity"));
  assert.ok(cfg.expo.plugins.some(x => Array.isArray(x) && x[0] === "react-native-nfc-manager"));
  const src = fs.readFileSync(path.join(mobile, "plugins/withCjNetworkSecurity.js"), "utf8");
  assert.ok(src.includes("<debug-overrides>"));
  assert.ok(src.includes('src="user"'));
  assert.ok(src.includes('cleartextTrafficPermitted="false"'));
  assert.ok(src.includes('cleartextTrafficPermitted="true"'));
  assert.ok(src.includes('app", "src", "debug", "res", "xml"'));
  assert.ok(src.includes('app", "src", "main", "res", "xml"'));
  assert.ok(src.includes('usesCleartextTraffic"] = "false"'));
});

test("Compose HTTPS overlay removes host HTTP and mounts only server key", () => {
  const overlay = fs.readFileSync(path.join(root, "infra/docker-compose.https.yml"), "utf8");
  assert.match(overlay, /ports:\s*!override \[\]/);
  assert.match(overlay, /tls-edge:/);
  assert.ok(!overlay.includes("ca.key"));
  const proxy = fs.readFileSync(path.join(root, "apps/tls-edge/nginx.conf"), "utf8");
  assert.ok(proxy.includes("listen 443 ssl"));
  assert.ok(proxy.includes("ssl_protocols TLSv1.2 TLSv1.3"));
  assert.ok(fs.readFileSync(path.join(root, ".gitignore"), "utf8").includes("infra/.local-ca/"));
});

test("WAN Quick Tunnel and Expo live entirely inside the Compose project", () => {
  const overlay = fs.readFileSync(path.join(root, "infra/docker-compose.wan.yml"), "utf8");
  assert.match(overlay, /cloudflared:/);
  assert.match(overlay, /image: cloudflare\/cloudflared:/);
  assert.match(overlay, /profiles: \["wan"\]/);
  assert.match(overlay, /https:\/\/tls-edge:443/);
  assert.match(overlay, /--origin-server-name\s*\n\s*- cjbank\.com/);
  assert.match(overlay, /--origin-ca-pool/);
  assert.match(overlay, /\.local-ca\/ca\.crt:/);
  assert.match(overlay, /ports: \[\]/);
  assert.ok(!overlay.includes("no-tls-verify"));
  assert.ok(!overlay.includes("server.key"));
  assert.ok(!overlay.includes("ca.key"));
  const start = fs.readFileSync(path.join(root, "scripts/start-cjbank-quick-tunnel.sh"), "utf8");
  assert.ok(start.includes("up -d --no-deps cloudflared"));
  assert.ok(!start.includes("command -v cloudflared"));
  assert.ok(start.includes("openssl verify -CAfile"));
  const mobileStart = fs.readFileSync(path.join(root, "scripts/start-cjbank-mobile-wan.sh"), "utf8");
  assert.ok(mobileStart.includes("EXPO_PUBLIC_API_URL"));
  assert.ok(mobileStart.includes("EXPO_PACKAGER_PROXY_URL"));
  assert.ok(mobileStart.includes("up -d --no-deps --force-recreate cloudflared-metro"));
  assert.ok(mobileStart.includes("up -d --no-deps --force-recreate mobile"));
  assert.ok(mobileStart.includes("exp+cj-bank-mobile://?__expo_url="));
  const expoStart = fs.readFileSync(path.join(mobile, "start-expo.sh"), "utf8");
  assert.ok(expoStart.includes("CJ_MOBILE_CLOUDFLARE"));
  assert.ok(expoStart.includes("CJ_MOBILE_TUNNEL"));
  assert.ok(expoStart.indexOf("CJ_MOBILE_CLOUDFLARE") < expoStart.indexOf("CJ_MOBILE_TUNNEL"));
  assert.match(overlay, /cloudflared-metro:/);
  assert.match(overlay, /http:\/\/mobile:8081/);
  assert.match(overlay, /profiles: \["expo-wan"\]/);
  assert.match(overlay, /CJ_MOBILE_CLOUDFLARE: "1"/);
  assert.match(overlay, /EXPO_PACKAGER_PROXY_URL:/);
  assert.ok(!mobileStart.includes("expo login"));
  const stop = fs.readFileSync(path.join(root, "scripts/stop-cjbank-quick-tunnel.sh"), "utf8");
  assert.ok(stop.includes("stop cloudflared cloudflared-metro"));
  assert.ok(!stop.includes("down -v"));
});

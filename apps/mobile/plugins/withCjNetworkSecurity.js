"use strict";
/**
 * Expo config plugin: no cleartext in Android builds.
 * Only DEBUG builds trust user-installed CAs and permit local Metro HTTP.
 * RELEASE uses system roots and prohibits cleartext. Banking API stays HTTPS.
 */
const fs = require("node:fs");
const path = require("node:path");
const { withAndroidManifest, withDangerousMod, AndroidConfig } = require("expo/config-plugins");

const RELEASE_XML = `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
  <base-config cleartextTrafficPermitted="false">
    <trust-anchors><certificates src="system"/></trust-anchors>
  </base-config>
</network-security-config>
`;

// Debug ONLY: Expo Metro/Dev Client needs HTTP for live reload. Banking API
// URL validation remains HTTPS-only, even in development builds.
const DEBUG_XML = `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
  <base-config cleartextTrafficPermitted="true">
    <trust-anchors><certificates src="system"/></trust-anchors>
  </base-config>
  <debug-overrides>
    <trust-anchors><certificates src="user"/></trust-anchors>
  </debug-overrides>
</network-security-config>
`;

module.exports = function withCjNetworkSecurity(config) {
  config = withAndroidManifest(config, (config) => {
    const app = AndroidConfig.Manifest.getMainApplicationOrThrow(config.modResults);
    app.$["android:usesCleartextTraffic"] = "false";
    app.$["android:networkSecurityConfig"] = "@xml/cj_network_security_config";
    return config;
  });
  return withDangerousMod(config, ["android", async (config) => {
    const directory = path.join(config.modRequest.platformProjectRoot,
      "app", "src", "main", "res", "xml");
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(path.join(directory, "cj_network_security_config.xml"), RELEASE_XML);
    const debugDirectory = path.join(config.modRequest.platformProjectRoot,
      "app", "src", "debug", "res", "xml");
    fs.mkdirSync(debugDirectory, { recursive: true });
    fs.writeFileSync(path.join(debugDirectory, "cj_network_security_config.xml"), DEBUG_XML);
    return config;
  }]);
};

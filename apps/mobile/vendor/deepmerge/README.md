# Local security-patched deepmerge

This downstream package is based on upstream deepmerge 4.3.1 (MIT). Version 4.3.2-cj.1
identifies the local patch; it is not an upstream release.

The patch rejects own __proto__ keys by name while copying both target and source objects.
It closes the target-shape bypass described by GHSA-gcqx-w48m-w2h4 / CVE-2026-93753.
Regression cases live in test/security.test.cjs.

Provenance: https://github.com/TehShrike/deepmerge/tree/v4.3.1
Upstream patch proposal: https://github.com/TehShrike/deepmerge/pull/274
Advisory: https://github.com/advisories/GHSA-gcqx-w48m-w2h4

Remove this fork when upstream publishes a release with the security fix and the updated
release passes the project's tests.

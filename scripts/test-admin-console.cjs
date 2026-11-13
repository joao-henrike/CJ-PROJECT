'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const pub = path.resolve(__dirname, '../apps/frontend/public');
const html = fs.readFileSync(path.join(pub,'admin.html'),'utf8');
const css = fs.readFileSync(path.join(pub,'assets/css/admin.css'),'utf8');
const js = fs.readFileSync(path.join(pub,'assets/js/admin.js'),'utf8');
const py = fs.readFileSync(path.resolve(__dirname,'../apps/backend/accounts-api/accounts_api/admin.py'),'utf8');
for(const required of ['/assets/css/admin.css','/assets/js/admin.js','id="stepupForm"',
    'id="lookupForm"','id="supervisorPanel"','id="auditPanel"','id="message"']){
  assert.ok(html.includes(required),'admin.html is missing: '+required);
}
for(const route of ['/me','/lookup','/step-up','/unfreeze-requests/{case_id}/decision']){
  assert.ok(py.includes('"' + route + '"'),'API route not found: '+route);
}
assert.ok(js.includes("sessionStorage.getItem('bankToken')"));
assert.ok(!js.includes('innerHTML'),'Rendering of API responses must use textContent');
assert.ok(!/localStorage/.test(js));
assert.ok(!/document\.cookie\s*=/.test(js));
assert.ok(css.includes('prefers-reduced-motion:reduce'));
assert.ok(py.includes('if int(case["requested_by"]) == user.user_id'));
assert.ok(py.includes('r.enabled=1'));
assert.ok(py.includes('m.transaction_mfa_enabled=1'));
assert.ok(!/balance_cents|document_id|password_hash|FROM transactions/i.test(py));
console.log('PASS: manager dashboard, MFA, RBAC and privacy contract');

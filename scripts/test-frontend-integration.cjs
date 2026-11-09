'use strict';

const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');

const root = process.cwd();
const read = (file) => readFileSync(path.join(root, file), 'utf8');
const publicDir = 'apps/frontend/public';
const pages = ['login', 'cadastro', 'dashboard', 'conta', 'transferencias', 'pagamentos', 'pix', 'perfil'];

const landing = read(publicDir + '/index.html');
assert.match(landing, /<title>CJ Bank/);
assert.match(landing, /href="\/app\.html"/);
assert.match(landing, /href="\/cadastro\.html"/);
assert.match(landing, /CJ-PROJECT/);
assert.match(landing, /data-landing-version="cjbank-2026-11-v2"/);
assert.match(landing, /Um banco digital para explorar/);
assert.match(landing, /id="experiencia"/);
assert.match(landing, /id="seguranca"/);
assert.match(landing, /id="tecnologia"/);
assert.match(landing, /class="cards"/);
assert.match(landing, /data:image\/jpeg;base64,/);
assert.doesNotMatch(landing, /href=["']#["']/);
console.log('OK: landing CJ Bank redesenhada, branding e acessos reais.');

const cssBase = read(publicDir + '/assets/css/base.css');
const core = read(publicDir + '/assets/js/core.js');
assert.match(cssBase, /--blue-900:/);
assert.match(cssBase, /\[hidden\]/);
assert.match(core, /Authorization: 'Bearer '/);
assert.match(core, /X-Transaction-TOTP/);
assert.match(core, /askTransactionMfa/);
assert.match(core, /window\.CJBank = Object\.freeze/);

for (const screen of pages) {
  const html = read(publicDir + '/' + screen + '.html');
  const js = read(publicDir + '/assets/js/' + screen + '.js');
  const css = read(publicDir + '/assets/css/' + screen + '.css');

  assert.match(html, /<title>CJ Bank/);
  assert.ok(html.includes('assets/css/base.css'), screen + ': shared tokens stylesheet missing');
  assert.ok(html.includes('assets/css/' + screen + '.css'), screen + ': page stylesheet missing');
  assert.ok(html.includes('assets/js/core.js'), screen + ': shared API script missing');
  assert.ok(html.includes('assets/js/' + screen + '.js'), screen + ': page script missing');
  assert.ok(html.includes('assets/images/logo.png'), screen + ': logo missing');
  assert.ok(html.indexOf('assets/js/core.js') < html.indexOf('assets/js/' + screen + '.js'),
    screen + ': shared API must load before page script');
  assert.doesNotMatch(html, /href=["']\/?dashboard["']/i, screen + ': dashboard route must use .html');
  assert.doesNotMatch(html, /href=["']#["']/i, screen + ': dead placeholder link');
  assert.doesNotMatch(html, /Banco Exemplo|Banco Aurora/i, screen + ': stale identity');
  assert.ok(css.length > 100, screen + ': stylesheet unexpectedly empty');
  assert.ok(js.length > 100, screen + ': script unexpectedly empty');
}
console.log('OK: eight pages keep correct CSS, JS, branding, logo and navigation.');

assert.match(read(publicDir + '/cadastro.html'), /id="fullName"/);
assert.match(read(publicDir + '/pagamentos.html'), /id="simulatedBillerName"/);
assert.match(read(publicDir + '/pagamentos.html'), /id="simulatedPaymentAmount"/);
assert.doesNotMatch(read(publicDir + '/assets/js/pagamentos.js'), /addSimulationFields/);
console.log('OK: essential fields exist in semantic HTML.');

const contracts = {
  'login.js': ['/api/auth/login', '/api/auth/health'],
  'cadastro.js': ['/api/auth/signup'],
  'dashboard.js': ["window.CJBank.api('/accounts/me')", 'transactions?limit=10'],
  'conta.js': ["api('/accounts/me')", "api('/accounts/transactions?limit=100')", "$$('.receipt-row', modal)"],
  'transferencias.js': ["api('/accounts/lookup/'", "api('/accounts/transfers'"],
  'pagamentos.js': ["api('/payments/create',", 'Pagamento fictício'],
  'pix.js': ["api('/accounts/lookup/'", "api('/accounts/pix/transfers'"],
  'perfil.js': ["api('/accounts/me')", "api('/accounts/pix/keys')", "api('/auth/password',"]
};
for (const [script, tokens] of Object.entries(contracts)) {
  const js = read(publicDir + '/assets/js/' + script);
  for (const token of tokens) {
    assert.ok(js.includes(token), script + ': lost integration contract: ' + token);
  }
}
for (const page of ['transferencias', 'pagamentos', 'pix']) {
  const html = read(publicDir + '/' + page + '.html');
  const js = read(publicDir + '/assets/js/' + page + '.js');
  assert.ok(html.includes('id="mfaModal"') && html.includes('id="mfaCode"'), page + ': MFA input missing');
  assert.doesNotMatch(js, /window\.prompt\(/, page + ': use the existing MFA dialog');
  assert.match(js, /window\.CJBank\.api/, page + ': use shared API');
}
console.log('OK: backend integration and transaction MFA contracts retained.');

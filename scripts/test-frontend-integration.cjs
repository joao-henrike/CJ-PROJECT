'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const path = require('node:path');

const root = process.cwd();

// Git blob hashes from the source files in branch Tiago. This test makes
// accidental visual edits to the *unchanged historical* screens or logo fail CI.
// cadastro.html is intentionally excluded: the verified-email signup adds a third step.
// login.html and login.css are intentionally revised: see the layout contracts below.
const preservedFiles = {
  'dashboard.html': 'fa8d775b35240c26b6ea6d80e3134908bf55c6a3',
  'conta.html': 'd76736bf8a5600702864046ea19b4d75d862e724',
  'transferencias.html': '0af1eff93e0b33bc7b9c216bc06a875458b83727',
  'pagamentos.html': 'f8b80ab338121bff64848cfe08908319388caebf',
  'pix.html': '5bdb6fed01a7e52cd10142c2e1dad698fecfef58',
  'perfil.html': '08084f342c2df7240e34057d31017a8d50e4a67e',
  'assets/css/cadastro.css': '77d0e6d71780acdc60554395155098a207694174',
  'assets/css/dashboard.css': 'd0006d2c12b3eb97dcc2cc80a80ea1a0c7c0fc74',
  'assets/css/conta.css': '65cffc01c7cec260d31665ff261d0102366c6cf4',
  'assets/css/transferencias.css': '9e3e1a9659fad3ae3e0066c1cd4ad41a9c1c2cd3',
  'assets/css/pagamentos.css': '71c9b35996451ec07935bb3f2ace9bedf399217d',
  'assets/css/pix.css': '343b7d269e8e61635065d55b86ff2c6bbf811722',
  'assets/css/perfil.css': '62eeadb8782a3ffc5e1807e05365129dfe195038',
  'assets/images/logo.png': 'b03a7a5355c47d4e344fbda9345c4f78076bd4b8',
};

function gitBlobSha(bytes) {
  const header = Buffer.from(`blob ${bytes.length}\0`, 'utf8');
  return createHash('sha1').update(header).update(bytes).digest('hex');
}

for (const [relativePath, expectedSha] of Object.entries(preservedFiles)) {
  const bytes = readFileSync(path.join(root, 'apps/frontend/public', relativePath));
  // Permit only the two documented, additive motion includes in HTML files.
  // All other content must remain byte-identical to the original Tiago screen.
  const originalText = bytes.toString('utf8');
  const originalEol = originalText.includes('\r\n') ? '\r\n' : '\n';
  const originalBytes = relativePath.endsWith('.html')
    ? Buffer.from(originalText
        .replace('<link rel="stylesheet" href="assets/css/motion.css">' + originalEol, '')
        .replace('<script src="assets/js/motion.js" defer></script>' + originalEol, ''), 'utf8')
    : bytes;
  assert.equal(
    gitBlobSha(originalBytes),
    expectedSha,
    `Original Tiago source changed: apps/frontend/public/${relativePath}`,
  );
}
console.log(`OK: ${Object.keys(preservedFiles).length} original Tiago HTML/CSS/image files remain byte-identical.`);

const loginHtml = readFileSync(path.join(root, 'apps/frontend/public/login.html'), 'utf8');
const loginCss = readFileSync(path.join(root, 'apps/frontend/public/assets/css/login.css'), 'utf8');
const loginJs = readFileSync(path.join(root, 'apps/frontend/public/assets/js/login.js'), 'utf8');
assert.ok(!/security-info|Ambiente seguro/.test(loginHtml), 'Removed security block must not return');
const loginPanel = loginHtml.match(/<section\s+class="login-container"[\s\S]*?<\/section>/)?.[0];
const loginBanner = loginHtml.match(/<aside\s+class="login-banner"[\s\S]*?<\/aside>/)?.[0];
assert.ok(loginPanel && loginBanner, 'Login must preserve both panels');
assert.ok(loginPanel.includes('class="login-wordmark"'), 'White panel uses the text wordmark');
assert.ok(!/<img\b/i.test(loginPanel), 'White login panel must not contain a PNG or other image');
assert.ok(loginBanner.includes('assets/images/logo.png'), 'Blue banner retains its original logo');
assert.ok(loginPanel.includes('© 2026 CJ BANK'), 'Login footer retains the CJ BANK identity');
for (const id of ['loginForm', 'cpf', 'senha', 'togglePassword', 'loginButton', 'firstAccess', 'mfaModal', 'messageModal']) {
  assert.ok(loginHtml.includes('id="' + id + '"'), 'Login must preserve ' + id);
}
assert.match(loginCss, /\.google-login-button\[hidden\]\s*\{\s*display:\s*none;/);
assert.match(loginCss, /\.login-form \.field-error:empty/);
assert.match(loginJs, /googleLink\.className = 'login-button google-login-button'/);
assert.ok(!loginJs.includes('googleLink.style.display'), 'Google action must respect hidden state');
assert.ok(loginJs.includes("googleLink.href = '/api/auth/google'"));
console.log('OK: login layout retains existing controls, OAuth visibility and removes the security block.');

const newSignupHtml = readFileSync(path.join(root, 'apps/frontend/public/cadastro.html'), 'utf8');
for (const token of ['id="email"', 'id="phone"', 'id="stepEmailVerification"', 'id="emailCode"',
                     'id="verifyEmailCode"', 'id="resendEmailCode"']) {
  assert.ok(newSignupHtml.includes(token), 'Cadastros com email verificavel exigem ' + token);
}
console.log('OK: cadastro possui email, telefone opcional e codigo OTP.');

const screens = ['login', 'cadastro', 'dashboard', 'conta', 'transferencias', 'pagamentos', 'pix', 'perfil'];
for (const screen of screens) {
  const html = readFileSync(path.join(root, `apps/frontend/public/${screen}.html`), 'utf8');
  assert.ok(html.includes(`assets/css/${screen}.css`), `${screen}.html must keep its original stylesheet`);
  assert.ok(html.includes(`assets/js/${screen}.js`), `${screen}.html must load its screen JavaScript`);
  assert.ok(html.includes('assets/images/logo.png'), `${screen}.html must load the original logo`);
}
console.log('OK: all eight screens reference their matching CSS and JavaScript assets.');

const contracts = {
  'login.js': ['/api/auth/login', '/api/auth/health'],
  'cadastro.js': ['/api/auth/signup/start', '/api/auth/signup/verify', '/api/auth/signup/resend'],
  'dashboard.js': ['/api/accounts/me', '/api/accounts/transactions?limit=10'],
  'conta.js': ["api('/accounts/me')", "api('/accounts/transactions?limit=100')", "$$('.receipt-row', modal)"],
  'transferencias.js': ["api('/accounts/lookup/'", "api('/accounts/transfers'"],
  'pagamentos.js': ["api('/payments/create',", 'Pagamento fictício'],
  'pix.js': ["api('/accounts/lookup/'", "api('/accounts/pix/transfers'"],
  'perfil.js': ["api('/accounts/me')", "api('/accounts/pix/keys')", "api('/auth/password',"],
};

for (const [script, expectedTokens] of Object.entries(contracts)) {
  const contents = readFileSync(path.join(root, 'apps/frontend/public/assets/js', script), 'utf8');
  for (const token of expectedTokens) {
    assert.ok(contents.includes(token), `${script} is missing integration contract: ${token}`);
  }
}
console.log('OK: all eight screen scripts retain their backend integration contracts.');

// Run new contracts inside existing CI without modifying workflow permissions.
require('./test-frontend-motion.cjs');
require('./test-admin-console.cjs');

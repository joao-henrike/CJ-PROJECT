'use strict';
/* Contract check: the shared motion layer never owns authentication/API logic. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../apps/frontend/public');
const files = [
  'index.html', 'app.html', 'login.html', 'cadastro.html',
  'dashboard.html', 'conta.html', 'pix.html', 'pagamentos.html',
  'transferencias.html', 'perfil.html'
];

for (const filename of files) {
  const html = fs.readFileSync(path.join(root, filename), 'utf8');
  assert.equal((html.match(/assets\/css\/motion\.css/g) || []).length, 1,
    filename + ': stylesheet esperado uma vez');
  assert.equal((html.match(/assets\/js\/motion\.js/g) || []).length, 1,
    filename + ': script esperado uma vez');
  assert.match(html, /<main\b/i, filename + ': sem main');
}
const motionCss = fs.readFileSync(path.join(root, 'assets/css/motion.css'), 'utf8');
const motionJs = fs.readFileSync(path.join(root, 'assets/js/motion.js'), 'utf8');
assert.match(motionCss, /prefers-reduced-motion:\s*reduce/);
assert.match(motionCss, /\.motion-reveal\.is-visible/);
assert.match(motionJs, /IntersectionObserver/);
assert.match(motionJs, /requestAnimationFrame/);
assert.doesNotMatch(motionJs, /fetch\(|localStorage|sessionStorage|XMLHttpRequest/);
console.log('PASS: motion layer ligada a 10 páginas; acessibilidade e isolamento verificados.');

const loginCss = fs.readFileSync(path.join(root, 'assets/css/login.css'), 'utf8');
const loginMotion = loginCss.split('CJ BANK — MICROINTERAÇÕES DO LOGIN')[1]
  ?.split('ACESSIBILIDADE / REDUÇÃO DE MOVIMENTO')[0];
assert.ok(loginMotion, 'Login-specific motion must remain isolated');
assert.match(loginMotion, /prefers-reduced-motion:\s*no-preference/);
assert.match(loginMotion, /prefers-reduced-motion:\s*reduce/);
assert.match(loginMotion, /@keyframes cj-login-enter/);
assert.match(loginMotion, /@keyframes cj-login-banner-enter/);
assert.match(loginMotion, /@keyframes cj-login-ring-settle/);
assert.match(loginMotion, /#loginButton:disabled #loginSpinner:not\(\[hidden\]\)/);
assert.doesNotMatch(loginMotion, /\binfinite\b|\bwill-change\s*:/);
assert.match(loginMotion, /\.login-container\.motion-reveal\s*\{\s*opacity:\s*1;/);
console.log('PASS: login motion finite, accessible and isolated from authentication.');

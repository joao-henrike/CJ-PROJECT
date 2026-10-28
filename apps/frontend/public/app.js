'use strict';

/* =========================================================================
   Banco Aurora — cliente do app
   Rotas: #/inicio #/transferir #/pagar #/extrato #/perfil #/comprovante/:id
   ========================================================================= */

const ROUTES = ['inicio', 'conta', 'transferir', 'pix', 'pagar', 'extrato', 'perfil', 'comprovante'];
const PAGE_SIZE = 10;

const state = {
  token: sessionStorage.getItem('bankToken') || null,
  customerName: sessionStorage.getItem('bankCustomerName') || null,
  statement: { offset: 0, total: 0, kind: '' },
  pendingTransfer: null,
  pendingPayment: null,
};

const el = (id) => document.getElementById(id);

/* ------------------------------ utilidades ------------------------------ */

const newIdempotencyKey = () => crypto.randomUUID();

const centsToBRL = (c) => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

function brlInputToCents(value) {
  const n = parseFloat(String(value).replace(',', '.'));
  return Number.isFinite(n) ? Math.round(n * 100) : NaN;
}

const fmtShort = (iso) =>
  new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

const fmtLong = (iso) =>
  new Date(iso).toLocaleString('pt-BR', { day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' });

function showMsg(id, text, kind) {
  const box = el(id);
  box.textContent = text;
  box.className = `msg show ${kind}`;
}
const clearMsg = (id) => { el(id).className = 'msg'; };

/* --------------------------------- API ---------------------------------- */

async function api(path, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  let res;
  try {
    res = await fetch(path, { ...options, headers });
  } catch {
    throw new Error('não foi possível conectar ao servidor');
  }

  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(body.error || `erro ${res.status}`);
    err.status = res.status;
    throw err;
  }
  return body;
}

/* ------------------------------- sessão --------------------------------- */

function enterApp() {
  el('login-view').classList.add('hidden');
  el('app-view').classList.remove('hidden');
  const nameEl = el('customer-name-desk');
  if (nameEl) nameEl.textContent = state.customerName || '';
  if (!location.hash) location.hash = '#/inicio';
  handleRoute();
  refreshBalance();
}

function showLogin() {
  el('app-view').classList.add('hidden');
  el('login-view').classList.remove('hidden');
}

function logout() {
  state.token = null;
  state.customerName = null;
  state.pendingTransfer = null;
  state.pendingPayment = null;
  sessionStorage.removeItem('bankToken');
  sessionStorage.removeItem('bankCustomerName');
  showLogin();
}

/** Sessão expirada em qualquer chamada → volta ao login. */
function handleAuthError(err) {
  if (err.status === 401) { logout(); return true; }
  return false;
}

/* ----------------------------- roteamento -------------------------------- */

function parseHash() {
  const raw = (location.hash || '').replace(/^#\//, '').trim();
  const [name, param] = raw.split('/');
  return ROUTES.includes(name) ? { name, param } : { name: 'inicio', param: undefined };
}

function handleRoute() {
  const { name, param } = parseHash();

  ROUTES.forEach((r) => el(`view-${r}`).classList.toggle('hidden', r !== name));
  document.querySelectorAll('[data-route]').forEach((a) => {
    a.classList.toggle('active', a.dataset.route === name);
  });
  window.scrollTo(0, 0);

  if (name === 'inicio') loadRecent();
  if (name === 'conta') loadAccount();
  if (name === 'pix') loadPixKeys();
  if (name === 'extrato') loadStatement();
  if (name === 'perfil') loadProfile();
  if (name === 'comprovante') loadReceipt(param);
  if (name === 'transferir') resetTransferForm();
}

window.addEventListener('hashchange', () => { if (state.token) handleRoute(); });

/* -------------------------------- saldo ---------------------------------- */

async function refreshBalance() {
  try {
    const account = await api('/api/accounts/balance/me');
    el('balance-value').textContent = centsToBRL(account.balanceCents);
    el('account-number').textContent = `Conta ${account.accountNumber}`;
  } catch (err) { handleAuthError(err); }
}

/* ----------------------------- transações -------------------------------- */

function txLabel(tx) {
  if (tx.kind === 'payment') return 'Pagamento de conta';
  return tx.direction === 'out' ? 'Transferência enviada' : 'Transferência recebida';
}

function renderTxList(container, items) {
  container.innerHTML = '';

  if (!items.length) {
    const p = document.createElement('p');
    p.className = 'empty';
    p.textContent = 'Nenhuma movimentação por aqui ainda.';
    container.appendChild(p);
    return;
  }

  for (const tx of items) {
    const failed = tx.status === 'failed';

    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'row';
    row.addEventListener('click', () => { location.hash = `#/comprovante/${tx.id}`; });

    const dot = document.createElement('span');
    dot.className = `dot ${failed ? 'failed' : tx.direction}`;

    const main = document.createElement('div');
    main.className = 'tx-main';

    const title = document.createElement('p');
    title.className = 'tx-title';
    title.textContent = txLabel(tx);

    const meta = document.createElement('p');
    meta.className = 'tx-meta';
    const parts = [fmtShort(tx.createdAt)];
    if (tx.counterparty) parts.push(tx.counterparty);
    if (failed) parts.push(tx.failureReason === 'saldo_insuficiente' ? 'não concluída · saldo insuficiente' : 'não concluída');
    meta.textContent = parts.join(' · ');

    main.append(title, meta);

    const amount = document.createElement('span');
    amount.className = `tx-amount ${failed ? 'failed' : tx.direction}`;
    amount.textContent = `${tx.direction === 'in' ? '+' : '−'} ${centsToBRL(tx.amountCents)}`;

    row.append(dot, main, amount);

    const li = document.createElement('li');
    li.appendChild(row);
    container.appendChild(li);
  }
}

async function loadRecent() {
  try {
    const data = await api('/api/accounts/transactions?limit=5');
    renderTxList(el('recent-tx'), data.items);
  } catch (err) {
    if (!handleAuthError(err)) el('recent-tx').innerHTML = '<p class="empty">Não foi possível carregar as movimentações.</p>';
  }
}

async function loadStatement() {
  const { offset, kind } = state.statement;
  try {
    const data = await api(`/api/accounts/transactions?limit=${PAGE_SIZE}&offset=${offset}${kind ? `&kind=${kind}` : ''}`);
    state.statement.total = data.total;
    renderTxList(el('statement-tx'), data.items);

    const from = data.total === 0 ? 0 : offset + 1;
    const to = Math.min(offset + PAGE_SIZE, data.total);
    el('page-count').textContent = data.total ? `${from}–${to} de ${data.total}` : '';
    el('prev-page').disabled = offset === 0;
    el('next-page').disabled = offset + PAGE_SIZE >= data.total;
  } catch (err) {
    if (!handleAuthError(err)) el('statement-tx').innerHTML = '<p class="empty">Não foi possível carregar o extrato.</p>';
  }
}

/* ----------------------------- comprovante ------------------------------- */

function kv(term, value, isBadge) {
  const wrap = document.createElement('div');
  wrap.className = 'kv';
  const dt = document.createElement('dt');
  dt.textContent = term;
  const dd = document.createElement('dd');
  if (isBadge) {
    const b = document.createElement('span');
    b.className = `badge ${isBadge}`;
    b.textContent = value;
    dd.appendChild(b);
  } else {
    dd.textContent = value;
  }
  wrap.append(dt, dd);
  return wrap;
}

async function loadReceipt(id) {
  const box = el('receipt-body');
  box.innerHTML = '<p class="empty" style="border:none">Carregando…</p>';

  if (!id) { box.innerHTML = '<p class="empty" style="border:none">Comprovante não encontrado.</p>'; return; }

  try {
    const tx = await api(`/api/accounts/transactions/${encodeURIComponent(id)}`);
    const failed = tx.status === 'failed';
    box.innerHTML = '';

    const top = document.createElement('div');
    top.className = 'top';

    const badge = document.createElement('span');
    badge.className = `badge ${failed ? 'fail' : 'ok'}`;
    badge.textContent = failed ? 'NÃO CONCLUÍDA' : 'CONCLUÍDA';

    const amount = document.createElement('p');
    amount.className = `amount ${failed ? '' : 'gold'}`;
    amount.textContent = centsToBRL(tx.amountCents);

    const kind = document.createElement('p');
    kind.style.cssText = 'color:var(--muted);font-size:13.5px;margin:0';
    kind.textContent = tx.kind === 'payment' ? 'Pagamento de conta' : 'Transferência';

    top.append(badge, amount, kind);

    const dl = document.createElement('dl');
    dl.style.margin = '0';
    dl.appendChild(kv('De', `${tx.from.holderName} · ${tx.from.accountNumber}`));
    dl.appendChild(kv('Para', `${tx.to.holderName} · ${tx.to.accountNumber}`));
    dl.appendChild(kv('Data', fmtLong(tx.createdAt)));
    dl.appendChild(kv('Identificador', `#${tx.id}`));
    if (failed) {
      dl.appendChild(kv('Motivo', tx.failureReason === 'saldo_insuficiente' ? 'Saldo insuficiente' : (tx.failureReason || '—')));
    }

    box.append(top, dl);
  } catch (err) {
    if (!handleAuthError(err)) {
      box.innerHTML = `<p class="empty" style="border:none">${err.status === 404 ? 'Comprovante não encontrado.' : 'Não foi possível carregar o comprovante.'}</p>`;
    }
  }
}


/* ------------------------- conta / Pix ------------------------- */

async function loadAccount() {
  const box = el('account-details');
  box.replaceChildren();
  try {
    const me = await api('/api/accounts/me');
    const rows = [
      ['Titular', me.fullName],
      ['Documento', me.documentId || '—'],
      ['Número da conta', me.account?.accountNumber || '—'],
      ['Saldo disponível', centsToBRL(me.account?.balanceCents || 0)],
      ['Situação', me.account?.status === 'active' ? 'Ativa' : (me.account?.status || '—')],
      ['Cliente desde', me.customerSince ? new Date(me.customerSince).toLocaleDateString('pt-BR') : '—'],
    ];
    for (const [label, value] of rows) {
      const row = document.createElement('div');
      const dt = document.createElement('dt');
      const dd = document.createElement('dd');
      dt.textContent = label;
      dd.textContent = String(value);
      row.append(dt, dd);
      box.appendChild(row);
    }
    const statement = await api('/api/accounts/transactions?limit=5');
    renderTxList(el('account-recent-tx'), statement.items || []);
  } catch (err) {
    if (!handleAuthError(err)) {
      const row = document.createElement('div');
      row.textContent = 'Não foi possível carregar os dados da conta.';
      box.appendChild(row);
    }
  }
}

async function loadPixKeys() {
  try {
    const data = await api('/api/accounts/pix/keys');
    renderManagedPixKeys(data.items || []);
  } catch (err) {
    if (!handleAuthError(err)) showMsg('pix-key-msg', err.message || 'Não foi possível carregar as chaves Pix.', 'err');
  }
}

function renderManagedPixKeys(keys) {
  const container = el('manage-pix-keys-list');
  container.replaceChildren();
  if (!keys.length) {
    const p = document.createElement('p');
    p.className = 'empty';
    p.textContent = 'Nenhuma chave Pix cadastrada.';
    container.appendChild(p);
    return;
  }
  for (const key of keys) {
    const li = document.createElement('li');
    li.style.cssText = 'display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 0;';
    const info = document.createElement('div');
    const value = document.createElement('p');
    value.className = 'tx-title';
    value.textContent = key.value;
    const meta = document.createElement('p');
    meta.className = 'tx-meta';
    meta.textContent = `${({cpf:'CPF',email:'E-mail',random:'Aleatória'})[key.type] || key.type} · criada em ${fmtShort(key.createdAt)}`;
    info.append(value, meta);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'ghost';
    remove.textContent = 'Excluir';
    remove.addEventListener('click', async () => {
      remove.disabled = true;
      try {
        await api(`/api/accounts/pix/keys/${encodeURIComponent(key.id)}`, { method: 'DELETE' });
        showMsg('pix-key-msg', 'Chave Pix excluída.', 'ok');
        await loadPixKeys();
      } catch (err) {
        if (!handleAuthError(err)) showMsg('pix-key-msg', err.message || 'Não foi possível excluir a chave.', 'err');
      } finally {
        remove.disabled = false;
      }
    });
    li.append(info, remove);
    container.appendChild(li);
  }
}

el('pix-transfer-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  clearMsg('pix-transfer-msg');
  const pixKey = el('pix-dest-key').value.trim();
  const amountCents = brlInputToCents(el('pix-transfer-amount').value);
  if (!pixKey || !Number.isInteger(amountCents) || amountCents <= 0) {
    showMsg('pix-transfer-msg', 'Informe uma chave Pix e um valor válido.', 'err');
    return;
  }
  const button = event.currentTarget.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const result = await api('/api/accounts/pix/transfers', {
      method: 'POST',
      headers: { 'Idempotency-Key': newIdempotencyKey() },
      body: JSON.stringify({ pixKey, amountCents }),
    });
    event.currentTarget.reset();
    refreshBalance();
    location.hash = `#/comprovante/${result.transactionId}`;
  } catch (err) {
    if (!handleAuthError(err)) showMsg('pix-transfer-msg', err.message || 'Não foi possível realizar o Pix.', 'err');
  } finally {
    button.disabled = false;
  }
});

el('pix-key-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  clearMsg('pix-key-msg');
  const button = event.currentTarget.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    await api('/api/accounts/pix/keys', {
      method: 'POST',
      body: JSON.stringify({ keyType: el('pix-key-type').value }),
    });
    event.currentTarget.reset();
    showMsg('pix-key-msg', 'Chave Pix cadastrada.', 'ok');
    await loadPixKeys();
  } catch (err) {
    if (!handleAuthError(err)) showMsg('pix-key-msg', err.message || 'Não foi possível cadastrar a chave Pix.', 'err');
  } finally {
    button.disabled = false;
  }
});

/* -------------------------------- perfil --------------------------------- */

async function loadProfile() {
  try {
    const me = await api('/api/accounts/me');
    const dl = el('profile-list');
    dl.innerHTML = '';
    const rows = [
      ['Titular', me.fullName],
      ['Documento', me.documentId],
      ['Conta', me.account.accountNumber],
      ['Saldo', centsToBRL(me.account.balanceCents)],
      ['Cliente desde', new Date(me.customerSince).toLocaleDateString('pt-BR')],
    ];
    for (const [k, v] of rows) {
      const wrap = document.createElement('div');
      const dt = document.createElement('dt'); dt.textContent = k;
      const dd = document.createElement('dd'); dd.textContent = v;
      wrap.append(dt, dd);
      dl.appendChild(wrap);
    }
    const sit = document.createElement('div');
    const dt = document.createElement('dt'); dt.textContent = 'Situação';
    const dd = document.createElement('dd');
    const b = document.createElement('span');
    b.className = 'badge ok';
    b.textContent = me.account.status === 'active' ? 'ATIVA' : String(me.account.status).toUpperCase();
    dd.appendChild(b);
    sit.append(dt, dd);
    dl.appendChild(sit);

    renderPixKeys(me.pixKeys || []);
  } catch (err) { handleAuthError(err); }
}

const PIX_TYPE_LABEL = { cpf: 'CPF', email: 'E-mail', random: 'Aleatória' };

function renderPixKeys(keys) {
  const container = el('pix-keys-list');
  container.innerHTML = '';

  if (!keys.length) {
    const p = document.createElement('p');
    p.className = 'empty';
    p.textContent = 'Nenhuma chave Pix cadastrada.';
    container.appendChild(p);
    return;
  }

  for (const k of keys) {
    const li = document.createElement('li');
    li.style.cssText = 'display:flex;align-items:center;justify-content:space-between;padding:15px 0;';
    const left = document.createElement('div');
    const title = document.createElement('p');
    title.className = 'tx-title';
    title.textContent = k.value;
    const meta = document.createElement('p');
    meta.className = 'tx-meta';
    meta.textContent = PIX_TYPE_LABEL[k.type] || k.type;
    left.append(title, meta);
    li.appendChild(left);
    container.appendChild(li);
  }
}

/* ------------------------- transferir (2 etapas) -------------------------- */

function resetTransferForm() {
  el('transfer-form').classList.remove('hidden');
  el('transfer-confirm').classList.add('hidden');
  clearMsg('transfer-msg');
  clearMsg('confirm-msg');
}

el('transfer-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearMsg('transfer-msg');

  const destIdentifier = el('dest-account').value.trim();
  const amountCents = brlInputToCents(el('transfer-amount').value);
  if (!Number.isInteger(amountCents) || amountCents <= 0) {
    return showMsg('transfer-msg', 'Informe um valor válido.', 'err');
  }

  const btn = e.target.querySelector('button[type="submit"]');
  btn.disabled = true;
  try {
    // Confirma o destinatário antes de mostrar a etapa de confirmação.
    const dest = await api(`/api/accounts/lookup/${encodeURIComponent(destIdentifier)}`);
    state.pendingTransfer = { destIdentifier, amountCents, idempotencyKey: newIdempotencyKey() };
    el('confirm-amount').textContent = centsToBRL(amountCents);
    el('confirm-holder').textContent = dest.holderName;
    el('confirm-account').textContent = dest.accountNumber;
    el('transfer-form').classList.add('hidden');
    el('transfer-confirm').classList.remove('hidden');
  } catch (err) {
    if (!handleAuthError(err)) {
      showMsg('transfer-msg', err.status === 404 ? 'Conta de destino não encontrada.' : err.message, 'err');
    }
  } finally {
    btn.disabled = false;
  }
});

el('confirm-back').addEventListener('click', resetTransferForm);

el('confirm-send').addEventListener('click', async () => {
  if (!state.pendingTransfer) return;
  clearMsg('confirm-msg');
  const btn = el('confirm-send');
  btn.disabled = true;
  try {
    const result = await api('/api/accounts/transfers', {
      method: 'POST',
      headers: { 'Idempotency-Key': state.pendingTransfer.idempotencyKey },
      body: JSON.stringify({
        destIdentifier: state.pendingTransfer.destIdentifier,
        amountCents: state.pendingTransfer.amountCents,
      }),
    });
    state.pendingTransfer = null;
    el('transfer-form').reset();
    refreshBalance();
    location.hash = `#/comprovante/${result.transactionId}`;
  } catch (err) {
    if (err.status && err.status < 500 && state.pendingTransfer) {
      state.pendingTransfer.idempotencyKey = newIdempotencyKey();
    }
    if (!handleAuthError(err)) showMsg('confirm-msg', err.message, 'err');
  } finally {
    btn.disabled = false;
  }
});

/* --------------------------------- pagar --------------------------------- */

el('payment-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearMsg('payment-msg');
  const amountCents = brlInputToCents(el('payment-amount').value);
  if (!Number.isInteger(amountCents) || amountCents <= 0) {
    return showMsg('payment-msg', 'Informe um valor válido.', 'err');
  }
  const billerName = el('biller-name').value.trim();
  if (!state.pendingPayment || state.pendingPayment.billerName !== billerName || state.pendingPayment.amountCents !== amountCents) {
    state.pendingPayment = { billerName, amountCents, idempotencyKey: newIdempotencyKey() };
  }
  const btn = e.target.querySelector('button[type="submit"]');
  btn.disabled = true;
  try {
    const result = await api('/api/payments/create', {
      method: 'POST',
      headers: { 'Idempotency-Key': state.pendingPayment.idempotencyKey },
      body: JSON.stringify({ billerName, amountCents }),
    });
    state.pendingPayment = null;
    el('payment-form').reset();
    refreshBalance();
    location.hash = `#/comprovante/${result.transactionId}`;
  } catch (err) {
    if (err.status && err.status < 500 && state.pendingPayment) {
      state.pendingPayment.idempotencyKey = newIdempotencyKey();
    }
    if (!handleAuthError(err)) showMsg('payment-msg', err.message, 'err');
  } finally {
    btn.disabled = false;
  }
});

/* ------------------------------- login ----------------------------------- */

el('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearMsg('login-msg');
  try {
    const data = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: el('username').value.trim(), password: el('password').value }),
    });
    state.token = data.token;
    state.customerName = data.customer.fullName;
    sessionStorage.setItem('bankToken', state.token);
    sessionStorage.setItem('bankCustomerName', state.customerName);
    el('login-form').reset();
    enterApp();
  } catch (err) {
    showMsg('login-msg', err.message, 'err');
  }
});

document.querySelectorAll('.logout-link').forEach((a) => a.addEventListener('click', logout));

/* ------------------------- filtros e paginação ---------------------------- */

document.querySelectorAll('.chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    document.querySelectorAll('.chip').forEach((c) => c.classList.remove('active'));
    chip.classList.add('active');
    state.statement.kind = chip.dataset.kind;
    state.statement.offset = 0;
    loadStatement();
  });
});

el('prev-page').addEventListener('click', () => {
  state.statement.offset = Math.max(0, state.statement.offset - PAGE_SIZE);
  loadStatement();
});

el('next-page').addEventListener('click', () => {
  if (state.statement.offset + PAGE_SIZE < state.statement.total) {
    state.statement.offset += PAGE_SIZE;
    loadStatement();
  }
});

/* --------------------------- cadastro / Google ---------------------------- */

el('show-signup').addEventListener('click', (e) => {
  e.preventDefault();
  clearMsg('login-msg');
  el('login-wrap').classList.add('hidden');
  el('signup-wrap').classList.remove('hidden');
});

el('show-login').addEventListener('click', (e) => {
  e.preventDefault();
  clearMsg('signup-msg');
  el('signup-wrap').classList.add('hidden');
  el('login-wrap').classList.remove('hidden');
});

el('signup-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  clearMsg('signup-msg');
  const btn = e.target.querySelector('button[type="submit"]');
  btn.disabled = true;
  try {
    const data = await api('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify({
        fullName: el('signup-fullname').value.trim(),
        documentId: el('signup-document').value.trim() || undefined,
        username: el('signup-username').value.trim(),
        password: el('signup-password').value,
      }),
    });
    state.token = data.token;
    state.customerName = data.customer.fullName;
    sessionStorage.setItem('bankToken', state.token);
    sessionStorage.setItem('bankCustomerName', state.customerName);
    el('signup-form').reset();
    enterApp();
  } catch (err) {
    showMsg('signup-msg', err.message, 'err');
  } finally {
    btn.disabled = false;
  }
});

/**
 * Depois do redirect do Google, o auth-service manda de volta pra
 * /app.html#token=...&name=... (sucesso) ou /app.html?oauth_error=... (falha).
 * Aqui a gente captura isso ANTES de decidir se mostra login ou app.
 */
function consumeOAuthRedirect() {
  if (location.hash.startsWith('#token=')) {
    const params = new URLSearchParams(location.hash.slice(1));
    const token = params.get('token');
    const name = params.get('name');
    if (token) {
      state.token = token;
      state.customerName = name || '';
      sessionStorage.setItem('bankToken', token);
      sessionStorage.setItem('bankCustomerName', state.customerName);
      history.replaceState(null, '', location.pathname);
      return true;
    }
  }

  const query = new URLSearchParams(location.search);
  const oauthError = query.get('oauth_error');
  if (oauthError) {
    const messages = {
      state_invalido: 'Sessão de login expirou, tente novamente.',
      falha_ao_autenticar: 'Não foi possível concluir o login com Google.',
    };
    showMsg('oauth-error-msg', messages[oauthError] || 'Login com Google cancelado ou indisponível.', 'err');
    history.replaceState(null, '', location.pathname);
  }
  return false;
}

/* ---------------------------- inicialização ------------------------------ */

function configureGoogleLogin() {
  const link = el('google-login-link');
  if (!link) return;
  fetch('/api/auth/health')
    .then((res) => res.ok ? res.json() : null)
    .then((health) => { link.style.display = health && health.googleOauth ? '' : 'none'; })
    .catch(() => { link.style.display = 'none'; });
}


/* Compatibilidade de rotas das oito telas legadas da branch Tiago.
   Todas usam a aplicação única e os endpoints reais do backend. */
const requestedScreen = new URLSearchParams(location.search).get('screen');
const screenRoutes = {
  dashboard: 'inicio',
  conta: 'conta',
  transferencias: 'transferir',
  pagamentos: 'pagar',
  pix: 'pix',
  perfil: 'perfil',
};
if (requestedScreen && screenRoutes[requestedScreen] && !location.hash) {
  location.hash = `#/${screenRoutes[requestedScreen]}`;
}

configureGoogleLogin();
const cameFromGoogle = consumeOAuthRedirect();
if (state.token) enterApp();
else showLogin();
if (requestedScreen === 'cadastro' && !state.token) {
  el('login-wrap').classList.add('hidden');
  el('signup-wrap').classList.remove('hidden');
}

'use strict';

const { randomUUID } = require('node:crypto');

const GATEWAY_URL = process.env.GATEWAY_URL || 'http://gateway';
const INTERVAL_MS = Number(process.env.REQUEST_INTERVAL_MS || 2500);

const TEST_USERS = ['cliente1', 'cliente2', 'cliente3', 'cliente4', 'cliente5'];
const ACCOUNT_NUMBERS = {
  cliente1: '00001-1',
  cliente2: '00002-2',
  cliente3: '00003-3',
  cliente4: '00004-4',
  cliente5: '00005-5',
};
const BILLERS = [
  'Companhia de Energia (fictícia)',
  'Companhia de Agua e Saneamento (fictícia)',
  'Provedor de Internet (fictício)',
  'Operadora de Telefonia (fictícia)',
];

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: 'load-generator',
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

function pick(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

function randomAmountCents(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

async function login(username, useWrongPassword) {
  const password = useWrongPassword ? 'senha_incorreta' : 'teste123';
  const res = await fetch(`${GATEWAY_URL}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  const body = await res.json().catch(() => ({}));
  return { ok: res.ok, body };
}

async function transfer(token, destIdentifier, amountCents) {
  const res = await fetch(`${GATEWAY_URL}/api/accounts/transfers`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      'Idempotency-Key': randomUUID(),
    },
    body: JSON.stringify({ destIdentifier, amountCents }),
  });
  return { ok: res.ok, body: await res.json().catch(() => ({})) };
}

async function pay(token, billerName, amountCents) {
  const res = await fetch(`${GATEWAY_URL}/api/payments/create`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      'Idempotency-Key': randomUUID(),
    },
    body: JSON.stringify({ billerName, amountCents }),
  });
  return { ok: res.ok, body: await res.json().catch(() => ({})) };
}

async function checkBalance(token) {
  const res = await fetch(`${GATEWAY_URL}/api/accounts/balance/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return { ok: res.ok };
}

async function cycle() {
  const username = pick(TEST_USERS);
  const simulateFailedLogin = Math.random() < 0.1; // ~10% de tentativas malsucedidas (KRI)

  const loginResult = await login(username, simulateFailedLogin);
  if (!loginResult.ok) {
    log('load_login', { username, result: 'failure', simulated: simulateFailedLogin });
    return;
  }
  log('load_login', { username, result: 'success' });

  const token = loginResult.body.token;
  const action = Math.random();

  if (action < 0.7) {
    const ownAccount = ACCOUNT_NUMBERS[username];
    const dest = pick(Object.values(ACCOUNT_NUMBERS).filter((a) => a !== ownAccount));
    const forceInsufficientFunds = Math.random() < 0.15; // gera falhas realistas de saldo
    const amountCents = forceInsufficientFunds
      ? randomAmountCents(5000000, 9000000)
      : randomAmountCents(500, 50000);
    const result = await transfer(token, dest, amountCents);
    log('load_transfer', { username, dest, amountCents, ok: result.ok, error: result.body.error });
  } else if (action < 0.9) {
    const biller = pick(BILLERS);
    const amountCents = randomAmountCents(2000, 30000);
    const result = await pay(token, biller, amountCents);
    log('load_payment', { username, biller, amountCents, ok: result.ok, error: result.body.error });
  } else {
    const result = await checkBalance(token);
    log('load_balance_check', { username, ok: result.ok });
  }
}

log('startup', { gatewayUrl: GATEWAY_URL, intervalMs: INTERVAL_MS });

cycle().catch((err) => log('load_cycle_error', { error: err.message, level: 'error' }));
setInterval(() => {
  cycle().catch((err) => log('load_cycle_error', { error: err.message, level: 'error' }));
}, INTERVAL_MS);

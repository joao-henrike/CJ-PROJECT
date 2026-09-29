'use strict';

const express = require('express');
const crypto = require('crypto');
const { Pool } = require('pg');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const client = require('prom-client');
const { OAuth2Client } = require('google-auth-library');

const SERVICE_NAME = 'auth-service';
const JWT_SECRET = process.env.JWT_SECRET;
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN || '1h';

// Login com Google e opcional: sem essas 3 variaveis, /google e
// /google/callback continuam existindo mas respondem 501 (nao configurado),
// em vez de derrubar o servico inteiro por falta de credencial OAuth.
const GOOGLE_CLIENT_ID = process.env.GOOGLE_CLIENT_ID || null;
const GOOGLE_CLIENT_SECRET = process.env.GOOGLE_CLIENT_SECRET || null;
const GOOGLE_CALLBACK_URL = process.env.GOOGLE_CALLBACK_URL || null;
const PORTAL_BASE_URL = process.env.PORTAL_BASE_URL || 'http://localhost:8080';
const GOOGLE_ENABLED = Boolean(GOOGLE_CLIENT_ID && GOOGLE_CLIENT_SECRET && GOOGLE_CALLBACK_URL);

if (!JWT_SECRET) {
  console.error(JSON.stringify({ level: 'fatal', service: SERVICE_NAME, event: 'startup_error', reason: 'JWT_SECRET nao definido' }));
  process.exit(1);
}

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: SERVICE_NAME,
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

if (!GOOGLE_ENABLED) {
  log('google_oauth_disabled', {
    level: 'warn',
    reason: 'GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET/GOOGLE_CALLBACK_URL ausentes — login com Google desativado ate serem configurados',
  });
}

const googleClient = GOOGLE_ENABLED
  ? new OAuth2Client({ clientId: GOOGLE_CLIENT_ID, clientSecret: GOOGLE_CLIENT_SECRET, redirectUri: GOOGLE_CALLBACK_URL })
  : null;

// ---------------------------------------------------------------------------
// Metricas Prometheus
// ---------------------------------------------------------------------------
const register = new client.Registry();
client.collectDefaultMetrics({ register, prefix: 'bank_process_' });

const httpRequestDuration = new client.Histogram({
  name: 'bank_http_request_duration_seconds',
  help: 'Duracao das requisicoes HTTP em segundos',
  labelNames: ['servico', 'rota', 'metodo', 'status'],
  buckets: [0.01, 0.05, 0.1, 0.3, 0.5, 1, 2, 5],
  registers: [register],
});

const httpRequestsTotal = new client.Counter({
  name: 'bank_http_requests_total',
  help: 'Total de requisicoes HTTP recebidas',
  labelNames: ['servico', 'rota', 'metodo', 'status'],
  registers: [register],
});

const loginAttemptsTotal = new client.Counter({
  name: 'bank_login_attempts_total',
  help: 'Total de tentativas de login, por resultado',
  labelNames: ['result'],
  registers: [register],
});

const signupsTotal = new client.Counter({
  name: 'bank_signups_total',
  help: 'Total de cadastros de novos clientes, por metodo e resultado',
  labelNames: ['provider', 'result'],
  registers: [register],
});

function metricsMiddleware(req, res, next) {
  const start = process.hrtime.bigint();
  res.on('finish', () => {
    const durationSec = Number(process.hrtime.bigint() - start) / 1e9;
    const rota = req.route ? req.route.path : req.path;
    const labels = { servico: SERVICE_NAME, rota, metodo: req.method, status: String(res.statusCode) };
    httpRequestDuration.observe(labels, durationSec);
    httpRequestsTotal.inc(labels);
  });
  next();
}

// ---------------------------------------------------------------------------
// Banco de dados
// ---------------------------------------------------------------------------
const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME,
  max: 10,
});

async function waitForDb(retries = 20, delayMs = 2000) {
  for (let attempt = 1; attempt <= retries; attempt++) {
    try {
      await pool.query('SELECT 1');
      log('db_connected', { attempt });
      return;
    } catch (err) {
      log('db_connect_retry', { attempt, error: err.message, level: 'warn' });
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  throw new Error('Nao foi possivel conectar ao banco apos varias tentativas');
}

// ---------------------------------------------------------------------------
// Validacao de CPF (algoritmo publico da Receita Federal — modulo 11)
// ---------------------------------------------------------------------------
function isValidCPF(rawCpf) {
  const cpf = String(rawCpf || '').replace(/\D/g, '');
  if (cpf.length !== 11 || /^(\d)\1{10}$/.test(cpf)) return false;

  const checkDigit = (slice) => {
    let sum = 0;
    let weight = slice.length + 1;
    for (const d of slice) {
      sum += Number(d) * weight;
      weight -= 1;
    }
    const remainder = sum % 11;
    return remainder < 2 ? 0 : 11 - remainder;
  };

  const d1 = checkDigit(cpf.slice(0, 9));
  const d2 = checkDigit(cpf.slice(0, 10));
  return d1 === Number(cpf[9]) && d2 === Number(cpf[10]);
}

// ---------------------------------------------------------------------------
// Provisionamento de um novo cliente (usado pelo /signup local E pelo
// primeiro login via Google). Cria customer + user + account numa unica
// transacao — atomico, mesmo cruzando os "dominios" que em producao
// poderiam ser servicos separados (ver docs/architecture.md).
// ---------------------------------------------------------------------------
async function provisionNewCustomer({ fullName, documentId, username, passwordHash, authProvider, googleSub, email }) {
  const dbClient = await pool.connect();
  try {
    await dbClient.query('BEGIN');

    const customerRes = await dbClient.query(
      'INSERT INTO customers (full_name, document_id) VALUES ($1, $2) RETURNING id',
      [fullName, documentId || null]
    );
    const customerId = customerRes.rows[0].id;

    const userRes = await dbClient.query(
      `INSERT INTO users (customer_id, username, password_hash, auth_provider, google_sub, email)
       VALUES ($1, $2, $3, $4, $5, $6) RETURNING id`,
      [customerId, username || null, passwordHash || null, authProvider, googleSub || null, email || null]
    );

    const seqRes = await dbClient.query("SELECT nextval('account_number_seq') AS n");
    const n = Number(seqRes.rows[0].n);
    const accountNumber = `${String(n).padStart(5, '0')}-${n % 10}`;
    await dbClient.query(
      'INSERT INTO accounts (customer_id, account_number, balance_cents) VALUES ($1, $2, 0)',
      [customerId, accountNumber]
    );

    await dbClient.query('COMMIT');
    return { userId: userRes.rows[0].id, customerId, fullName, accountNumber };
  } catch (err) {
    await dbClient.query('ROLLBACK');
    throw err;
  } finally {
    dbClient.release();
  }
}

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------
const app = express();
app.use(express.json());
app.use(metricsMiddleware);

app.get('/health', async (req, res) => {
  try {
    await pool.query('SELECT 1');
    res.json({ status: 'ok', service: SERVICE_NAME, googleOauth: GOOGLE_ENABLED });
  } catch (err) {
    res.status(503).json({ status: 'unhealthy', service: SERVICE_NAME, error: err.message });
  }
});

app.get('/metrics', async (req, res) => {
  res.set('Content-Type', register.contentType);
  res.end(await register.metrics());
});

app.post('/login', async (req, res) => {
  const { username, password } = req.body || {};
  const ip = req.headers['x-real-ip'] || req.ip;

  if (!username || !password) {
    log('login_attempt', { username: username || null, result: 'failure', reason: 'campos_ausentes', ip });
    loginAttemptsTotal.inc({ result: 'failure' });
    return res.status(400).json({ error: 'username e password sao obrigatorios' });
  }

  try {
    const { rows } = await pool.query(
      `SELECT u.id, u.password_hash, u.customer_id, c.full_name
         FROM users u
         JOIN customers c ON c.id = u.customer_id
        WHERE u.username = $1 AND u.auth_provider = 'local'`,
      [username]
    );
    const user = rows[0];
    const passwordOk = user && user.password_hash ? await bcrypt.compare(password, user.password_hash) : false;

    if (!user || !passwordOk) {
      log('login_attempt', { username, result: 'failure', reason: 'credenciais_invalidas', ip, level: 'warn' });
      loginAttemptsTotal.inc({ result: 'failure' });
      return res.status(401).json({ error: 'credenciais invalidas' });
    }

    const token = jwt.sign(
      { sub: user.id, customerId: user.customer_id, username },
      JWT_SECRET,
      { expiresIn: JWT_EXPIRES_IN }
    );

    log('login_attempt', { username, result: 'success', ip });
    loginAttemptsTotal.inc({ result: 'success' });
    res.json({ token, customer: { id: user.customer_id, fullName: user.full_name } });
  } catch (err) {
    log('login_error', { username, error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Cadastro de novo cliente (login local). Cria o titular, a conta (saldo
// zero) e a credencial numa unica transacao, e ja devolve um token (login
// automatico apos o cadastro).
app.post('/signup', async (req, res) => {
  const { fullName, documentId, username, password } = req.body || {};

  if (!fullName || !username || !password) {
    return res.status(400).json({ error: 'fullName, username e password sao obrigatorios' });
  }
  if (String(password).length < 8) {
    signupsTotal.inc({ provider: 'local', result: 'failure' });
    return res.status(400).json({ error: 'a senha deve ter no minimo 8 caracteres' });
  }
  if (documentId && !isValidCPF(documentId)) {
    signupsTotal.inc({ provider: 'local', result: 'failure' });
    return res.status(400).json({ error: 'CPF invalido' });
  }

  try {
    const dupUsername = await pool.query('SELECT id FROM users WHERE username = $1', [username]);
    if (dupUsername.rows[0]) {
      signupsTotal.inc({ provider: 'local', result: 'failure' });
      return res.status(409).json({ error: 'nome de usuario ja esta em uso' });
    }
    if (documentId) {
      const dupDoc = await pool.query('SELECT id FROM customers WHERE document_id = $1', [documentId]);
      if (dupDoc.rows[0]) {
        signupsTotal.inc({ provider: 'local', result: 'failure' });
        return res.status(409).json({ error: 'CPF ja cadastrado' });
      }
    }

    const passwordHash = await bcrypt.hash(password, 10);
    const created = await provisionNewCustomer({ fullName, documentId, username, passwordHash, authProvider: 'local' });

    const token = jwt.sign(
      { sub: created.userId, customerId: created.customerId, username },
      JWT_SECRET,
      { expiresIn: JWT_EXPIRES_IN }
    );

    signupsTotal.inc({ provider: 'local', result: 'success' });
    log('signup', { username, customerId: created.customerId, provider: 'local', result: 'success' });
    res.status(201).json({ token, customer: { id: created.customerId, fullName }, account: { accountNumber: created.accountNumber } });
  } catch (err) {
    signupsTotal.inc({ provider: 'local', result: 'failure' });
    log('signup_error', { username, error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// --------------------------- Login com Google -------------------------------
// Fluxo OAuth2 Authorization Code padrao. O "state" e um JWT de curta duracao
// (5 min) em vez de sessao/cookie — protege contra CSRF sem precisar de
// estado no servidor, consistente com o resto da API (100% stateless).

app.get('/google', (req, res) => {
  if (!GOOGLE_ENABLED) {
    return res.status(501).json({ error: 'login com Google nao configurado neste ambiente (faltam credenciais OAuth)' });
  }
  const state = jwt.sign({ purpose: 'oauth_state', nonce: crypto.randomBytes(8).toString('hex') }, JWT_SECRET, { expiresIn: '5m' });
  const url = googleClient.generateAuthUrl({
    scope: ['openid', 'email', 'profile'],
    state,
    prompt: 'select_account',
  });
  res.redirect(url);
});

app.get('/google/callback', async (req, res) => {
  if (!GOOGLE_ENABLED) {
    return res.status(501).json({ error: 'login com Google nao configurado neste ambiente' });
  }

  const { code, state, error: oauthError } = req.query;

  if (oauthError) {
    log('google_login', { result: 'failure', reason: String(oauthError), level: 'warn' });
    return res.redirect(`${PORTAL_BASE_URL}/app.html?oauth_error=${encodeURIComponent(String(oauthError))}`);
  }

  try {
    jwt.verify(state, JWT_SECRET);
  } catch {
    log('google_login', { result: 'failure', reason: 'state_invalido_ou_expirado', level: 'warn' });
    return res.redirect(`${PORTAL_BASE_URL}/app.html?oauth_error=state_invalido`);
  }

  try {
    const { tokens } = await googleClient.getToken({ code: String(code), redirect_uri: GOOGLE_CALLBACK_URL });
    const ticket = await googleClient.verifyIdToken({ idToken: tokens.id_token, audience: GOOGLE_CLIENT_ID });
    const payload = ticket.getPayload();
    const googleSub = payload.sub;
    const email = payload.email;
    const name = payload.name || email;

    let row = (
      await pool.query(
        `SELECT u.id, u.customer_id, c.full_name
           FROM users u JOIN customers c ON c.id = u.customer_id
          WHERE u.google_sub = $1`,
        [googleSub]
      )
    ).rows[0];

    let isNewAccount = false;
    if (!row) {
      const created = await provisionNewCustomer({ fullName: name, authProvider: 'google', googleSub, email });
      row = { id: created.userId, customer_id: created.customerId, full_name: created.fullName };
      isNewAccount = true;
    }

    const token = jwt.sign({ sub: row.id, customerId: row.customer_id, username: email }, JWT_SECRET, { expiresIn: JWT_EXPIRES_IN });

    if (isNewAccount) signupsTotal.inc({ provider: 'google', result: 'success' });
    log('google_login', { result: 'success', email, newAccount: isNewAccount });

    res.redirect(`${PORTAL_BASE_URL}/app.html#token=${encodeURIComponent(token)}&name=${encodeURIComponent(row.full_name)}`);
  } catch (err) {
    log('google_login_error', { error: err.message, level: 'error' });
    res.redirect(`${PORTAL_BASE_URL}/app.html?oauth_error=falha_ao_autenticar`);
  }
});

app.use((req, res) => {
  res.status(404).json({ error: 'rota nao encontrada' });
});

module.exports = { app, pool, waitForDb, SERVICE_NAME, isValidCPF, provisionNewCustomer };

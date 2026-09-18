'use strict';

const express = require('express');
const { Pool } = require('pg');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const client = require('prom-client');

const SERVICE_NAME = 'auth-service';
const JWT_SECRET = process.env.JWT_SECRET;
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN || '1h';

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

const app = express();
app.use(express.json());
app.use(metricsMiddleware);

app.get('/health', async (req, res) => {
  try {
    await pool.query('SELECT 1');
    res.json({ status: 'ok', service: SERVICE_NAME });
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
        WHERE u.username = $1`,
      [username]
    );
    const user = rows[0];
    const passwordOk = user ? await bcrypt.compare(password, user.password_hash) : false;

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

app.use((req, res) => {
  res.status(404).json({ error: 'rota nao encontrada' });
});

module.exports = { app, pool, waitForDb, SERVICE_NAME };

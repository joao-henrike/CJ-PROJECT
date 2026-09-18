'use strict';

const express = require('express');
const client = require('prom-client');

const SERVICE_NAME = 'payments-service';
const PORT = process.env.PORT || 3000;
const ACCOUNTS_API_URL = process.env.ACCOUNTS_API_URL || 'http://accounts-api:3000';
const BILLERS_ACCOUNT_NUMBER = process.env.BILLERS_ACCOUNT_NUMBER || 'BILLERS-0';

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: SERVICE_NAME,
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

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

const paymentsTotal = new client.Counter({
  name: 'bank_payments_total',
  help: 'Total de pagamentos processados, por status',
  labelNames: ['status'],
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
// App
// ---------------------------------------------------------------------------
const app = express();
app.use(express.json());
app.use(metricsMiddleware);

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: SERVICE_NAME });
});

app.get('/metrics', async (req, res) => {
  res.set('Content-Type', register.contentType);
  res.end(await register.metrics());
});

// O pagamento reaproveita o ledger do accounts-api: internamente e apenas
// uma transferencia da conta do cliente autenticado para a conta de sistema
// "BILLERS-0". O JWT do cliente e repassado sem alteracao — quem valida e
// aplica a regra de autorizacao continua sendo o accounts-api.
app.post('/create', async (req, res) => {
  const { billerName, amountCents } = req.body || {};
  const authHeader = req.headers.authorization;

  if (!authHeader) {
    paymentsTotal.inc({ status: 'failed' });
    return res.status(401).json({ error: 'token ausente' });
  }
  if (!billerName || !Number.isInteger(amountCents) || amountCents <= 0) {
    paymentsTotal.inc({ status: 'failed' });
    log('payment_attempt', { result: 'failed', reason: 'payload_invalido' });
    return res.status(400).json({ error: 'billerName e amountCents (inteiro positivo, em centavos) sao obrigatorios' });
  }

  try {
    const upstream = await fetch(`${ACCOUNTS_API_URL}/transfers`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: authHeader,
      },
      body: JSON.stringify({ destIdentifier: BILLERS_ACCOUNT_NUMBER, amountCents }),
    });

    const upstreamBody = await upstream.json();

    if (!upstream.ok) {
      paymentsTotal.inc({ status: 'failed' });
      log('payment_attempt', { billerName, amountCents, result: 'failed', reason: upstreamBody.error, level: 'warn' });
      return res.status(upstream.status).json({ error: upstreamBody.error || 'falha ao processar pagamento' });
    }

    paymentsTotal.inc({ status: 'success' });
    log('payment_attempt', {
      billerName, amountCents, result: 'success', transactionId: upstreamBody.transactionId,
    });
    res.status(201).json({ ...upstreamBody, billerName });
  } catch (err) {
    paymentsTotal.inc({ status: 'failed' });
    log('payment_error', { billerName, amountCents, error: err.message, level: 'error' });
    res.status(502).json({ error: 'accounts-api indisponivel' });
  }
});

app.use((req, res) => {
  res.status(404).json({ error: 'rota nao encontrada' });
});

app.listen(PORT, () => log('startup', { port: PORT }));

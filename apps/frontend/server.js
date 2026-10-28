'use strict';

const express = require('express');
const path = require('path');
const client = require('prom-client');

const SERVICE_NAME = 'frontend';
const PORT = process.env.PORT || 3000;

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

function metricsMiddleware(req, res, next) {
  const start = process.hrtime.bigint();
  res.on('finish', () => {
    const durationSec = Number(process.hrtime.bigint() - start) / 1e9;
    const rota = req.path.startsWith('/api') ? req.path : 'static';
    const labels = { servico: SERVICE_NAME, rota, metodo: req.method, status: String(res.statusCode) };
    httpRequestDuration.observe(labels, durationSec);
    httpRequestsTotal.inc(labels);
  });
  next();
}

const app = express();
app.use(metricsMiddleware);

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: SERVICE_NAME });
});

app.get('/metrics', async (req, res) => {
  res.set('Content-Type', register.contentType);
  res.end(await register.metrics());
});


/* Rotas compatíveis com as oito telas da branch Tiago.
   O frontend atual centraliza estado/sessão para evitar duplicar clientes de API. */
const screenAliases = {
  '/login.html': 'login',
  '/cadastro.html': 'cadastro',
  '/dashboard.html': 'dashboard',
  '/conta.html': 'conta',
  '/transferencias.html': 'transferencias',
  '/pagamentos.html': 'pagamentos',
  '/pix.html': 'pix',
  '/perfil.html': 'perfil',
};
for (const [route, screen] of Object.entries(screenAliases)) {
  app.get(route, (req, res) => res.redirect(302, `/app.html?screen=${screen}`));
}

app.use(express.static(path.join(__dirname, 'public')));

app.listen(PORT, () => log('startup', { port: PORT }));

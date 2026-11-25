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

// One initialized series per process, without recording a synthetic request.
const workloadRequestsTotal = new client.Counter({
  name: 'bank_http_workload_requests_total',
  help: 'Completed HTTP requests excluding health and metrics endpoints',
  labelNames: ['servico'],
  registers: [register],
});
workloadRequestsTotal.labels(SERVICE_NAME).inc(0);

function metricsMiddleware(req, res, next) {
  const start = process.hrtime.bigint();
  res.on('finish', () => {
    const durationSec = Number(process.hrtime.bigint() - start) / 1e9;
    const rota = req.path === '/health' ? '/health' : req.path === '/metrics' ? '/metrics' : 'static';
    const labels = { servico: SERVICE_NAME, rota, metodo: req.method, status: String(res.statusCode) };
    httpRequestDuration.observe(labels, durationSec);
    httpRequestsTotal.inc(labels);
    if (rota !== '/health' && rota !== '/metrics') workloadRequestsTotal.labels(SERVICE_NAME).inc();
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

// Browser cache for PUBLIC static assets only. HTML is always revalidated.
// Never cache API responses, login sessions, receipts or balances here.
const publicRoot = path.join(__dirname, 'public');
app.use(express.static(publicRoot, {
  etag: true,
  lastModified: true,
  maxAge: 0,
  setHeaders(res, file) {
    const relative = path.relative(publicRoot, file);
    if (relative.startsWith('assets' + path.sep) &&
        /\.(css|js|png|jpe?g|svg|webp|woff2?|ico)$/i.test(relative)) {
      res.setHeader('Cache-Control', 'public, max-age=300, must-revalidate');
    } else {
      res.setHeader('Cache-Control', 'no-cache');
    }
  },
}));

app.listen(PORT, () => log('startup', { port: PORT }));

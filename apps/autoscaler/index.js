'use strict';

/**
 * Auto-scaler real para o Banco Aurora.
 *
 * Não é um enfeite: a cada ciclo, consulta o Prometheus pela taxa de
 * requisições por segundo de cada serviço gerenciado, compara com o número
 * de réplicas atualmente no ar (consultado de verdade via `docker compose
 * ps`, não guardado em memória) e chama `docker compose ... up --scale`
 * de fato quando cruza os limiares configurados.
 *
 * Requer o socket do Docker montado (Docker-outside-of-Docker) e o CLI do
 * Docker + plugin compose instalados na imagem (ver Dockerfile). Só ajusta
 * réplicas de serviços cuja imagem já foi construída (nunca builda/rebuilda
 * — isso é intencional, ver README.md desta pasta).
 */

const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const execFileAsync = promisify(execFile);

const PROMETHEUS_URL = process.env.PROMETHEUS_URL || 'http://prometheus:9090';
const COMPOSE_PROJECT_DIR = process.env.COMPOSE_PROJECT_DIR || '/workspace/infra';
const COMPOSE_FILE = `${COMPOSE_PROJECT_DIR}/docker-compose.yml`;
const POLL_INTERVAL_MS = Number(process.env.POLL_INTERVAL_MS || 20000);
const SCALE_UP_RPS_PER_REPLICA = Number(process.env.SCALE_UP_RPS_PER_REPLICA || 5);
const SCALE_DOWN_RPS_PER_REPLICA = Number(process.env.SCALE_DOWN_RPS_PER_REPLICA || 1);

// "servico:min:max,servico:min:max" -> [{service,min,max}]
function parseServices(spec) {
  return String(spec || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
    .map((entry) => {
      const [service, min, max] = entry.split(':');
      return { service, min: Number(min), max: Number(max) };
    });
}

const MANAGED_SERVICES = parseServices(process.env.SERVICES);

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: 'autoscaler',
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

if (!MANAGED_SERVICES.length) {
  log('startup_error', { reason: 'SERVICES vazio ou mal formatado', level: 'fatal' });
  process.exit(1);
}

// ---------------------------------------------------------------------------
// Prometheus
// ---------------------------------------------------------------------------
async function queryPrometheus(promql) {
  const url = `${PROMETHEUS_URL}/api/v1/query?query=${encodeURIComponent(promql)}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`prometheus respondeu ${res.status}`);
  const body = await res.json();
  const result = body?.data?.result;
  if (!result || !result.length) return 0;
  return Number(result[0].value[1]);
}

async function currentRpsFor(service) {
  const promql = `sum(rate(bank_http_requests_total{servico="${service}"}[1m]))`;
  try {
    return await queryPrometheus(promql);
  } catch (err) {
    log('prometheus_query_error', { service, error: err.message, level: 'warn' });
    return null;
  }
}

// ---------------------------------------------------------------------------
// Docker Compose (via socket montado — Docker-outside-of-Docker)
// ---------------------------------------------------------------------------
async function currentReplicaCount(service) {
  try {
    const { stdout } = await execFileAsync('docker', [
      'compose', '-f', COMPOSE_FILE, '--project-directory', COMPOSE_PROJECT_DIR,
      'ps', '--format', 'json', service,
    ]);
    const lines = stdout.trim().split('\n').filter(Boolean);
    // docker compose ps --format json pode devolver 1 objeto por linha OU um array — trata os dois
    let count = 0;
    if (lines.length === 1 && lines[0].trim().startsWith('[')) {
      count = JSON.parse(lines[0]).length;
    } else {
      count = lines.length;
    }
    return count;
  } catch (err) {
    log('docker_ps_error', { service, error: err.message, level: 'warn' });
    return null;
  }
}

async function scaleTo(service, replicas) {
  log('scaling_action', { service, targetReplicas: replicas });
  try {
    await execFileAsync('docker', [
      'compose', '-f', COMPOSE_FILE, '--project-directory', COMPOSE_PROJECT_DIR,
      'up', '-d', '--scale', `${service}=${replicas}`, '--no-recreate', service,
    ], { timeout: 60_000 });
    log('scaling_success', { service, replicas });
    return true;
  } catch (err) {
    log('scaling_error', { service, error: err.message, level: 'error' });
    return false;
  }
}

// ---------------------------------------------------------------------------
// Ciclo principal
// ---------------------------------------------------------------------------
async function evaluate({ service, min, max }) {
  const [rps, replicas] = await Promise.all([currentRpsFor(service), currentReplicaCount(service)]);

  if (rps === null || replicas === null || replicas === 0) {
    log('evaluate_skip', { service, reason: 'sem dado de metrica ou replica', level: 'warn' });
    return;
  }

  const rpsPerReplica = rps / replicas;
  log('evaluate', { service, replicas, totalRps: Number(rps.toFixed(2)), rpsPerReplica: Number(rpsPerReplica.toFixed(2)), min, max });

  if (rpsPerReplica > SCALE_UP_RPS_PER_REPLICA && replicas < max) {
    await scaleTo(service, replicas + 1);
  } else if (rpsPerReplica < SCALE_DOWN_RPS_PER_REPLICA && replicas > min) {
    await scaleTo(service, replicas - 1);
  }
}

async function cycle() {
  for (const target of MANAGED_SERVICES) {
    await evaluate(target).catch((err) => log('evaluate_error', { service: target.service, error: err.message, level: 'error' }));
  }
}

log('startup', {
  services: MANAGED_SERVICES,
  pollIntervalMs: POLL_INTERVAL_MS,
  scaleUpThreshold: SCALE_UP_RPS_PER_REPLICA,
  scaleDownThreshold: SCALE_DOWN_RPS_PER_REPLICA,
});

cycle().catch((err) => log('cycle_error', { error: err.message, level: 'error' }));
setInterval(() => {
  cycle().catch((err) => log('cycle_error', { error: err.message, level: 'error' }));
}, POLL_INTERVAL_MS);

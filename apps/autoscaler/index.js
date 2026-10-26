'use strict';

/** Compose autoscaler: RPS for app metrics, CPU cores for Nginx proxies.
 * Requires Docker socket access, which is privileged; disabled by default. */
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const execFileAsync = promisify(execFile);
const PROMETHEUS_URL = process.env.PROMETHEUS_URL || 'http://prometheus:9090';
const COMPOSE_PROJECT_DIR = process.env.COMPOSE_PROJECT_DIR || '/workspace/infra';
const COMPOSE_FILE = COMPOSE_PROJECT_DIR + '/docker-compose.yml';
const POLL_INTERVAL_MS = Number(process.env.POLL_INTERVAL_MS || 20000);
const RPS_RATE_WINDOW = process.env.RPS_RATE_WINDOW || '2m';
const SCALE_UP_RPS_PER_REPLICA = Number(process.env.SCALE_UP_RPS_PER_REPLICA || 5);
const SCALE_DOWN_RPS_PER_REPLICA = Number(process.env.SCALE_DOWN_RPS_PER_REPLICA || 1);
const SCALE_UP_CPU_CORES_PER_REPLICA = Number(process.env.SCALE_UP_CPU_CORES_PER_REPLICA || 0.65);
const SCALE_DOWN_CPU_CORES_PER_REPLICA = Number(process.env.SCALE_DOWN_CPU_CORES_PER_REPLICA || 0.15);
const SCALE_UP_CONSECUTIVE_CYCLES = Number(process.env.SCALE_UP_CONSECUTIVE_CYCLES || 2);
const SCALE_DOWN_CONSECUTIVE_CYCLES = Number(process.env.SCALE_DOWN_CONSECUTIVE_CYCLES || 5);
const SCALE_COOLDOWN_MS = Number(process.env.SCALE_COOLDOWN_MS || 120000);

function parseServices(spec) {
  const seen = new Set();
  return String(spec || '').split(',').map((e) => e.trim()).filter(Boolean).map((entry) => {
    const parts = entry.split(':');
    if (parts.length !== 4) throw new Error('SERVICES usa servico:min:max:rps|cpu');
    const [service, minText, maxText, mode] = parts;
    const min = Number(minText), max = Number(maxText);
    if (!/^[a-z][a-z0-9-]*$/.test(service) || !Number.isInteger(min) || !Number.isInteger(max) || min < 1 || max < min || !['rps','cpu'].includes(mode)) throw new Error('configuracao invalida: ' + entry);
    if (seen.has(service)) throw new Error('servico duplicado: ' + service);
    seen.add(service); return { service, min, max, mode };
  });
}
const MANAGED_SERVICES = parseServices(process.env.SERVICES);
if (!MANAGED_SERVICES.length) { console.error(JSON.stringify({level:'fatal',service:'autoscaler',event:'startup_error',reason:'SERVICES vazio'})); process.exit(1); }
if (!/^\\d+[smh]$/.test(RPS_RATE_WINDOW)) throw new Error('RPS_RATE_WINDOW deve usar segundos, minutos ou horas, por exemplo 2m');
if (POLL_INTERVAL_MS < 5000 || SCALE_UP_RPS_PER_REPLICA <= SCALE_DOWN_RPS_PER_REPLICA || SCALE_UP_CPU_CORES_PER_REPLICA <= SCALE_DOWN_CPU_CORES_PER_REPLICA || SCALE_UP_CONSECUTIVE_CYCLES < 1 || SCALE_DOWN_CONSECUTIVE_CYCLES < 1 || SCALE_COOLDOWN_MS < 0) throw new Error('intervalo, thresholds ou cooldown invalidos');
const state = new Map(MANAGED_SERVICES.map(({service}) => [service,{above:0,below:0,lastScaleAt:0}]));
let cycleInProgress = false, stopping = false;
function log(event, fields = {}) { console.log(JSON.stringify({level:fields.level||'info',service:'autoscaler',event,timestamp:new Date().toISOString(),...fields})); }
async function queryPrometheus(promql) {
  const response = await fetch(PROMETHEUS_URL + '/api/v1/query?query=' + encodeURIComponent(promql), {signal:AbortSignal.timeout(5000)});
  if (!response.ok) throw new Error('Prometheus HTTP ' + response.status); const body = await response.json();
  if (body.status !== 'success') throw new Error('Prometheus query status nao e success');
  const result = body?.data?.result; if (!Array.isArray(result) || !result.length) return null;
  const value = Number(result[0].value[1]); if (!Number.isFinite(value)) throw new Error('metrica nao numerica'); return value;
}
async function metricsHealthy(service, mode) {
  const job = mode === 'rps' ? service : 'cadvisor';
  try { const up = await queryPrometheus('max(up{job="' + job + '"})'); return up !== null && up >= 1; }
  catch (err) { log('prometheus_health_error',{service,mode,error:err.message,level:'warn'}); return false; }
}
async function currentDemand(service, mode, replicas) {
  try {
    if (mode === 'rps') {
      const value = await queryPrometheus('sum(rate(bank_http_requests_total{servico="' + service + '"}[' + RPS_RATE_WINDOW + ']))');
      return value === null ? 0 : Math.max(0, value / Math.max(replicas, 1));
    }
    const value = await queryPrometheus('sum(rate(container_cpu_usage_seconds_total{container_label_com_docker_compose_service="' + service + '",image!=""}[2m]))');
    return value === null ? null : Math.max(0, value / Math.max(replicas, 1));
  } catch (err) { log('prometheus_metric_error',{service,mode,error:err.message,level:'warn'}); return null; }
}
async function currentReplicaCount(service) {
  try { const {stdout}=await execFileAsync('docker',['compose','-f',COMPOSE_FILE,'--project-directory',COMPOSE_PROJECT_DIR,'ps','--status','running','-q',service],{timeout:10000}); return stdout.trim().split(/\r?\n/).filter(Boolean).length; }
  catch(err) { log('docker_ps_error',{service,error:err.message,level:'warn'}); return null; }
}
async function scaleTo(service, replicas) {
  log('scaling_action',{service,targetReplicas:replicas});
  try { await execFileAsync('docker',['compose','-f',COMPOSE_FILE,'--project-directory',COMPOSE_PROJECT_DIR,'up','-d','--scale',service+'='+replicas,'--no-recreate',service],{timeout:60000});
    log('scaling_success',{service,replicas}); const s=state.get(service); if(s){s.lastScaleAt=Date.now();s.above=0;s.below=0;} return true;
  } catch(err) { log('scaling_error',{service,replicas,error:err.message,level:'error'}); return false; }
}
async function evaluate(target) {
  const {service,min,max,mode}=target, tracker=state.get(service);
  const replicas=await currentReplicaCount(service);
  if(replicas===null){tracker.above=0;tracker.below=0;log('evaluate_skip',{service,reason:'replicas indisponiveis',level:'warn'});return;}
  if(replicas<min){await scaleTo(service,min);return;}
  if(replicas>max){tracker.above=0;tracker.below=0;log('evaluate_skip',{service,reason:'replicas acima do maximo',replicas,max,level:'warn'});return;}
  if(!await metricsHealthy(service,mode)){tracker.above=0;tracker.below=0;log('evaluate_skip',{service,mode,reason:'fonte de metricas indisponivel',level:'warn'});return;}
  const demand=await currentDemand(service,mode,replicas);
  if(demand===null){tracker.above=0;tracker.below=0;log('evaluate_skip',{service,mode,reason:'metrica indisponivel; nao reduzir',level:'warn'});return;}
  const upThreshold=mode==='rps'?SCALE_UP_RPS_PER_REPLICA:SCALE_UP_CPU_CORES_PER_REPLICA;
  const downThreshold=mode==='rps'?SCALE_DOWN_RPS_PER_REPLICA:SCALE_DOWN_CPU_CORES_PER_REPLICA;
  const now=Date.now();log('evaluate',{service,mode,replicas,demandPerReplica:Number(demand.toFixed(3)),upThreshold,downThreshold,min,max});
  if(demand>upThreshold&&replicas<max){tracker.above++;tracker.below=0;if(tracker.above>=SCALE_UP_CONSECUTIVE_CYCLES&&now-tracker.lastScaleAt>=SCALE_COOLDOWN_MS)await scaleTo(service,Math.min(replicas+1,max));return;}
  if(demand<downThreshold&&replicas>min){tracker.below++;tracker.above=0;if(tracker.below>=SCALE_DOWN_CONSECUTIVE_CYCLES&&now-tracker.lastScaleAt>=SCALE_COOLDOWN_MS)await scaleTo(service,Math.max(replicas-1,min));return;}
  tracker.above=0;tracker.below=0;
}
async function cycle(){if(cycleInProgress||stopping)return;cycleInProgress=true;try{for(const target of MANAGED_SERVICES){if(stopping)break;await evaluate(target).catch(err=>log('evaluate_error',{service:target.service,error:err.message,level:'error'}));}}finally{cycleInProgress=false;}}
log('startup',{services:MANAGED_SERVICES,pollIntervalMs:POLL_INTERVAL_MS,rpsRateWindow:RPS_RATE_WINDOW,scaleUpConsecutiveCycles:SCALE_UP_CONSECUTIVE_CYCLES,scaleDownConsecutiveCycles:SCALE_DOWN_CONSECUTIVE_CYCLES,cooldownMs:SCALE_COOLDOWN_MS});
cycle().catch(err=>log('cycle_error',{error:err.message,level:'error'}));const timer=setInterval(()=>cycle().catch(err=>log('cycle_error',{error:err.message,level:'error'})),POLL_INTERVAL_MS);
function shutdown(){stopping=true;clearInterval(timer);log('shutdown');}process.on('SIGTERM',shutdown);process.on('SIGINT',shutdown);

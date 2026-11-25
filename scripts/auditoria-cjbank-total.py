#!/usr/bin/env python3
"""CJ BANK — auditoria local, stdlib only. No changes to the stack by default."""
import argparse
import base64
import collections
import datetime as dt
import hmac
import json
import math
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PARSER = argparse.ArgumentParser(description=__doc__)
PARSER.add_argument('--root', default='.', help='raiz do CJ-PROJECT')
PARSER.add_argument('--minutes', type=int, default=60, choices=range(15, 181), metavar='15..180')
PARSER.add_argument('--wait', type=int, default=90, help='limite de espera por scrapes')
PARSER.add_argument('--active-alert-test', action='store_true', help='Prometheus temporário; gera firing/resolved diagnósticos reais, sem parar serviços')
PARSER.add_argument('--report', default=None)
PARSER.add_argument('--reload-grafana-provisioning', action='store_true', help='Recarregar explicitamente dashboards versionados pela API administrativa local antes da auditoria Grafana')
PARSER.add_argument('--zabbix-only', action='store_true', help='Inventário detalhado do Zabbix sem repetir as demais verificações')
PARSER.add_argument('--apply-zabbix-scope', action='store_true', help='Aplicar escopo local explícito; exige --zabbix-only')
PARSER.add_argument('--zabbix-detail', action='store_true', help='Incluir IDs, herança, interfaces e dependências dos itens Zabbix')
ARGS = PARSER.parse_args()
if ARGS.apply_zabbix_scope and not ARGS.zabbix_only:
    PARSER.error('--apply-zabbix-scope exige --zabbix-only')
if ARGS.zabbix_only and ARGS.reload_grafana_provisioning:
    PARSER.error('--reload-grafana-provisioning não pode ser combinado com --zabbix-only')
if ARGS.zabbix_only and ARGS.active_alert_test:
    PARSER.error('--zabbix-only não pode ser combinado com --active-alert-test')
ROOT = Path(ARGS.root).expanduser().resolve()
if not (ROOT / 'infra/docker-compose.yml').is_file():
    sys.exit('Execute na raiz do CJ-PROJECT ou use --root ~/CJ-PROJECT')
os.chdir(ROOT)
REPORT = Path(ARGS.report or f'/tmp/cjbank-audit-{dt.datetime.now():%Y%m%d-%H%M%S}.txt').expanduser()
fd = os.open(REPORT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
OUT = os.fdopen(fd, 'w', encoding='utf-8', buffering=1)
COUNTS = collections.Counter()
ISSUES = []
ENV = {}
for line in (ROOT / 'infra/.env').read_text().splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, v = line.split('=', 1)
        ENV[k.strip()] = v.strip().strip('"\'')
PROJECT = ENV.get('COMPOSE_PROJECT_NAME') or 'cj-project'
P = 'http://127.0.0.1:9090'
G = 'http://127.0.0.1:3001'
L = 'http://127.0.0.1:3100'
A = 'http://127.0.0.1:9093'
Z = 'http://127.0.0.1:8082/api_jsonrpc.php'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))
DOCKER = ['docker']


def say(msg=''):
    print(msg, flush=True)
    OUT.write(str(msg) + '\n')


def status(kind, label, detail=''):
    COUNTS[kind] += 1
    say(f'[{kind}] {label}' + (f' | {detail}' if detail else ''))
    if kind in ('FAIL', 'REVIEW', 'GAP', 'SKIP'):
        ISSUES.append((kind, label))


def section(title, fn):
    say('\n===== ' + title + ' =====')
    try:
        fn()
    except Exception as e:
        status('FAIL', title, err(e))


def err(e):
    # Deliberately never emit HTTP bodies, command stderr, tokens, or raw logs.
    if isinstance(e, urllib.error.HTTPError):
        return f'HTTP {e.code}'
    if isinstance(e, subprocess.CalledProcessError):
        return f'process exit={e.returncode}'
    return type(e).__name__


def run(cmd, timeout=40, check=True, **kwargs):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=check, **kwargs)


def docker(*args, timeout=40, check=True):
    return run(DOCKER + list(args), timeout=timeout, check=check).stdout


def http(base, path='', params=None, body=None, headers=None, raw=False, timeout=25):
    url = base + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    hs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        hs['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=hs)
    with HTTP.open(req, timeout=timeout) as r:
        b = r.read()
    return b if raw else json.loads(b)


def api(base, path, params=None):
    d = http(base, path, params)
    if d.get('status') != 'success':
        raise RuntimeError('API status')
    return d['data']


def prom(expr, start=None, end=None):
    if start is None:
        return api(P, '/api/v1/query', {'query': expr, 'time': end or time.time()})['result']
    return api(P, '/api/v1/query_range', {'query': expr, 'start': start, 'end': end, 'step': 30})['result']


def values(rows):
    return [float(x[1]) for r in rows for x in (r.get('values') or [r['value']])]


def classify(v):
    if not v:
        return 'NO_DATA'
    f = [x for x in v if math.isfinite(x)]
    if not f:
        return 'UNDEFINED'
    if len(f) != len(v):
        return 'REVIEW'
    return 'ZERO' if all(x == 0 for x in f) else 'PASS'


CONTAINERS = {}
TARGETS = []
RULES = []
GRAFANA_HEADERS = {}
DASHES = []


def get_containers():
    global DOCKER, CONTAINERS
    if run(['docker', 'info', '--format', '{{.ServerVersion}}'], check=False).returncode:
        DOCKER = ['sudo', '-n', 'docker']
    ids = docker('ps', '-aq', '--filter', f'label=com.docker.compose.project={PROJECT}').decode().split()
    if not ids:
        raise RuntimeError('no containers')
    for c in json.loads(docker('inspect', *ids)):
        service = c['Config']['Labels'].get('com.docker.compose.service', '?')
        CONTAINERS.setdefault(service, []).append(c)
    status('PASS', 'Docker acessível', f'projeto={PROJECT}')


def active(service):
    return [c for c in CONTAINERS.get(service, []) if c['State']['Running']]


def cname(service):
    cs = active(service)
    if not cs:
        raise RuntimeError('service inactive')
    return cs[0]['Name'].lstrip('/')


def exec_service(service, *args, timeout=25):
    return docker('exec', cname(service), *args, timeout=timeout)


def static_checks():
    head = run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
    say('HEAD: ' + head)
    remote = run(['git', 'rev-parse', 'origin/main'], check=False)
    status('PASS' if remote.returncode == 0 and remote.stdout.decode().strip() == head else 'REVIEW', 'HEAD corresponde ao origin/main local', 'sem git fetch')
    dirty = run(['git', 'status', '--porcelain']).stdout.splitlines()
    status('PASS' if not dirty else 'REVIEW', 'Árvore de trabalho', f'{len(dirty)} alterações locais')
    for script in ['validate-grafana-provisioning.py', 'generate-doc-inventory.py']:
        cmd = [sys.executable, 'scripts/' + script] + (['--check'] if 'inventory' in script else [])
        r = run(cmd, check=False)
        status('PASS' if r.returncode == 0 else 'FAIL', script, f'exit={r.returncode}')
    for p in sorted((ROOT/'monitoring/grafana/provisioning/dashboards/json').glob('*.json')):
        DASHES.append((p.name, json.loads(p.read_text())))
    status('PASS', 'Dashboards locais lidos', f'{len(DASHES)} arquivos')
    if PROJECT != 'cj-project':
        status('REVIEW', 'Nome personalizado do projeto', 'painéis podem conter filtro fixo cj-project')


def docker_checks():
    get_containers()
    mandatory = 'frontend auth-service accounts-api payments-service db firewall gateway gateway-standby prometheus alertmanager grafana loki alloy node-exporter cadvisor zabbix-db zabbix-server zabbix-agent2 zabbix-web mitre-receiver postgres-exporter nginx-exporter-firewall nginx-exporter-gateway nginx-exporter-gateway-standby'.split()
    if active('tls-edge'):
        mandatory.extend(['nginx-exporter-tls-edge','blackbox-exporter'])
    for s in mandatory:
        cs = active(s)
        status('PASS' if cs else 'FAIL', 'Serviço ' + s, f'{len(cs)} em execução')
    for s in ['frontend','auth-service','accounts-api','payments-service']:
        status('PASS' if len(active(s)) >= 2 else 'FAIL', 'Baseline local de réplicas ' + s, f'{len(active(s))}/2 mínimo; não é estado desejado dinâmico')
    for s, cs in sorted(CONTAINERS.items()):
        for c in cs:
            state = c['State']; name = c['Name'].lstrip('/')
            if state['Running']:
                health = state.get('Health', {}).get('Status', 'none')
                kind = 'FAIL' if state.get('OOMKilled') or health == 'unhealthy' else 'REVIEW' if health == 'starting' or c.get('RestartCount', 0) else 'PASS'
                status(kind, name, f'health={health} restarts={c.get("RestartCount",0)} OOM={state.get("OOMKilled")}')
                if s in ['frontend','auth-service','accounts-api','payments-service']:
                    pol = c['HostConfig']['RestartPolicy']['Name']
                    status('PASS' if pol == 'unless-stopped' else 'REVIEW', name+' restart policy', pol)
            elif s in ['mitre-secret-init','zabbix-bootstrap','zabbix-db-monitor-setup','postgres-monitor-init']:
                status('PASS' if state['ExitCode'] == 0 else 'FAIL', name+' one-shot', f'exit={state["ExitCode"]}')
            else:
                status('REVIEW', name+' parado', f'exit={state["ExitCode"]}; pode ser perfil opcional')
    for s in ['load-generator','mobile','autoscaler','cloudflared','cloudflared-metro']:
        status('INFO', 'Perfil '+s, 'ativo' if active(s) else 'inativo/ausente')
    # image comparison against Compose tag, no rebuild
    c = active('prometheus')[0]
    img = json.loads(docker('image','inspect',c['Config']['Image']))[0]['Id']
    status('PASS' if img == c['Image'] else 'FAIL', 'Prometheus imagem ativa corresponde à tag local')
    exec_service('prometheus','/bin/promtool','check','config','/etc/prometheus/prometheus.yml')
    status('PASS','promtool configuração e regras ativas')


def prometheus_checks():
    global TARGETS, RULES
    expected = {j: 1 for j in ['prometheus','node-exporter','cadvisor','alertmanager','grafana','loki','alloy','mitre-receiver','postgres-exporter']}
    expected.update({j: 2 for j in ['frontend','auth-service','accounts-api','payments-service']})
    nginx_components={'firewall','gateway','gateway-standby'}
    if active('tls-edge'):nginx_components.add('tls-edge')
    expected['nginx-exporter']=len(nginx_components)
    tls_jobs=['blackbox-exporter','blackbox-tls','blackbox-bank-https'] if active('tls-edge') else []
    expected.update({j:1 for j in tls_jobs})
    stop = time.monotonic() + max(0, ARGS.wait)
    while True:
        TARGETS = api(P, '/api/v1/targets')['activeTargets']
        RULES = [r for g in api(P, '/api/v1/rules')['groups'] for r in g['rules']]
        healthy = collections.Counter(t['labels']['job'] for t in TARGETS if t['health']=='up')
        new = prom('count_over_time(up{job=~"alertmanager|grafana|loki|alloy|mitre-receiver|postgres-exporter|nginx-exporter|blackbox-exporter|blackbox-tls|blackbox-bank-https"}[2m])')
        ready = all(healthy[j] >= n for j,n in expected.items()) and len(RULES)>=16 and all(r['health']=='ok' for r in RULES) and len(new)>=6+len(nginx_components)+len(tls_jobs) and all(float(r['value'][1])>=3 for r in new)
        if ready or time.monotonic() >= stop:
            break
        time.sleep(5)
    for j,n in expected.items():
        status('PASS' if healthy[j]>=n else 'FAIL', f'Prometheus {j}', f'{healthy[j]}/{n} UP')
    for t in TARGETS:
        status('PASS' if t['health']=='up' else 'FAIL', 'Target '+t['labels']['job']+' '+t['labels']['instance'], t['health'])
    status('PASS' if len(RULES)>=16 else 'FAIL', 'Quantidade de regras', str(len(RULES)))
    for r in RULES:
        status('PASS' if r['health']=='ok' else 'FAIL', 'Regra '+r['name'], str(r.get('state')))
    am = api(P, '/api/v1/alertmanagers')['activeAlertmanagers']
    status('PASS' if am else 'FAIL', 'Alertmanager descoberto pelo Prometheus', str(len(am)))
    for row in prom('count by(job) ({__name__=~".+"})'):
        say(f'  Séries {row["metric"].get("job")}: {row["value"][1]}')
    for metric in ['node_cpu_seconds_total','node_memory_MemAvailable_bytes','node_filesystem_avail_bytes','node_disk_read_bytes_total','node_network_receive_bytes_total','node_boot_time_seconds','container_cpu_usage_seconds_total','container_memory_working_set_bytes','container_last_seen']:
        rows = prom(metric)
        status('PASS' if rows else 'GAP', 'Métrica '+metric, f'{len(rows)} séries')
    rows = prom('container_last_seen{container_label_com_docker_compose_project="'+PROJECT+'"}')
    seen = {r['metric'].get('name','').lstrip('/') for r in rows if time.time()-float(r['value'][1])<120}
    if rows:
        for c in [x for cs in CONTAINERS.values() for x in cs if x['State']['Running']]:
            name=c['Name'].lstrip('/')
            status('PASS' if name in seen else 'REVIEW', 'cAdvisor '+name, 'presença recente')
    else:
        status('REVIEW','cAdvisor labels Compose','ausentes; não é prova de falta de métricas')


def dashboard_model(d):
    if 'panels' in d:
        return d['uid'], d['title'], [(p['id'],p.get('title',''),p['type'],[(t.get('refId','A'),t.get('datasource',p.get('datasource',{})).get('uid','prometheus'),t) for t in p.get('targets',[]) if not t.get('hide')]) for p in d['panels']]
    return d['metadata']['name'], d['spec']['title'], [(p['spec']['id'],p['spec']['title'],p['spec']['vizConfig']['group'],[(q['spec']['refId'],q['spec']['query']['group'],q['spec']['query']['spec']) for q in p['spec']['data']['spec']['queries'] if not q['spec'].get('hidden')]) for p in d['spec']['elements'].values() if p['kind']=='Panel']


def expr_sub(expr):
    for a,b in [('${replica:regex}','.*'),('${replica}','.*'),('$__rate_interval','1m'),('$__range_ms',str(ARGS.minutes*60000)),('$__range_s',str(ARGS.minutes*60)),('$__range',f'{ARGS.minutes}m'),('$__interval_ms','30000'),('$__interval','30s')]:
        expr=expr.replace(a,b)
    return expr


def direct_query(ds, expr, instant, start, end):
    if ds=='prometheus':
        rows=prom(expr, None if instant else start,end)
        return classify(values(rows)), sum(len(r.get('values') or [r.get('value')]) for r in rows)
    if ds=='loki':
        data=api(L,'/loki/api/v1/query_range',{'query':expr,'start':int(start*1e9),'end':int(end*1e9),'limit':100,'step':30})
        rows=data['result']
        if data['resultType']=='streams':
            n=sum(len(r['values']) for r in rows)
            return ('PASS' if n else 'NO_DATA'),n
        v=values(rows);return classify(v),len(v)
    return 'SKIP',0


def frame_result(result, ds):
    if result.get('error') or int(result.get('status',200))>=400:
        return 'FAIL',0
    nums=[]; logs=0; null=0
    for frame in result.get('frames',[]):
        fields=frame.get('schema',{}).get('fields',[])
        for field,col in zip(fields,frame.get('data',{}).get('values',[])):
            if field.get('type')=='number':
                for v in col:
                    if v is None: null+=1
                    elif isinstance(v,(int,float)): nums.append(float(v))
            elif ds=='loki' and field.get('type')=='string' and field.get('name','').lower() in ('line','message','body'):
                logs+=sum(v is not None for v in col)
    if logs:return 'PASS',logs
    kind=classify(nums)
    if null and nums and kind in ('PASS','ZERO'):kind='REVIEW'
    if null and not nums:kind='UNDEFINED'
    return kind,len(nums)


def grafana_checks():
    global GRAFANA_HEADERS
    auth=base64.b64encode((ENV.get('GRAFANA_ADMIN_USER','admin')+':'+ENV['GRAFANA_ADMIN_PASSWORD']).encode()).decode()
    GRAFANA_HEADERS={'Authorization':'Basic '+auth}
    if ARGS.reload_grafana_provisioning:
        # Explicit mutation only; validate file inventory and verify mounted content first.
        check=run([sys.executable,str(ROOT/'scripts/validate-grafana-provisioning.py')],check=False)
        if check.returncode!=0:
            raise RuntimeError('Dashboard structural validation failed')
        for filename,d in DASHES:
            local=ROOT/'monitoring/grafana/provisioning/dashboards/json'/Path(filename).name
            remote='/etc/grafana/provisioning/dashboards/json/'+local.name
            mounted=exec_service('grafana','cat',remote)
            if json.loads(mounted)!=json.loads(local.read_text(encoding='utf-8')):
                status('FAIL','Arquivo montado Grafana '+local.name,'conteúdo diferente do Git local; recarga não executada')
                return
        status('PASS','Arquivos montados Grafana','modelos JSON correspondem ao checkout')
        try:
            http(G,'/api/admin/provisioning/dashboards/reload',body={},headers=GRAFANA_HEADERS,timeout=90)
            status('PASS','Recarga de provisionamento Grafana','API retornou sucesso; importação será verificada separadamente')
        except Exception as e:
            status('FAIL','Recarga de provisionamento Grafana',err(e))
    # A successful API reload is not sufficient: verify every imported ID below.
    search=http(G,'/api/search',{'type':'dash-db'},headers=GRAFANA_HEADERS)
    imported={d.get('uid') for d in search}
    for ds in ['prometheus','loki','zabbix']:
        try:
            r=http(G,f'/api/datasources/uid/{ds}/health',headers=GRAFANA_HEADERS)
            status('PASS' if str(r.get('status','')).upper()=='OK' else 'REVIEW','Datasource '+ds)
        except Exception as e: status('FAIL','Datasource '+ds,err(e))
    end=int(time.time());start=end-ARGS.minutes*60
    total=0;queries=0
    for filename,d in DASHES:
        uid,title,panels=dashboard_model(d);total+=len(panels)
        say('\n--- '+title+' ---')
        status('PASS' if uid in imported else 'FAIL','Importação '+uid)
        try:
            ids={x[0] for x in panels}
            deadline=time.monotonic()+min(max(ARGS.wait,0),120)
            while True:
                live=http(G,'/api/dashboards/uid/'+uid,headers=GRAFANA_HEADERS)
                ld=live['dashboard'];_,_,lp=dashboard_model(ld)
                lids={x[0] for x in lp}
                if ids==lids or time.monotonic()>=deadline:
                    break
                say(f'  Aguardando provisionamento {uid}: local={len(ids)} remoto={len(lids)}')
                time.sleep(5)
            status('PASS' if ids==lids else 'FAIL','Painéis importados '+uid,f'local={len(ids)} remoto={len(lids)}')
            lq={(x[0],ref):t.get('expr','') for x in lp for ref,ds,t in x[3]}
            dq={(x[0],ref):t.get('expr','') for x in panels for ref,ds,t in x[3]}
            norm=lambda e: re.sub(r'\s+','',e)
            same=set(lq)==set(dq) and all(norm(lq[k])==norm(v) for k,v in dq.items())
            status('PASS' if same else 'REVIEW','Expressões importadas vs Git '+uid,'conversão de schema pode alterar modelo')
            status('PASS' if live.get('meta',{}).get('provisioned') else 'REVIEW','Provisionamento '+uid)
        except Exception as e:status('REVIEW','Comparação do modelo importado '+uid,err(e))
        for pid,ptitle,typ,targets in sorted(panels):
            if not targets:
                status('INFO',f'{uid} #{pid} {ptitle}','painel contextual/sem consulta');continue
            for ref,ds,t in targets:
                queries+=1;label=f'{uid} #{pid}/{ref} {ptitle}'
                expr=expr_sub(t.get('expr',''))
                # A dollar at the end of a regex is legitimate.
                if not expr or re.search(r'\$(?:\{|__|replica)',expr):
                    status('SKIP',label,'variável não resolvida');continue
                instant=ds=='prometheus' and bool(t.get('instant',False))
                try:
                    kind,n=direct_query(ds,expr,instant,start,end)
                    status(kind,'Direto '+label,f'amostras/linhas={n}')
                except Exception as e:status('FAIL','Direto '+label,err(e))
                try:
                    q=dict(t);q.update({'refId':'A','expr':expr,'datasource':{'type':ds,'uid':ds},'intervalMs':30000,'maxDataPoints':500})
                    if ds=='prometheus':q.update({'instant':instant,'range':not instant})
                    if ds=='loki':q.update({'queryType':'range','maxLines':100})
                    result=http(G,'/api/ds/query',body={'from':str(start*1000),'to':str(end*1000),'queries':[q]},headers=GRAFANA_HEADERS,timeout=35)['results']['A']
                    kind,n=frame_result(result,ds)
                    status(kind,'Grafana '+label,f'amostras/linhas={n}')
                except Exception as e:status('FAIL','Grafana '+label,err(e))
    say(f'Dashboards={len(DASHES)} painéis={total} consultas individuais={queries}; cada consulta testada por duas rotas quando suportada.')
    status('REVIEW','Conferência visual no navegador','API não verifica renderização, unidades, legendas e layout')


def loki_checks():
    http(L,'/ready',raw=True);status('PASS','Loki readiness')
    data=api(L,'/loki/api/v1/query',{'query':f'sum by(container)(count_over_time({{compose_project="{PROJECT}"}}[30m]))','time':int(time.time()*1e9)})
    observed={r['metric'].get('container'):float(r['value'][1]) for r in data['result']}
    for s in sorted(CONTAINERS):
        if active(s):status('PASS' if observed.get(s,0)>0 else 'REVIEW','Loki '+s,f'{int(observed.get(s,0))} registros/30min; silêncio pode ser normal')
    for s in sorted(set(observed)-set(k for k in CONTAINERS if active(k))):say(f'  Histórico de serviço inativo: {s}: {int(observed[s])}')
    # Docker may write logs to stderr: capture both, never print content.
    r=run(DOCKER+['logs','--since','30m',cname('alloy')],check=False)
    logs=r.stdout+r.stderr
    warnings=len(re.findall(rb'\blevel=(?:warn|warning)\b',logs));errors=len(re.findall(rb'\blevel=error\b',logs))
    status('REVIEW' if warnings or errors else 'PASS','Alloy logs internos',f'warnings={warnings} errors={errors}')
    for m in ['loki_write_sent_entries_total','loki_write_dropped_entries_total','loki_distributor_lines_received_total','loki_ingester_chunks_flush_failures_total','loki_ingester_wal_disk_full_failures_total']:
        rows=prom(f'sum by(job)(increase({m}[30m]))')
        bad=any(float(r['value'][1])>0 for r in rows) and any(w in m for w in ('dropped','failures'))
        status('REVIEW' if not rows or bad else 'PASS','Loki/Alloy '+m,', '.join(f'{r["metric"].get("job")}={r["value"][1]}' for r in rows))
    status('REVIEW','Retenção e perda por réplica','configuração e contadores não provam retenção ao longo de 7 dias nem correspondência 1:1')


def mitre_events():
    code='import os,sys; from pathlib import Path; p=Path(os.environ["MITRE_EVENTS_FILE"]); sys.stdout.write(p.read_text() if p.exists() else "")'
    # Process locally in memory; only aggregated states and counts are printed.
    raw=exec_service('mitre-receiver','python','-c',code).decode()
    result=[];invalid=0
    for line in raw.splitlines():
        try:
            event = json.loads(line)
            if not isinstance(event, dict):
                raise ValueError('JSONL event is not an object')
            result.append(event)
        except ValueError:
            invalid += 1
    return result,invalid


def alert_checks():
    http(A,'/-/ready',raw=True);status('PASS','Alertmanager readiness')
    cfg=http(A,'/api/v2/status');original=cfg.get('config',{}).get('original','')
    status('PASS' if 'mitre-correlator' in original else 'FAIL','Rota MITRE carregada')
    alerts=http(A,'/api/v2/alerts');say(f'Alertas atuais: {len(alerts)}')
    for m in ['alertmanager_notifications_total','alertmanager_notifications_failed_total','alertmanager_alerts_received_total']:
        rows=prom(m+'{job="alertmanager"}');sel=[r for r in rows if r['metric'].get('integration','webhook')=='webhook']
        total=sum(float(r['value'][1]) for r in sel)
        kind='REVIEW' if not rows or (m.endswith('_failed_total') and total>0) else 'PASS'
        status(kind,m, f'valor acumulado webhook/recepção={total:g}')
    a=exec_service('alertmanager','cat','/etc/alertmanager/secrets/mitre-token').strip();b=exec_service('mitre-receiver','cat','/secrets/mitre-token').strip()
    status('PASS' if len(a)==64 and hmac.compare_digest(a,b) else 'FAIL','Credenciais MITRE correspondentes')
    exec_service('alertmanager','wget','-qO-','http://mitre-receiver:8000/health');status('PASS','Alertmanager → MITRE health')
    code='''import json,os,urllib.request,urllib.error
from pathlib import Path
p=Path(os.environ['MITRE_WEBHOOK_TOKEN_FILE']); token=p.read_text().strip()
url='http://127.0.0.1:8000/webhook/alertmanager'
for auth in (False, True):
 h={'Content-Type':'application/json'}
 if auth:h['Authorization']='Bearer '+token
 try:
  with urllib.request.urlopen(urllib.request.Request(url,data=b'{"alerts":[]}',headers=h),timeout=5) as r:
   assert auth and json.load(r)['processed']==0
 except urllib.error.HTTPError as e:assert not auth and e.code==401
print('OK')'''
    exec_service('mitre-receiver','python','-c',code);status('PASS','Webhook rejeita sem token e aceita token correto','nenhum evento criado')
    cs=active('mitre-receiver')[0];ports=cs['NetworkSettings'].get('Ports') or {};status('PASS' if not any(ports.values()) else 'FAIL','MITRE sem portas publicadas')
    events,invalid=mitre_events();status('PASS' if not invalid else 'FAIL','JSONL MITRE íntegro',f'{len(events)} válidos; {invalid} inválidos')
    states={x.get('status') for x in events if x.get('alert_name')=='ObservabilityAudit_1795560877'}
    status('PASS' if {'firing','resolved'}<=states else 'REVIEW','Histórico do teste anterior preservado')
    status('REVIEW','Retenção e deduplicação MITRE','não homologadas')
    if not ARGS.active_alert_test:status('SKIP','Regressão completa firing/resolved após configuração permanente','use --active-alert-test para teste isolado')


def active_test():
    # Explicit opt-in: isolated diagnostic, not a security incident or a mock metric.
    name='ObservabilityAudit_'+str(time.time_ns()); container='cj-audit-'+str(time.time_ns()); end=int(time.time())+100
    am=active('alertmanager')[0];pr=active('prometheus')[0];net=next(iter(set(am['NetworkSettings']['Networks']) & set(pr['NetworkSettings']['Networks'])))
    image=pr['Image'];started=False
    with tempfile.TemporaryDirectory(prefix='cj-audit-') as tmp:
        p=Path(tmp);p.chmod(0o755)
        (p/'prometheus.yml').write_text('global:\n  scrape_interval: 5s\n  evaluation_interval: 5s\nalerting:\n  alertmanagers:\n    - static_configs:\n        - targets: ["alertmanager:9093"]\nrule_files: ["/audit/rules.yml"]\nscrape_configs:\n  - job_name: audit-prometheus\n    static_configs:\n      - targets: ["prometheus:9090"]\n')
        (p/'rules.yml').write_text(f'groups:\n  - name: observability-audit\n    rules:\n      - alert: {name}\n        expr: up{{job="audit-prometheus"}} == 1 and on() (vector(time()) < {end})\n        for: 5s\n        labels:\n          severity: info\n          asset: monitoring-audit\n          purpose: diagnostic-test\n')
        for f in p.iterdir():f.chmod(0o644)
        try:
            docker('run','--rm','--network','none','--entrypoint','/bin/promtool','-v',tmp+':/audit:ro',image,'check','config','/audit/prometheus.yml')
            docker('run','-d','--rm','--name',container,'--network',net,'--memory','256m','--cpus','0.5','--entrypoint','/bin/prometheus','-v',tmp+':/audit:ro',image,'--config.file=/audit/prometheus.yml','--storage.tsdb.path=/prometheus');started=True
            say('Teste diagnóstico: '+name)
            deadline=time.monotonic()+200
            while time.monotonic()<deadline:
                ev,_=mitre_events();seen={e.get('status') for e in ev if e.get('alert_name')==name and e.get('origin')=='alertmanager'}
                if {'firing','resolved'}<=seen:
                    status('PASS','Regressão ponta a ponta MITRE','firing e resolved persistidos')
                    matched=[e for e in ev if e.get('alert_name')==name and e.get('origin')=='alertmanager']
                    status('PASS' if all(e.get('purpose')=='diagnostic-test' for e in matched) else 'FAIL','MITRE classificação explícita de diagnóstico')
                    # Allow the production Prometheus to scrape the new counters.
                    for _ in range(12):
                        rows=prom('cjbank_mitre_events_persisted_total{job="mitre-receiver",origin="alertmanager",kind="diagnostic"}')
                        states={r['metric'].get('status') for r in rows if float(r['value'][1])>=1}
                        if {'firing','resolved'}<=states:
                            status('PASS','Métricas MITRE após entrega','firing e resolved contabilizados');break
                        time.sleep(5)
                    else:status('FAIL','Métricas MITRE após entrega','contadores diagnósticos ausentes')
                    return
                time.sleep(5)
            status('FAIL','Regressão ponta a ponta MITRE','ciclo incompleto')
        finally:
            if started:docker('stop',container,timeout=20,check=False)


def apply_zabbix_scope(rpc):
    """Local migration: changes only enabled flags, no deletes or restarts."""
    get_containers()
    say('PRECHECK 1: cobertura independente de host e containers')
    for job, metric in [('node-exporter','node_cpu_seconds_total'),('cadvisor','container_last_seen')]:
        up=prom('up{job="'+job+'"}')
        if not up or any(float(r['value'][1])!=1 for r in up) or not prom(metric+'{job="'+job+'"}'):
            raise RuntimeError('Independent monitoring not available')
        say('PASS: coleta '+job+' confirmada')
    say('PRECHECK 2: host e templates Zabbix')
    hosts=rpc('host.get',{'filter':{'host':['Zabbix server']},'output':['hostid','host','status'],'selectParentTemplates':['templateid','name']})
    if len(hosts)!=1 or hosts[0]['status']!='0':
        raise RuntimeError('Unexpected Zabbix server host')
    h=hosts[0];hid=h['hostid']
    templates={t['name']:t['templateid'] for t in h['parentTemplates']}
    if set(templates)!={'Linux by Zabbix agent','Zabbix server health'}:
        raise RuntimeError('Unexpected templates')
    linux=templates['Linux by Zabbix agent'];health=templates['Zabbix server health']
    groups={'StartIPMIPollers':('ipmi poller','ipmi manager'),
            'StartJavaPollers':('java poller',),
            'StartSNMPTrapper':('snmp trapper',),
            'StartVMwareCollectors':('vmware collector',),
            'StartReportWriters':('report writer','report manager'),
            'StartConnectors':('connector worker','connector manager')}
    say('PRECHECK 3: configuração local do servidor Zabbix')
    name=cname('zabbix-server')
    # Read only the fixed Zabbix configuration paths; never print contents.
    cfg=None
    probe='for p in /etc/zabbix/zabbix_server.conf /usr/local/etc/zabbix/zabbix_server.conf /usr/local/etc/zabbix_server.conf; do if [ -f "$p" ] && [ -r "$p" ]; then cat "$p"; exit $?; fi; done; exit 44'
    for args in [('cat','/etc/zabbix/zabbix_server.conf'),('sh','-c',probe)]:
        result=run(DOCKER+['exec',name,*args],check=False)
        if result.returncode==0 and result.stdout.strip():
            cfg=result.stdout.decode()
            say('PASS: configuração legível')
            break
        say(f'REVIEW: leitura da configuração ({args[0]}) exit={result.returncode}')
    if cfg is None:
        raise RuntimeError('Zabbix configuration could not be read')
    say('PRECHECK 4: processos efetivamente em execução')
    procs=None
    for args in [('top',name,'-eo','pid,args'),('top',name),('exec',name,'ps','-o','pid,args')]:
        result=run(DOCKER+list(args),check=False)
        if result.returncode==0:
            candidate=result.stdout.decode(errors='replace').lower()
            if any('zabbix_server: '+n in candidate for n in ('history syncer','poller','trapper')):
                procs=candidate
                say('PASS: processos confirmados via '+args[0])
                break
        say(f'REVIEW: processos não confirmados ({args[0]}) exit={result.returncode}')
    if procs is None:
        raise RuntimeError('Cannot confirm process list')
    env=dict(x.split('=',1) for x in active('zabbix-server')[0]['Config']['Env'] if '=' in x)
    for param,names in groups.items():
        vals=re.findall(r'(?m)^\s*'+param+r'\s*=\s*(\d+)\s*(?:#.*)?$',cfg)
        if any(int(v)!=0 for v in vals) or env.get('ZBX_'+param.upper(),'0').strip() not in ('','0') or any('zabbix_server: '+n in procs for n in names):
            say('Optional process configured or running: '+param)
            raise RuntimeError('Optional process is not out of scope')
        say('PASS: optional process absent from running list and no enabled setting found: '+param)
    say('PRECHECK 5: itens, regras de descoberta e origem dos templates')
    keys={'zabbix[process,'+n+',avg,busy]' for names in groups.values() for n in names}
    keys.update({'zabbix[vmware,buffer,pused]','zabbix[connector_queue]'})
    items=rpc('item.get',{'hostids':[hid],'output':['itemid','templateid','interfaceid','key_','status','state','lastclock','master_itemid']})
    rules=rpc('discoveryrule.get',{'hostids':[hid],'output':['itemid','templateid','interfaceid','status']})
    linux_parents={i['itemid'] for i in rpc('item.get',{'templateids':[linux],'output':['itemid']})}
    health_parents={i['itemid'] for i in rpc('item.get',{'templateids':[health],'output':['itemid']})}
    lld_parents={i['itemid'] for i in rpc('discoveryrule.get',{'hostids':[linux],'output':['itemid']})}
    li=[i for i in items if i['templateid'] in linux_parents]
    op=[i for i in items if i['templateid'] in health_parents and i['key_'] in keys]
    lr=[i for i in rules if i['templateid'] in lld_parents]
    if (len(li),len(op),len(lr))!=(43,11,3):
        say(f'Observed scope: Linux={len(li)}, optional={len(op)}, discovery={len(lr)}')
        raise RuntimeError('Inventory differs from reviewed installation')
    if any(i['status']=='0' and (i['state']!='1' or i['lastclock']!='0') for i in op):
        raise RuntimeError('Optional item now supported or has history')
    if any(i['status']=='0' and i['interfaceid']!='0' and i['lastclock']!='0' for i in li):
        raise RuntimeError('Linux agent now has history')
    selected={i['itemid'] for i in li+op}
    if any(i['status']=='0' and i['itemid'] not in selected and i['master_itemid'] in selected for i in items):
        raise RuntimeError('Retained item depends on selected item')
    rule_ids={r['itemid'] for r in lr}
    if any(i['status']=='0' and i['interfaceid']!='0' and i['itemid'] not in selected|rule_ids for i in items+rules):
        raise RuntimeError('Retained item uses agent interface')
    say('PRECHECK 6: dependências das triggers')
    triggers=rpc('trigger.get',{'hostids':[hid],'output':['triggerid','status'],'selectItems':['itemid']})
    chosen=[]
    for t in triggers:
        deps={i['itemid'] for i in t.get('items',[])}
        if deps & selected:
            if not deps <= selected:raise RuntimeError('Cross-scope trigger')
            chosen.append(t)
    if not chosen:raise RuntimeError('No matching triggers')
    plan=[{'method':m,'field':f,'id':r[f],'previous_status':0,'new_status':1}
          for m,f,rows in [('trigger.update','triggerid',chosen),('discoveryrule.update','itemid',lr),('item.update','itemid',li+op)]
          for r in rows if r['status']=='0']
    say(f'Scope: Linux={len(li)}, optional={len(op)}, discovery={len(lr)}, triggers={len(chosen)}; changes={len(plan)}')
    if not plan:
        status('PASS','Escopo Zabbix já aplicado');return
    say('PRECHECK 7: snapshot antes das alterações')
    fd,filename=tempfile.mkstemp(prefix='cjbank-zabbix-scope-',suffix='.json')
    with os.fdopen(fd,'w') as f:json.dump({'hostid':hid,'host':h['host'],'changes':plan},f,indent=2)
    say('Snapshot de estados anteriores: '+filename)
    done=[]
    try:
        for c in plan:
            rpc(c['method'],{c['field']:c['id'],'status':c['new_status']})
            done.append(c)
    except Exception:
        failed=0
        for c in reversed(done):
            try:rpc(c['method'],{c['field']:c['id'],'status':c['previous_status']})
            except Exception:failed+=1
        say(f'Rollback confirmado: {len(done)-failed}/{len(done)}; conferir snapshot e estado atual')
        raise
    status('PASS','Escopo local Zabbix aplicado',f'{len(done)} estados alterados; sem exclusões')


def zabbix_checks():
    seq=0;token=None
    def rpc(method,params):
        nonlocal seq
        seq+=1;headers={'Authorization':'Bearer '+token} if token else {}
        r=http(Z,body={'jsonrpc':'2.0','method':method,'params':params,'id':seq},headers=headers)
        if 'error' in r:raise RuntimeError('Zabbix RPC')
        return r['result']
    version=rpc('apiinfo.version',[]);say('Versão Zabbix: '+version)
    token=rpc('user.login',{'username':'Admin','password':ENV['ZABBIX_ADMIN_PASSWORD']})
    try:
        if ARGS.apply_zabbix_scope:
            apply_zabbix_scope(rpc)
        hosts=rpc('host.get',{'output':['hostid','host','status'],'selectInterfaces':['interfaceid','type','ip','dns','port','available','error'],'selectParentTemplates':['templateid','name']})
        for h in hosts:
            say('\nHost '+h['host']+' templates='+','.join(t['name'] for t in h.get('parentTemplates',[])))
            items=rpc('item.get',{'hostids':[h['hostid']],'output':['itemid','templateid','interfaceid','master_itemid','key_','type','status','state','lastclock','history','delay','error'],'selectPreprocessing':['type','params']})
            discovery=rpc('discoveryrule.get',{'hostids':[h['hostid']],'output':['itemid','templateid','interfaceid','type','status','state','key_','error']})
            used={i['interfaceid'] for i in items+discovery if i['status']=='0' and i['interfaceid']!='0'}
            for i in h['interfaces']:
                if i['interfaceid'] not in used:
                    status('INFO','Interface '+h['host'],f'sem consumidores habilitados; available={i["available"]}; não prova disponibilidade')
                else:
                    status('PASS' if i['available']=='1' else 'FAIL' if i['available']=='2' else 'REVIEW','Interface '+h['host'],f'available={i["available"]}')
            for rule in discovery:
                if rule['status']=='0' and rule['state']!='0':
                    e=rule.get('error','').lower()
                    category='replication' if 'replic' in e or 'slave' in e else 'connection' if 'connect' in e else 'unsupported' if 'support' in e else 'other'
                    status('REVIEW','Descoberta '+h['host']+' '+rule['key_'].split('[')[0],f'id={rule["itemid"]} não suportada; categoria={category}')
            if ARGS.zabbix_only or ARGS.zabbix_detail:
                for t in h.get('parentTemplates', []):
                    say(f'  Template {t["templateid"]}: {t["name"]}')
                for interface in h['interfaces']:
                    say(f'  Interface {interface["interfaceid"]}: tipo={interface["type"]} disponibilidade={interface["available"]}')
                parent_ids = sorted({i['templateid'] for i in items if i.get('templateid') not in ('0', '', None)})
                parents = rpc('item.get', {'itemids': parent_ids, 'output': ['itemid','hostid']}) if parent_ids else []
                parent_hosts = {p['itemid']: p['hostid'] for p in parents}
                for i in items:
                    key = i['key_']
                    # Only expose built-in internal process keys, never arbitrary connection arguments.
                    safe_key = key if h['host']=='Zabbix server' and re.fullmatch(r'zabbix\[(?:process|vmware|connector_queue)(?:,[a-zA-Z0-9_ .-]+)*\]', key) else key.split('[')[0]
                    error = i.get('error','').lower()
                    error_kind = ('connection refused' if 'connection refused' in error else 'not enough data' if 'not enough data' in error else 'process not started' if 'not started' in error else 'other' if error else 'none')
                    say(f'  ITEM id={i["itemid"]} key={safe_key} type={i["type"]} enabled={i["status"]=="0"} state={i["state"]} parent={i["templateid"]} parent_host={parent_hosts.get(i["templateid"],"-")} interface={i["interfaceid"]} master={i["master_itemid"]} history={i["history"]} lastclock={i["lastclock"]} error_kind={error_kind}')
                for rule in discovery:
                    say(f'  DISCOVERY id={rule["itemid"]} parent={rule["templateid"]} interface={rule["interfaceid"]} type={rule["type"]} status={rule["status"]} state={rule["state"]}')
            if h['host']=='bank-db-mariadb':
                keys=['mysql.buffer_pool_utilization','mysql.buffer_pool_efficiency','mysql.innodb_buffer_pool_pages_total','mysql.innodb_buffer_pool_pages_free','mysql.innodb_buffer_pool_wait_free','mysql.queries.rate','mysql.uptime']
                rows=rpc('item.get',{'hostids':[h['hostid']],'filter':{'key_':keys},'output':['key_','lastvalue','lastclock','state','units']})
                say('--- Diagnóstico numérico do buffer pool (somente leitura) ---')
                for row in rows:
                    try:
                        val=float(row['lastvalue'])
                        if int(row['lastclock'])>0 and math.isfinite(val):
                            say(f'  {row["key_"]}: {val:g} {row["units"]}; idade={int(time.time())-int(row["lastclock"])}s; state={row["state"]}')
                    except (ValueError,TypeError):pass
                # Read-only status; no raw output or replication credentials are printed.
                try:
                    if not CONTAINERS:get_containers()
                    cmd='MYSQL_PWD="$ZABBIX_MARIADB_MONITOR_PASSWORD" mariadb --protocol=tcp -h 127.0.0.1 -u zbx_monitor --batch --skip-column-names -e "SHOW ALL SLAVES STATUS"'
                    result=run(DOCKER+['exec',cname('db'),'sh','-c',cmd],check=False)
                    if result.returncode==0:
                        n=len(result.stdout.splitlines())
                        say(f'  MariaDB canais de replicação (consulta read-only): {n}')
                        if n==0:say('  Sem canais de réplica configurados; discovery continua em revisão até confirmar escopo.')
                    else:
                        # Emit only a numeric MariaDB error code, never stderr, credentials or hostnames.
                        match=re.search(rb'\bERROR\s+(\d+)\b',result.stderr)
                        code=match.group(1).decode() if match else 'indisponível'
                        say(f'  REVIEW: consulta de replicação com usuário monitor exit={result.returncode}; código MariaDB={code}; não implica ausência de replicação.')
                        login_cmd='MYSQL_PWD="$ZABBIX_MARIADB_MONITOR_PASSWORD" mariadb --protocol=tcp -h 127.0.0.1 -u zbx_monitor --batch --skip-column-names -e "SELECT 1"'
                        login=run(DOCKER+['exec',cname('db'),'sh','-c',login_cmd],check=False)
                        match=re.search(rb'\bERROR\s+(\d+)\b',login.stderr)
                        code=match.group(1).decode() if match else 'indisponível'
                        say('  PASS: conexão SQL do usuário monitor' if login.returncode==0 and login.stdout.strip()==b'1' else f'  REVIEW: conexão SQL do usuário monitor exit={login.returncode}; código MariaDB={code}')
                except Exception as e:say('  REVIEW: verificação de replicação não concluída: '+err(e))
            counts=collections.Counter()
            for i in items:
                k=i['key_'].split('[')[0];key=i['key_'];age=time.time()-int(i.get('lastclock','0') or 0);history=i['history']
                optional=key.startswith(('zabbix[process,ipmi','zabbix[process,java','zabbix[process,snmp trapper','zabbix[process,vmware','zabbix[vmware,','zabbix[process,report','zabbix[connector_queue','zabbix[process,connector'))
                if i['status']!='0':kind='INFO';reason='desabilitado'
                elif i['state']!='0':kind='REVIEW' if optional or (key=='mysql.innodb_log_file_size' and 'not enough data' in i['error']) else 'FAIL';reason='recurso opcional sem suporte' if optional else 'item não suportado'
                elif history=='0':kind='INFO';reason='history=0 por design; não comprova coleta'
                elif age>1e9:kind='FAIL';reason='sem histórico'
                else:
                    def duration(s):
                        m=re.fullmatch(r'(\d+)([smhdw]?)',s.strip())
                        return int(m[1])*{'':1,'s':1,'m':60,'h':3600,'d':86400,'w':604800}[m[2]] if m else 0
                    hb=max([duration(p['params']) for p in i.get('preprocessing',[]) if str(p['type'])=='20']+[0]);delay=duration(i['delay']);limit=max(180,2*max(hb,delay))
                    kind='PASS' if age<=limit else 'REVIEW';reason=f'idade={int(age)}s limite={limit}s'
                counts[kind]+=1
                # Keys can contain macros/connection arguments; print only prefix.
                if kind!='PASS':status(kind,h['host']+' '+k,reason)
            say('Resumo itens '+h['host']+': '+str(dict(counts)))
            status('PASS' if items else 'FAIL','Inventário de itens '+h['host'],str(len(items)))
        triggers=rpc('trigger.get',{'hostids':[h['hostid'] for h in hosts],'output':['triggerid','templateid','description','status','state','value','priority'],'selectItems':['itemid']})
        for t in triggers:
            if (ARGS.zabbix_only or ARGS.zabbix_detail) and (t['state']!='0' or t['value']=='1'):
                say(f'  TRIGGER id={t["triggerid"]} parent={t["templateid"]} status={t["status"]} state={t["state"]} items=' + ','.join(i['itemid'] for i in t.get('items',[])))
            if t['status']=='0' and (t['state']!='0' or t['value']=='1'):
                status('FAIL' if t['state']!='0' else 'REVIEW','Trigger '+t['description'],f'state={t["state"]} value={t["value"]}')
        say(f'Triggers inventariadas: {len(triggers)}; desabilitadas={sum(t["status"]!="0" for t in triggers)}')
    finally:
        rpc('user.logout',[])


def coverage_checks():
    jobs={t['labels']['job'] for t in TARGETS}
    # The host controller publishes through node_exporter's textfile collector.
    def scale_values(metric):
        rows=prom('cjbank_autoscaler_'+metric+'{job="node-exporter"}')
        pairs=[(r['metric'].get('service'),float(r['value'][1])) for r in rows]
        return dict(pairs) if len({k for k,v in pairs})==len(pairs) and all(math.isfinite(v) for k,v in pairs) else {}
    stamp=scale_values('cycle_timestamp_seconds')
    if not stamp:
        status('GAP','Autoscaler métricas','snapshot do controlador no host ausente')
    elif set(stamp)!={None} or not 0<=time.time()-stamp[None]<=300:
        status('GAP','Autoscaler métricas','snapshot inválido ou mais antigo que 300s; execute novo ciclo')
    else:
        services={'frontend','auth-service','accounts-api','payments-service'}
        status('PASS' if scale_values('cycle_success')=={None:1} else 'FAIL','Autoscaler ciclo concluído')
        status('PASS' if scale_values('dry_run')=={None:1} else 'REVIEW','Autoscaler modo observação','dry-run esperado nesta fase')
        scrape=prom('node_textfile_scrape_error{job="node-exporter"}')
        status('PASS' if len(scrape)==1 and float(scrape[0]['value'][1])==0 else 'FAIL','Autoscaler textfile collector')
        data={m:scale_values(m) for m in ('running_replicas','healthy_replicas','scraped_replicas','recommended_replicas','maximum_replicas','evaluation_valid','decision_scale_out','db_budget_ok','rps','rps_per_replica','rps_threshold','saturation')}
        for m,rows in data.items():
            expected=services-{'frontend'} if m=='saturation' else services
            status('PASS' if set(rows)==expected else 'REVIEW','Autoscaler '+m,f'{len(rows)}/{len(expected)} séries')
        for m in ('host_available_memory_bytes','db_reserved_connections','db_max_connections','db_reserve_connections'):
            row=scale_values(m)
            status('PASS' if set(row)=={None} and row[None]>=0 else 'FAIL','Autoscaler '+m,str(row.get(None,'ausente')))
        all_valid=True
        for service in sorted(services):
            running=len(active(service))
            healthy=sum(c['State'].get('Health',{}).get('Status')=='healthy' for c in active(service))
            observed=data['running_replicas'].get(service)
            ok=(observed==running and data['healthy_replicas'].get(service)==healthy
                and data['scraped_replicas'].get(service)==running
                and data['evaluation_valid'].get(service)==1 and running>=2)
            recommendation=data['recommended_replicas'].get(service)
            decision=data['decision_scale_out'].get(service)
            maximum=data['maximum_replicas'].get(service)
            ok=ok and recommendation in (running,running+1) and decision in (0,1) and recommendation==running+decision and maximum is not None and recommendation<=max(running,maximum)
            if decision==1:ok=ok and data['db_budget_ok'].get(service)==1
            all_valid=all_valid and ok
            status('PASS' if ok else 'REVIEW','Autoscaler decisão '+service,f'atuais={running}; recomendadas={recommendation}; scale_out={decision}')
        if not all_valid:
            status('GAP','Autoscaler cobertura','nem todas as decisões estão válidas; não aplicar escala')
        else:
            status('PASS','Autoscaler cobertura de decisões','4/4 serviços observados; scale-out real não executado')
        status('REVIEW','Autoscaler atuação','teste real de expansão e convergência ainda pendente')
    nginx_components={'firewall','gateway','gateway-standby'}
    if active('tls-edge'):nginx_components.add('tls-edge')
    for metric in ('nginx_up','nginx_connections_active','nginx_connections_accepted','nginx_connections_handled','nginx_connections_reading','nginx_connections_writing','nginx_connections_waiting','nginx_http_requests_total'):
        rows=prom(metric+'{job="nginx-exporter"}')
        observed={r['metric'].get('component') for r in rows}
        valid=observed==nginx_components and len(rows)==len(nginx_components) and all(math.isfinite(float(r['value'][1])) for r in rows)
        if metric=='nginx_up':valid=valid and all(float(r['value'][1])==1 for r in rows)
        status('PASS' if valid else 'FAIL','Nginx '+metric,f'{len(rows)}/{len(nginx_components)} séries; componentes={",".join(sorted(c for c in observed if c))}')
    for name in nginx_components:
        cs=active('nginx-exporter-'+name)
        private=bool(cs) and all(not any((c['NetworkSettings'].get('Ports') or {}).values()) for c in cs)
        status('PASS' if private else 'FAIL','Nginx exporter '+name+' sem portas publicadas')
    if active('tls-edge'):
        for job in ('blackbox-tls','blackbox-bank-https'):
            for metric in ('probe_success','probe_http_status_code','probe_http_ssl','probe_duration_seconds','probe_ssl_earliest_cert_expiry'):
                rows=prom(metric+'{job="'+job+'"}')
                values=[float(r['value'][1]) for r in rows]
                valid=len(values)==1 and all(math.isfinite(v) for v in values)
                if metric in ('probe_success','probe_http_ssl'):valid=valid and values[0]==1
                if metric=='probe_http_status_code':valid=valid and values[0]==200
                if metric=='probe_duration_seconds':valid=valid and 0<=values[0]<=10
                if metric=='probe_ssl_earliest_cert_expiry':valid=valid and values[0]>time.time()
                status('PASS' if valid else 'FAIL',job+' '+metric,f'{len(rows)} séries; valor={values[0]:g}' if len(values)==1 else f'{len(rows)} séries')
                if valid and metric=='probe_ssl_earliest_cert_expiry':
                    say(f'  Dias restantes da cadeia apresentada: {(values[0]-time.time())/86400:.2f}')
        cs=active('blackbox-exporter')
        private=len(cs)==1 and not any((cs[0]['NetworkSettings'].get('Ports') or {}).values())
        status('PASS' if private else 'FAIL','Blackbox sem portas publicadas')
    else:
        status('SKIP','TLS/blackbox','TLS edge não está ativo; perfil HTTPS não demonstrado')
    for metric in ('pg_up','pg_stat_database_numbackends','pg_stat_database_xact_commit','pg_stat_database_blks_hit','pg_stat_database_blks_read'):
        selector='{job="postgres-exporter"}' if metric=='pg_up' else '{job="postgres-exporter",datname="zabbix"}'
        rows=prom(metric+selector)
        valid=bool(rows) and all(math.isfinite(float(r['value'][1])) for r in rows)
        if metric=='pg_up':
            valid=valid and len(rows)==1 and all(float(r['value'][1])==1 for r in rows)
        status('PASS' if valid else 'FAIL','PostgreSQL '+metric,f'{len(rows)} séries')
    for metric, count in [('cjbank_mitre_events_persisted_total',12),('cjbank_mitre_write_failures_total',1),('cjbank_mitre_storage_writable',1)]:
        rows=prom(metric+'{job="mitre-receiver"}')
        valid=len(rows)==count and all(math.isfinite(float(r['value'][1])) for r in rows)
        if metric=='cjbank_mitre_storage_writable':valid=valid and all(float(r['value'][1])==1 for r in rows)
        if metric=='cjbank_mitre_write_failures_total':valid=valid and all(float(r['value'][1])==0 for r in rows)
        status('PASS' if valid else 'FAIL','Instrumentação '+metric,f'{len(rows)}/{count} séries')
    for m in ['cjbank_pqc_receipt_enabled','cjbank_pqc_receipts_total','bank_http_request_duration_seconds_count','bank_transfers_total','bank_payments_total','bank_db_pool_capacity']:
        r=prom(m);status('PASS' if r else 'FAIL','Instrumentação '+m,f'{len(r)} séries')
    r=prom('cjbank_pqc_receipt_enabled{job="accounts-api"}');status('PASS' if len(r)>=2 and all(float(x['value'][1])==1 for x in r) else 'FAIL','Assinador habilitado nas réplicas coletadas')
    # HTTPS local, CA validation and hostname SNI. No network requests to public domain.
    ca=ROOT/'infra/.local-ca/ca.crt'
    if ca.exists() and shutil.which('openssl'):
        port=ENV.get('HTTPS_PORT','443')
        r=run(['openssl','s_client','-connect','127.0.0.1:'+port,'-servername','cjbank.com','-verify_hostname','cjbank.com','-verify_return_error','-CAfile',str(ca),'-tls1_3','-groups','X25519MLKEM768','-brief'],input=b'',timeout=12,check=False)
        status('PASS' if r.returncode==0 else 'REVIEW','TLS 1.3 híbrido local','verificação de CA/hostname; OpenSSL local pode não suportar grupo')
    else:status('SKIP','TLS híbrido','CA ou openssl ausente')
    status('SKIP','Pix/PQC transacional','teste anterior comprovado; auditoria atual não movimenta contas')
    status('GAP','Backup e recuperação','requer restore controlado em ambiente isolado; não executado')
    status('GAP','Load generator','validar cenário e sucesso/falha com contas fictícias dedicadas antes de ativar')
    # Review candidate files only, not proof of mocks. Exclude tests/docs/dependencies.
    r=run(['git','grep','-ilE',r'\b(mock|mocked|fake|placeholder|dummy|simulated)\b','--','apps','monitoring','logging'],check=False)
    candidates=[]
    for p in r.stdout.decode(errors='replace').splitlines():
        if not re.search(r'(^|/)(tests?|__tests__|fixtures|node_modules|output|data|\.venv)(/|$)|\.(md|lock)$|package-lock\.json$|\.bak$',p,re.I):candidates.append(p)
    status('REVIEW','Auditoria de mocks — candidatos textuais',f'{len(candidates)} arquivos; ocorrência não prova mock')
    for p in candidates[:100]:say('  candidato: '+p)
    if len(candidates)>100:say('  lista limitada a 100 arquivos')
    status('REVIEW','Auditoria semântica de mocks','requer inspeção de código e rastreabilidade de cada métrica')


say('CJ BANK — AUDITORIA TOTAL DE OBSERVABILIDADE')
say('Data: '+dt.datetime.now().astimezone().isoformat());say('Janela Grafana: '+str(ARGS.minutes)+' min')
say('Modo de aplicação explícita do escopo Zabbix, com snapshot.' if ARGS.apply_zabbix_scope else 'Recarga explícita do provisionamento Grafana; demais verificações somente leitura, exceto teste ativo opcional e sessão Zabbix.' if ARGS.reload_grafana_provisioning else 'Somente leitura, exceto teste isolado explicitamente solicitado e sessão de login Zabbix.')
try:
    sections = [('Git, documentação e estrutura',static_checks),('Docker, serviços e hardening',docker_checks),('Prometheus, regras e exporters',prometheus_checks),('Alertmanager e MITRE',alert_checks),('Loki e Alloy',loki_checks),('Grafana: todas as consultas',grafana_checks),('Zabbix: hosts, itens e triggers',zabbix_checks),('Cobertura e lacunas restantes',coverage_checks)]
    if ARGS.zabbix_only:
        sections = [('Zabbix: hosts, itens e triggers', zabbix_checks)]
    for title, fn in sections:
        section(title,fn)
    if ARGS.active_alert_test:section('Teste ativo isolado de entrega',active_test)
finally:
    say('\n===== RESUMO GLOBAL =====')
    for k,n in sorted(COUNTS.items()):say(f'{k}: {n}')
    say('NO_DATA/UNDEFINED/ZERO não são automaticamente defeitos; verificar contexto e janela.')
    say('GAP = cobertura não demonstrada ou ainda não implementada; REVIEW = exige análise; SKIP = não executado.')
    say('Não é homologação visual, teste de restauração, teste de carga nem prova de inexistência de mocks.')
    say('Relatório: '+str(REPORT))
    OUT.close()
sys.exit(1 if COUNTS['FAIL'] else 0)

'use strict';
/* A interface não atribui papéis: toda permissão é validada novamente pelo backend. */
(() => {
  const $ = id => document.getElementById(id);
  const API = '/api/accounts/admin';
  const roleNames = {manager:'GERENTE',supervisor:'SUPERVISOR'};
  const reasons = {suspected_fraud:'Suspeita de fraude',customer_request:'Solicitação do titular',
    security_incident:'Incidente de segurança',compliance_review:'Análise de conformidade',
    review_completed:'Revisão concluída',error_correction:'Correção de bloqueio'};
  let role = null, current = null, ownUser = null;
  const show = (id, visible) => { $(id).hidden = !visible; };
  const notify = (msg, error = false) => {
    $('message').textContent = msg || '';
    $('message').classList.toggle('error',error);
  };
  const text = (id,value) => { $(id).textContent = String(value ?? '—'); };
  const date = input => input ? new Date(input).toLocaleString('pt-BR') : '—';

  async function api(path, method='GET', body) {
    const token = sessionStorage.getItem('bankToken');
    if (!token) throw new Error('É necessário entrar com uma conta de colaborador.');
    let response;
    try {
      response = await fetch(API + path, {
        method, cache:'no-store', credentials:'same-origin',
        headers:{Authorization:'Bearer ' + token,Accept:'application/json',
                 ...(body !== undefined ? {'Content-Type':'application/json'} : {})},
        ...(body !== undefined ? {body:JSON.stringify(body)} : {})
      });
    } catch {
      throw new Error('Não foi possível contactar a API. Verifique a conexão.');
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const err = new Error(data.error || 'A operação não foi autorizada.');
      err.status = response.status;
      throw err;
    }
    return data;
  }
  const button = (name, handler, kind='ghost') => {
    const el = document.createElement('button'); el.type='button';
    el.className = 'button small ' + kind; el.textContent=name;
    el.addEventListener('click', async () => {
      el.disabled=true;
      try { await handler(); } catch (err) { handleError(err); }
      finally { el.disabled=false; }
    });
    return el;
  };
  const safeLine = (title, body) => {
    const group=document.createElement('div');
    const strong=document.createElement('strong');strong.textContent=title;
    const note=document.createElement('p');note.textContent=body;
    group.append(strong,note);return group;
  };
  function handleError(error) {
    if (error.status === 428) {
      show('workspace',false);show('stepupPanel',true);
      notify(error.message === 'MFA_ADMIN_REQUIRED' ? 'A confirmação de identidade expirou. Digite um novo código.' : error.message,true);
      return;
    }
    notify(error.message || 'Não foi possível completar a operação.',true);
  }
  function setAccess(state) {
    show('accessGate',false);show('stepupPanel',!state);show('workspace',state);
    if (state) {
      if (role === 'supervisor') {
        show('supervisorPanel',true);show('auditPanel',true);
        loadPending().catch(handleError);loadAudit().catch(handleError);
      }
    }
  }
  async function start() {
    const token = sessionStorage.getItem('bankToken');
    if (!token) {
      text('gateTitle','Entre com uma conta autorizada');
      text('gateText','O acesso exige login com usuário previamente designado como gerente ou supervisor.');
      text('roleLabel','ACESSO RESTRITO');return;
    }
    try {
      const data = await api('/me');
      role=data.role;
      text('roleLabel',roleNames[role] || 'COLABORADOR');
      text('sessionExpiry',data.expiresAt ? 'Válida até ' + date(data.expiresAt) : '');
      setAccess(Boolean(data.stepUpActive));
    } catch (error) {
      text('gateTitle','Acesso administrativo indisponível');
      text('gateText',error.message + ' Não é possível ativar funções de gerência apenas pela interface.');
      text('roleLabel','SEM ACESSO');
    }
  }
  $('stepupForm').addEventListener('submit', async event => {
    event.preventDefault();notify('');
    const code=$('totp').value.trim();
    if (!/^\d{6}$/.test(code)) { notify('Informe os 6 dígitos do autenticador.',true);return; }
    const submit=$('stepupForm').querySelector('button');submit.disabled=true;
    try {
      await api('/step-up','POST',{code});
      $('totp').value='';
      const me=await api('/me');text('sessionExpiry','Válida até '+date(me.expiresAt));
      setAccess(true);notify('Autenticação adicional concluída.');
    } catch (error) {handleError(error);}
    finally {submit.disabled=false;}
  });
  $('lookupForm').addEventListener('submit', async event => {
    event.preventDefault();notify('');
    current=null;show('accountPanel',false);
    const data={accountNumber:$('accountNumber').value.trim(),caseRef:$('caseRef').value.trim(),
                reasonCode:$('reasonCode').value};
    if (!/^[A-Z0-9][A-Z0-9-]{4,31}$/.test(data.caseRef)) {
      notify('O protocolo deve ter 5–32 caracteres: letras maiúsculas, números ou hífen.',true);return;
    }
    const submit=$('lookupForm').querySelector('button');submit.disabled=true;
    try {
      current=await api('/lookup','POST',data);
      text('resultNumber',current.accountNumber);text('resultHolder',current.holderMasked);
      text('resultCase',current.caseRef);text('resultCreated',date(current.createdAt));
      const state=current.status==='active'?'Ativa':current.status==='frozen'?'Bloqueada':current.status;
      text('accountStatus',state);
      $('accountStatus').classList.toggle('frozen',current.status==='frozen');
      const freezeAllowed=['suspected_fraud','customer_request','security_incident','compliance_review'];
      const releaseAllowed=['customer_request','review_completed','error_correction'];
      show('freezeButton',current.status==='active' && freezeAllowed.includes(current.reasonCode));
      show('releaseButton',current.status==='frozen' && releaseAllowed.includes(current.reasonCode));
      show('accountPanel',true);
      text('actionHint','Protocolo '+current.caseRef+' · '+(reasons[current.reasonCode]||current.reasonCode));
      notify('Consulta mínima autorizada e registrada em auditoria.');
    } catch (error) {handleError(error);}
    finally {submit.disabled=false;}
  });
  $('freezeButton').addEventListener('click', async () => {
    if (!current || current.status!=='active') return;
    if (!window.confirm('Confirma o bloqueio preventivo desta conta? A liberação exige outra pessoa com papel de supervisor.')) return;
    try {
      const response=await api('/accounts/'+current.id+'/freeze','POST',
        {caseRef:current.caseRef,reasonCode:current.reasonCode});
      current.status='frozen';show('freezeButton',false);show('releaseButton',false);
      text('accountStatus','Bloqueada');$('accountStatus').classList.add('frozen');
      notify('Conta bloqueada. Protocolo interno nº '+response.caseId+
        '. Para pedir desbloqueio, escolha o motivo correspondente e faça nova consulta.');
    } catch(error){handleError(error);}
  });
  $('releaseButton').addEventListener('click', async () => {
    if (!current || current.status!=='frozen') return;
    try {
      const response=await api('/accounts/'+current.id+'/unfreeze-requests','POST',
        {caseRef:current.caseRef,reasonCode:current.reasonCode});
      show('releaseButton',false);
      notify('Pedido nº '+response.caseId+' criado. A conta continua bloqueada até aprovação independente.');
      if(role==='supervisor')await loadPending();
    } catch(error){handleError(error);}
  });
  async function loadPending() {
    const list=$('pendingList');list.replaceChildren();
    const data=await api('/unfreeze-requests');
    if(!data.items.length){const item=document.createElement('p');item.className='empty';item.textContent='Não existem pedidos pendentes.';list.append(item);return;}
    data.items.forEach(row=>{
      const item=document.createElement('div');item.className='case-item';
      const info=safeLine('Pedido #'+row.caseId+' · '+row.accountNumber,
        row.holderMasked+' · '+row.caseRef+' · '+(reasons[row.reasonCode]||row.reasonCode)+' · '+date(row.createdAt));
      const actions=document.createElement('div');actions.className='case-actions';
      const select=document.createElement('select');select.setAttribute('aria-label','Motivo da recusa '+row.caseId);
      [['insufficient_evidence','Evidência insuficiente'],['compliance_hold','Retenção de conformidade'],
       ['request_invalid','Solicitação inválida']].forEach(([value,label])=>{
        const opt=document.createElement('option');opt.value=value;opt.textContent=label;select.append(opt);
      });
      actions.append(select);
      actions.append(button('Aprovar',async()=>{
        if(!window.confirm('Confirmar desbloqueio após verificação independente do protocolo '+row.caseRef+'?'))return;
        await api('/unfreeze-requests/'+row.caseId+'/decision','POST',
          {decision:'approve',decisionReason:'verified'});
        notify('Desbloqueio aprovado e auditado.');await loadPending();
      },'primary'));
      actions.append(button('Recusar',async()=>{
        await api('/unfreeze-requests/'+row.caseId+'/decision','POST',
          {decision:'reject',decisionReason:select.value});
        notify('Solicitação recusada e auditada.');await loadPending();
      }));
      item.append(info,actions);list.append(item);
    });
  }
  async function loadAudit(){
    const list=$('auditList');list.replaceChildren();
    const data=await api('/audit');
    if(!data.items.length){const el=document.createElement('p');el.className='empty';el.textContent='Nenhum evento registrado.';list.append(el);return;}
    data.items.forEach(row=>{
      const item=document.createElement('div');item.className='audit-item';
      item.append(safeLine(row.action+' · '+row.outcome,
        'Operador #'+row.actorUserId+' · Conta #'+(row.targetAccountId??'—')+
        ' · '+(row.caseRef||'Sem protocolo')+' · '+date(row.createdAt)));
      list.append(item);
    });
  }
  $('refreshQueue').addEventListener('click',()=>loadPending().catch(handleError));
  $('refreshAudit').addEventListener('click',()=>loadAudit().catch(handleError));
  $('leaveAdmin').addEventListener('click',async()=>{
    try{await api('/step-up','DELETE');notify('Acesso administrativo encerrado.');setAccess(false);}
    catch(error){handleError(error);}
  });
  start();
})();

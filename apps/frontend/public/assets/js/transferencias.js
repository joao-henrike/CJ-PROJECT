'use strict';

(() => {
  const $ = (s, root) => (root || document).querySelector(s);
  const $$ = (s, root) => Array.from((root || document).querySelectorAll(s));
  const form = document.getElementById('transferForm');
  const origin = document.getElementById('contaOrigem');
  const destination = document.getElementById('contaDestino');
  const amount = document.getElementById('valor');
  const scheduledDate = document.getElementById('dataAgendada');
  const confirmModal = document.getElementById('confirmationModal');
  const resultModal = document.getElementById('resultModal');
  const confirmButton = $('.modal-button', confirmModal);
  const tokenKey = 'bankToken';
  const state = { profile: null, recipient: null, amountCents: 0, idempotencyKey: null, receipt: null, busy: false };

  function requireSession() {
    const token = sessionStorage.getItem(tokenKey);
    if (!token) {
      window.location.replace('/login.html');
      throw new Error('Sua sessão expirou. Entre novamente.');
    }
    return token;
  }

  async function api(path, options) {
    const token = requireSession();
    const opts = options || {};
    const headers = Object.assign({ Accept: 'application/json', Authorization: 'Bearer ' + token }, opts.headers || {});
    if (opts.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
    let response;
    try { response = await fetch('/api' + path, Object.assign({}, opts, { headers: headers, cache: 'no-store' })); }
    catch { throw new Error('Não foi possível conectar ao servidor.'); }
    const data = response.status === 204 ? {} : await response.json().catch(() => ({}));
    if (response.status === 428 && data.error === 'MFA_REQUIRED' && !(opts.headers && (opts.headers['X-Transaction-TOTP'] || opts.headers['x-transaction-totp']))) {
      const code = window.prompt('Confirme a operação com o código de 6 dígitos do seu aplicativo autenticador.');
      if (!code || !/^\d{6}$/.test(code.trim())) throw new Error('Código MFA obrigatório.');
      return api(path, Object.assign({}, opts, { headers: Object.assign({}, opts.headers || {}, { 'X-Transaction-TOTP': code.trim() }) }));
    }
    if (response.status === 401) {
      sessionStorage.removeItem(tokenKey);
      sessionStorage.removeItem('bankCustomerName');
      window.location.replace('/login.html');
      throw new Error('Sua sessão expirou. Entre novamente.');
    }
    if (!response.ok) {
      const error = new Error(data.error || data.detail || data.message || ('Erro HTTP ' + response.status));
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function parseCents(value) {
    let s = String(value || '').trim().replace(/\s/g, '').replace(/R\$/i, '');
    if (!s) return NaN;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    return Number.isFinite(n) ? Math.round(n * 100) : NaN;
  }

  function money(cents) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(cents || 0) / 100);
  }

  function todayISO() {
    const now = new Date();
    return now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0') + '-' + String(now.getDate()).padStart(2, '0');
  }

  function showPageMessage(text) {
    let node = document.getElementById('transferRuntimeMessage');
    if (!node) {
      node = document.createElement('p');
      node.id = 'transferRuntimeMessage';
      node.className = 'field-error';
      node.setAttribute('role', 'alert');
      form?.prepend(node);
    }
    node.textContent = text || '';
  }

  function clearFieldError(field) {
    if (!field) return;
    field.classList.remove('input-error');
    field.setAttribute('aria-invalid', 'false');
    const node = field.closest('.field-group')?.querySelector('.field-error');
    if (node) node.textContent = '';
  }

  function fieldError(field, message) {
    if (!field) return;
    field.classList.add('input-error');
    field.setAttribute('aria-invalid', 'true');
    const node = field.closest('.field-group')?.querySelector('.field-error');
    if (node) node.textContent = message;
  }

  function modalOpen(modal) {
    if (!modal) return;
    modal.hidden = false;
    document.body.style.overflow = 'hidden';
  }
  function modalClose(modal) {
    if (!modal) return;
    modal.hidden = true;
    if (!$$('.modal-overlay').some((el) => !el.hidden)) document.body.style.overflow = '';
  }

  async function loadAccount() {
    try {
      const me = await api('/accounts/me');
      state.profile = me;
      if (origin) {
        origin.replaceChildren();
        const option = document.createElement('option');
        option.value = String(me.account.accountNumber);
        option.textContent = 'Conta corrente · ' + me.account.accountNumber;
        origin.appendChild(option);
      }
      const balance = $('.field-help strong');
      if (balance) balance.textContent = money(me.account.availableBalanceCents ?? me.account.balanceCents);
      if (scheduledDate) scheduledDate.value = todayISO();
    } catch (error) {
      showPageMessage(error.message || 'Não foi possível carregar a conta.');
    }
  }

  async function lookupRecipient(identifier) {
    return api('/accounts/lookup/' + encodeURIComponent(identifier));
  }

  function validate() {
    showPageMessage('');
    [destination, amount, scheduledDate].forEach(clearFieldError);
    let ok = true;
    if (!destination.value.trim()) {
      fieldError(destination, 'Informe a conta ou chave Pix do destinatário.');
      ok = false;
    }
    const cents = parseCents(amount.value);
    if (!Number.isSafeInteger(cents) || cents <= 0) {
      fieldError(amount, 'Informe um valor maior que R$ 0,00.');
      ok = false;
    }
    if (!scheduledDate.value) {
      fieldError(scheduledDate, 'Informe a data da transferência.');
      ok = false;
    } else if (scheduledDate.value < todayISO()) {
      fieldError(scheduledDate, 'A data do agendamento não pode estar no passado.');
      ok = false;
    }
    if (!state.profile) {
      showPageMessage('Os dados da conta ainda não estão disponíveis.');
      ok = false;
    }
    state.amountCents = cents;
    return ok;
  }

  function fillConfirmation(recipient) {
    const nodes = $$('.confirmation-details strong', confirmModal);
    if (nodes[0]) nodes[0].textContent = recipient.holderName || 'Destinatário';
    if (nodes[1]) nodes[1].textContent = 'Banco Aurora (ambiente simulado)';
    if (nodes[2]) nodes[2].textContent = recipient.accountNumber || '—';
    if (nodes[3]) nodes[3].textContent = money(state.amountCents);
    const title = $('#confirmationTitle', confirmModal);
    const desc = $('#confirmationDescription', confirmModal);
    if (title) title.textContent = 'Confirme sua transferência';
    if (desc) desc.textContent = scheduledDate?.value > todayISO()
      ? 'Confira destinatário, valor e data. O valor ficará reservado até a execução do agendamento.'
      : 'Confira o destinatário e o valor. A operação será executada imediatamente após a confirmação.';
  }

  function fillResult(result) {
    const values = $$('.result-card div strong', resultModal);
    if (values[0]) values[0].textContent = String(result.transactionId || result.id || '—');
    if (values[1]) values[1].textContent = new Date(result.createdAt || result.scheduledFor || Date.now()).toLocaleString('pt-BR');
    if (values[2]) values[2].textContent = money(result.amountCents || state.amountCents);
    if (values[3]) values[3].textContent = result.status === 'success' ? 'CONCLUÍDA' : 'PROCESSADA';
    const title = document.getElementById('resultTitle');
    const description = document.getElementById('resultDescription');
    if (title) title.textContent = result.status === 'scheduled' ? 'Transferência agendada' : 'Transferência concluída';
    if (description) description.textContent = result.status === 'scheduled'
      ? 'Agendamento ' + String(result.id || '—') + ' criado para ' + new Date(result.scheduledFor).toLocaleString('pt-BR') + '. O valor ficou reservado.'
      : 'O backend confirmou a operação. Identificador: ' + String(result.transactionId || '—');
  }

  form?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (state.busy || !validate()) return;
    state.busy = true;
    const submit = $('button[type="submit"]', form);
    if (submit) submit.disabled = true;
    try {
      state.recipient = await lookupRecipient(destination.value.trim());
      if (state.recipient.status && state.recipient.status !== 'active') throw new Error('A conta de destino não está ativa.');
      state.idempotencyKey = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + '-' + Math.random().toString(16).slice(2));
      fillConfirmation(state.recipient);
      modalOpen(confirmModal);
    } catch (error) {
      showPageMessage(error.message || 'Não foi possível consultar o destinatário.');
    } finally {
      state.busy = false;
      if (submit) submit.disabled = false;
    }
  });

  confirmButton?.addEventListener('click', async () => {
    if (state.busy || !state.recipient) return;
    state.busy = true;
    confirmButton.disabled = true;
    try {
      const scheduled = scheduledDate?.value > todayISO();
      const headers = { 'Idempotency-Key': state.idempotencyKey };
      const payload = { destIdentifier: destination.value.trim(), amountCents: state.amountCents };
      let result;
      if (scheduled) {
        payload.scheduledFor = new Date(scheduledDate.value + 'T09:00:00').toISOString();
        result = await api('/accounts/scheduled-transfers', {
          method: 'POST', headers, body: JSON.stringify(payload)
        });
      } else {
        result = await api('/accounts/transfers', {
          method: 'POST', headers, body: JSON.stringify(payload)
        });
      }
      state.receipt = result;
      modalClose(confirmModal);
      fillResult(result);
      modalOpen(resultModal);
    } catch (error) {
      const desc = $('#confirmationDescription', confirmModal);
      if (desc) desc.textContent = error.message || 'Não foi possível concluir a transferência.';
    } finally {
      state.busy = false;
      confirmButton.disabled = false;
    }
  });

  $$('.modal-close').forEach((button) => button.addEventListener('click', () => modalClose(button.closest('.modal-overlay'))));
  $$('.modal-overlay').forEach((modal) => modal.addEventListener('click', (event) => {
    if (event.target === modal) modalClose(modal);
  }));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') $$('.modal-overlay').forEach(modalClose);
  });
  $$('.result-actions a').forEach((link, index) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      window.location.assign(index === 0 ? '/conta.html' : '/dashboard.html');
    });
  });
  $('.form-actions a')?.addEventListener('click', (event) => {
    event.preventDefault();
    window.location.assign('/dashboard.html');
  });
  [destination, amount, scheduledDate].forEach((field) => field?.addEventListener('input', () => clearFieldError(field)));

  loadAccount();
})();


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

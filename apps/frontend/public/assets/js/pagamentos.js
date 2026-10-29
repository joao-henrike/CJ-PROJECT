'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const $ = (id) => document.getElementById(id);
  const qs = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));
  const form = $('paymentCodeForm');
  const code = $('paymentCode');
  const codeError = $('paymentCodeError');
  const stepCode = $('paymentStepCode');
  const stepConfirmation = $('paymentStepConfirmation');
  const stepResult = $('paymentStepResult');
  const consultButton = $('consultPaymentButton');
  const consultText = $('consultButtonText');
  const confirmButton = $('confirmPaymentButton');
  const backButton = $('backToPaymentCode');
  const newButton = $('newPaymentButton');
  const receiptButton = $('paymentReceiptButton');
  const tokenKey = 'bankToken';

  const state = { billerName: '', amountCents: 0, code: '', idempotencyKey: null, result: null, busy: false };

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
    const data = await response.json().catch(() => ({}));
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
    if (!response.ok) throw new Error(data.error || data.detail || data.message || ('Erro HTTP ' + response.status));
    return data;
  }

  function amountToCents(value) {
    let s = String(value || '').trim().replace(/\s/g, '').replace(/R\$/i, '');
    if (!s) return NaN;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    return Number.isFinite(n) ? Math.round(n * 100) : NaN;
  }
  function money(cents) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(cents || 0) / 100);
  }
  function displayError(message) {
    if (codeError) codeError.textContent = message || '';
    if (code) {
      code.classList.toggle('input-error', Boolean(message));
      code.setAttribute('aria-invalid', message ? 'true' : 'false');
    }
    const alert = $('paymentAlert');
    if (alert) {
      alert.hidden = !message;
      alert.textContent = message || '';
      alert.classList.toggle('warning', Boolean(message));
      alert.classList.toggle('success', false);
    }
  }
  function setStep(step) {
    if (stepCode) stepCode.hidden = step !== 1;
    if (stepConfirmation) stepConfirmation.hidden = step !== 2;
    if (stepResult) stepResult.hidden = step !== 3;
  }
  function randomKey() {
    return crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + '-' + Math.random().toString(16).slice(2);
  }

  // O backend atual não consulta boletos externos. Estes campos runtime permitem
  // informar os dados do boleto SIMULADO sem alterar o HTML/CSS versionado.
  function addSimulationFields() {
    if (!form || $('simulatedBillerName')) return;
    const button = $('consultPaymentButton');
    const nameGroup = document.createElement('div');
    nameGroup.className = 'form-group';
    const nameLabel = document.createElement('label');
    nameLabel.htmlFor = 'simulatedBillerName';
    nameLabel.textContent = 'Beneficiário (simulado)';
    const nameInput = document.createElement('input');
    nameInput.id = 'simulatedBillerName';
    nameInput.name = 'simulatedBillerName';
    nameInput.type = 'text';
    nameInput.maxLength = 120;
    nameInput.required = true;
    nameInput.placeholder = 'Ex.: Companhia de Energia';
    nameGroup.append(nameLabel, nameInput);

    const amountGroup = document.createElement('div');
    amountGroup.className = 'form-group';
    const amountLabel = document.createElement('label');
    amountLabel.htmlFor = 'simulatedPaymentAmount';
    amountLabel.textContent = 'Valor do pagamento (R$)';
    const amountInput = document.createElement('input');
    amountInput.id = 'simulatedPaymentAmount';
    amountInput.name = 'simulatedPaymentAmount';
    amountInput.type = 'text';
    amountInput.inputMode = 'decimal';
    amountInput.required = true;
    amountInput.placeholder = '0,00';
    amountGroup.append(amountLabel, amountInput);

    const note = document.createElement('small');
    note.className = 'input-help';
    note.textContent = 'Ambiente acadêmico simulado: o código não consulta boletos reais. Informe o beneficiário e o valor para registrar um pagamento fictício.';
    if (button) {
      button.before(nameGroup, amountGroup, note);
    } else {
      form.append(nameGroup, amountGroup, note);
    }
  }

  async function loadSourceAccount() {
    try {
      const me = await api('/accounts/me');
      const source = qs('.source-account', stepConfirmation);
      if (source) {
        const strong = qs('strong', source);
        const spans = $$('span', source);
        if (strong) strong.textContent = 'Conta corrente';
        if (spans[1]) spans[1].textContent = 'Conta ' + me.account.accountNumber;
      }
    } catch (error) {
      displayError(error.message);
    }
  }

  form?.addEventListener('submit', (event) => {
    event.preventDefault();
    if (state.busy) return;
    displayError('');
    const beneficiary = $('simulatedBillerName')?.value.trim() || '';
    const cents = amountToCents($('simulatedPaymentAmount')?.value || '');
    const reference = code?.value.trim() || '';
    if (reference.length < 3) return displayError('Informe o código de referência do pagamento.');
    if (!beneficiary) return displayError('Informe o beneficiário do pagamento simulado.');
    if (!Number.isSafeInteger(cents) || cents <= 0) return displayError('Informe um valor maior que R$ 0,00.');

    state.code = reference;
    state.billerName = beneficiary;
    state.amountCents = cents;
    state.idempotencyKey = randomKey();

    if ($('paymentBeneficiary')) $('paymentBeneficiary').textContent = beneficiary;
    if ($('paymentDescription')) $('paymentDescription').textContent = 'Pagamento fictício · Referência ' + reference;
    if ($('paymentValue')) $('paymentValue').textContent = money(cents);
    if ($('paymentUpdatedValue')) $('paymentUpdatedValue').textContent = money(cents);
    if ($('paymentDueDate')) $('paymentDueDate').textContent = 'Não informado';
    setStep(2);
  });

  backButton?.addEventListener('click', () => setStep(1));

  confirmButton?.addEventListener('click', async () => {
    if (state.busy || !state.billerName || !state.amountCents) return;
    state.busy = true;
    confirmButton.disabled = true;
    const spinner = $('confirmButtonSpinner');
    if (spinner) spinner.hidden = false;
    try {
      const result = await api('/payments/create', {
        method: 'POST',
        headers: { 'Idempotency-Key': state.idempotencyKey },
        body: JSON.stringify({ billerName: state.billerName, amountCents: state.amountCents })
      });
      state.result = result;
      if ($('resultBeneficiary')) $('resultBeneficiary').textContent = state.billerName;
      if ($('resultValue')) $('resultValue').textContent = money(result.amountCents || state.amountCents);
      if ($('resultDateTime')) $('resultDateTime').textContent = new Date(result.createdAt || Date.now()).toLocaleString('pt-BR');
      if ($('resultTransactionId')) $('resultTransactionId').textContent = String(result.transactionId || '—');
      setStep(3);
      if ($('paymentAlert')) {
        $('paymentAlert').hidden = false;
        $('paymentAlert').className = 'payment-alert success';
        $('paymentAlert').textContent = 'Pagamento fictício registrado com sucesso.';
      }
    } catch (error) {
      displayError(error.message || 'Não foi possível concluir o pagamento.');
    } finally {
      state.busy = false;
      confirmButton.disabled = false;
      if (spinner) spinner.hidden = true;
    }
  });

  newButton?.addEventListener('click', () => {
    form?.reset();
    state.billerName = '';
    state.amountCents = 0;
    state.code = '';
    state.idempotencyKey = null;
    state.result = null;
    displayError('');
    setStep(1);
  });
  receiptButton?.addEventListener('click', () => window.print());
  $('closeMfa')?.addEventListener('click', () => { if ($('mfaModal')) $('mfaModal').hidden = true; });
  $$('.modal-overlay').forEach((modal) => modal.addEventListener('click', (event) => { if (event.target === modal) modal.hidden = true; }));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') $$('.modal-overlay').forEach((modal) => { modal.hidden = true; }); });

  addSimulationFields();
  setStep(1);
  loadSourceAccount();
});


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

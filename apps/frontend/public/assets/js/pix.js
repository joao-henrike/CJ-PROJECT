'use strict';

(() => {
  const $ = (id) => document.getElementById(id);
  const qs = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));
  const tokenKey = 'bankToken';
  const state = { account: null, recipient: null, key: '', amountCents: 0, transaction: null, idempotencyKey: null, busy: false };
  const elements = {
    recipientStep: $('recipientStep'), confirmationStep: $('confirmationStep'), resultStep: $('resultStep'),
    pixKeyType: $('pixKeyType'), pixKey: $('pixKey'), pixKeyError: $('pixKeyError'), consultPixKey: $('consultPixKey'),
    recipientCard: $('recipientCard'), recipientName: $('recipientName'), recipientInstitution: $('recipientInstitution'),
    recipientDocument: $('recipientDocument'), pixAmount: $('pixAmount'), pixAmountError: $('pixAmountError'),
    continuePix: $('continuePix'), backToRecipient: $('backToRecipient'), confirmPix: $('confirmPix'),
    confirmationRecipient: $('confirmationRecipient'), confirmationInstitution: $('confirmationInstitution'),
    confirmationKey: $('confirmationKey'), confirmationAmount: $('confirmationAmount'),
    resultIcon: $('resultIcon'), resultStatus: $('resultStatus'), resultTitle: $('resultTitle'),
    resultDescription: $('resultDescription'), resultAmount: $('resultAmount'), transactionId: $('transactionId'),
    resultRecipient: $('resultRecipient'), resultDate: $('resultDate'), receiptButton: $('receiptButton'),
    mfaModal: $('mfaModal'), closeMfa: $('closeMfa'), mfaCode: $('mfaCode'), mfaError: $('mfaError'),
    confirmMfa: $('confirmMfa'), receiptModal: $('receiptModal'), closeReceipt: $('closeReceipt'),
    closeReceiptButton: $('closeReceiptButton')
  };

  // Add support for verified E.164 phone keys at runtime without editing original HTML/CSS.
  if (elements.pixKeyType && !Array.from(elements.pixKeyType.options).some((option) => option.value === 'telefone' || option.value === 'phone')) {
    const phoneOption = document.createElement('option');
    phoneOption.value = 'telefone';
    phoneOption.textContent = 'Telefone (verificado)';
    elements.pixKeyType.appendChild(phoneOption);
  }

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
    if (!response.ok) throw new Error(data.error || data.detail || data.message || ('Erro HTTP ' + response.status));
    return data;
  }

  function parseMoneyCents(value) {
    let s = String(value || '').trim().replace(/\s/g, '').replace(/R\$/i, '');
    if (!s) return NaN;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    return Number.isFinite(n) ? Math.round(n * 100) : NaN;
  }
  function money(cents) {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(cents || 0) / 100);
  }
  function showError(element, value) { if (element) element.textContent = value || ''; }
  function setStep(step) {
    state.step = step;
    if (elements.recipientStep) elements.recipientStep.hidden = step !== 1;
    if (elements.confirmationStep) elements.confirmationStep.hidden = step !== 2;
    if (elements.resultStep) elements.resultStep.hidden = step !== 3;
    $$('.steps .step').forEach((node, index) => {
      node.classList.toggle('active', index + 1 === step);
      node.classList.toggle('completed', index + 1 < step);
    });
    const indicator = qs('.step-indicator');
    if (indicator) indicator.textContent = 'Etapa ' + step + ' de 3';
  }
  function generateKey() {
    return crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + '-' + Math.random().toString(16).slice(2);
  }

  async function loadAccount() {
    try {
      const me = await api('/accounts/me');
      state.account = me.account;
      const source = qs('.account-source');
      const strong = qs('strong', source);
      const balance = qs('.available-balance', source);
      if (strong) strong.textContent = 'Conta ' + me.account.accountNumber;
      if (balance) balance.textContent = 'Saldo disponível: ' + money(me.account.availableBalanceCents ?? me.account.balanceCents);
      const dashboardLink = qs('a[href="/dashboard"]');
      if (dashboardLink) dashboardLink.href = '/dashboard.html';
    } catch (error) {
      showError(elements.pixAmountError, error.message || 'Não foi possível carregar a conta.');
    }
  }

  async function consultPixKey() {
    showError(elements.pixKeyError, '');
    const key = elements.pixKey?.value.trim() || '';
    if (!key) return showError(elements.pixKeyError, 'Informe a chave Pix ou o identificador do destinatário.');
    const keyType = elements.pixKeyType?.value || '';
    let normalizedKey = key;
    if (keyType === 'telefone' || keyType === 'phone') {
      normalizedKey = key.replace(/[()\s-]/g, '');
      if (!/^\+[1-9][0-9]{7,14}$/.test(normalizedKey)) {
        return showError(elements.pixKeyError, 'Informe o telefone internacional completo, por exemplo +5511999999999.');
      }
    } else if (keyType === 'cpf') {
      normalizedKey = key.replace(/\D/g, '');
      if (normalizedKey.length !== 11) return showError(elements.pixKeyError, 'Informe um CPF com 11 dígitos.');
    } else if (keyType === 'email') {
      normalizedKey = key.toLowerCase();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedKey)) return showError(elements.pixKeyError, 'Informe um endereço de e-mail válido.');
    } else if (keyType === 'aleatoria' && key.length < 20) {
      return showError(elements.pixKeyError, 'Informe a chave aleatória completa.');
    }
    if (elements.consultPixKey) elements.consultPixKey.disabled = true;
    try {
      const recipient = await api('/accounts/lookup/' + encodeURIComponent(normalizedKey));
      state.key = normalizedKey;
      state.recipient = recipient;
      if (elements.recipientName) elements.recipientName.textContent = recipient.holderName || 'Destinatário';
      if (elements.recipientInstitution) elements.recipientInstitution.textContent = 'Banco Aurora · ambiente simulado';
      if (elements.recipientDocument) elements.recipientDocument.textContent = 'Documento não fornecido pela API';
      if (elements.recipientCard) elements.recipientCard.hidden = false;
    } catch (error) {
      state.recipient = null;
      if (elements.recipientCard) elements.recipientCard.hidden = true;
      showError(elements.pixKeyError, error.message || 'Chave Pix não encontrada.');
    } finally {
      if (elements.consultPixKey) elements.consultPixKey.disabled = false;
    }
  }

  function continueToConfirmation() {
    showError(elements.pixAmountError, '');
    const rawKey = elements.pixKey?.value.trim() || '';
    const keyType = elements.pixKeyType?.value || '';
    const key = keyType === 'cpf' ? rawKey.replace(/\D/g, '') :
      keyType === 'email' ? rawKey.toLowerCase() :
      (keyType === 'telefone' || keyType === 'phone') ? rawKey.replace(/[()\s-]/g, '') : rawKey;
    const cents = parseMoneyCents(elements.pixAmount?.value);
    if (!state.recipient || key !== state.key) return showError(elements.pixKeyError, 'Consulte novamente o destinatário antes de continuar.');
    if (!Number.isSafeInteger(cents) || cents <= 0) return showError(elements.pixAmountError, 'Informe um valor maior que R$ 0,00.');
    if (!state.account) return showError(elements.pixAmountError, 'Os dados da conta não estão disponíveis.');
    if (cents > Number(state.account.availableBalanceCents ?? state.account.balanceCents)) return showError(elements.pixAmountError, 'Saldo disponível insuficiente.');
    if (state.amountCents !== cents) state.idempotencyKey = null;
    state.amountCents = cents;
    if (elements.confirmationRecipient) elements.confirmationRecipient.textContent = state.recipient.holderName || 'Destinatário';
    if (elements.confirmationInstitution) elements.confirmationInstitution.textContent = 'Banco Aurora · ambiente simulado';
    if (elements.confirmationKey) elements.confirmationKey.textContent = state.key;
    if (elements.confirmationAmount) elements.confirmationAmount.textContent = money(cents);
    setStep(2);
  }

  async function confirmPix() {
    if (state.busy || !state.recipient || !state.amountCents) return;
    state.busy = true;
    if (elements.confirmPix) elements.confirmPix.disabled = true;
    const oldText = elements.confirmPix?.textContent || 'Confirmar Pix';
    if (elements.confirmPix) elements.confirmPix.textContent = 'Processando...';
    try {
      const result = await api('/accounts/pix/transfers', {
        method: 'POST',
        headers: { 'Idempotency-Key': state.idempotencyKey || (state.idempotencyKey = generateKey()) },
        body: JSON.stringify({ pixKey: state.key, amountCents: state.amountCents })
      });
      state.transaction = result;
      if (elements.resultStatus) elements.resultStatus.textContent = 'Concluído';
      if (elements.resultTitle) elements.resultTitle.textContent = 'Pix enviado com sucesso';
      if (elements.resultDescription) elements.resultDescription.textContent = 'O backend confirmou a operação.';
      if (elements.resultAmount) elements.resultAmount.textContent = money(result.amountCents || state.amountCents);
      if (elements.transactionId) elements.transactionId.textContent = String(result.transactionId || '—');
      if (elements.resultRecipient) elements.resultRecipient.textContent = state.recipient.holderName || 'Destinatário';
      if (elements.resultDate) elements.resultDate.textContent = new Date(result.createdAt || Date.now()).toLocaleString('pt-BR');
      setStep(3);
    } catch (error) {
      showError(elements.pixAmountError, error.message || 'Não foi possível concluir o Pix.');
    } finally {
      state.busy = false;
      if (elements.confirmPix) {
        elements.confirmPix.disabled = false;
        elements.confirmPix.textContent = oldText;
      }
    }
  }

  function openReceipt() {
    if (!elements.receiptModal) return;
    const values = {};
    $$('.receipt-row', elements.receiptModal).forEach((row) => {
      const label = qs('span', row);
      const strong = qs('strong', row);
      if (!label || !strong) return;
      const name = label.textContent.trim().toLowerCase();
      if (name.includes('status')) values.status = strong;
      if (name.includes('valor')) values.amount = strong;
      if (name.includes('destinatário')) values.recipient = strong;
      if (name.includes('instituição')) values.institution = strong;
      if (name.includes('chave')) values.key = strong;
      if (name.includes('transação')) values.id = strong;
      if (name.includes('data')) values.date = strong;
    });
    if (values.status) values.status.textContent = 'Concluído';
    if (values.amount) values.amount.textContent = money(state.amountCents);
    if (values.recipient) values.recipient.textContent = state.recipient?.holderName || '—';
    if (values.institution) values.institution.textContent = 'Banco Aurora';
    if (values.key) values.key.textContent = state.key;
    if (values.id) values.id.textContent = String(state.transaction?.transactionId || '—');
    if (values.date) values.date.textContent = new Date(state.transaction?.createdAt || Date.now()).toLocaleString('pt-BR');
    elements.receiptModal.hidden = false;
  }

  elements.consultPixKey?.addEventListener('click', consultPixKey);
  elements.pixKey?.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); consultPixKey(); } });
  elements.pixKey?.addEventListener('input', () => {
    state.recipient = null;
    state.idempotencyKey = null;
    if (elements.recipientCard) elements.recipientCard.hidden = true;
    showError(elements.pixKeyError, '');
  });
  elements.pixKeyType?.addEventListener('change', () => {
    state.recipient = null;
    state.key = '';
    state.idempotencyKey = null;
    if (elements.recipientCard) elements.recipientCard.hidden = true;
    showError(elements.pixKeyError, '');
  });
  elements.pixAmount?.addEventListener('input', () => {
    if (parseMoneyCents(elements.pixAmount.value) !== state.amountCents) state.idempotencyKey = null;
    showError(elements.pixAmountError, '');
  });
  elements.continuePix?.addEventListener('click', continueToConfirmation);
  elements.backToRecipient?.addEventListener('click', () => setStep(1));
  elements.confirmPix?.addEventListener('click', confirmPix);
  elements.receiptButton?.addEventListener('click', openReceipt);
  elements.closeReceipt?.addEventListener('click', () => { if (elements.receiptModal) elements.receiptModal.hidden = true; });
  elements.closeReceiptButton?.addEventListener('click', () => { if (elements.receiptModal) elements.receiptModal.hidden = true; });
  elements.closeMfa?.addEventListener('click', () => { if (elements.mfaModal) elements.mfaModal.hidden = true; });
  $$('.modal-overlay').forEach((modal) => modal.addEventListener('click', (event) => { if (event.target === modal) modal.hidden = true; }));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') $$('.modal-overlay').forEach((modal) => { modal.hidden = true; }); });

  setStep(1);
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

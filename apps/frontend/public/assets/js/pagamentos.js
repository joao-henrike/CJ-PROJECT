
'use strict';

(() => {
  function initPayments() {
    const $ = (id) => document.getElementById(id);
    const qs = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

    const form = $('paymentCodeForm');
    const code = $('paymentCode');
    const codeError = $('paymentCodeError');
    const stepCode = $('paymentStepCode');
    const stepConfirmation = $('paymentStepConfirmation');
    const stepResult = $('paymentStepResult');
    const confirmButton = $('confirmPaymentButton');
    const backButton = $('backToPaymentCode');
    const newButton = $('newPaymentButton');
    const receiptButton = $('paymentReceiptButton');

    const tokenKey = 'bankToken';

    if (!form || !code || !stepCode) {
      console.error('Estrutura do formulário de pagamentos não encontrada.');
      return;
    }

    const state = {
      billerName: '',
      amountCents: 0,
      code: '',
      idempotencyKey: null,
      result: null,
      busy: false
    };

    // --------------------------------------------------
    // CAMPOS DO PAGAMENTO SIMULADO
    // --------------------------------------------------

    function addSimulationFields() {
      if ($('simulatedBillerName') && $('simulatedPaymentAmount')) {
        return;
      }

      const button = $('consultPaymentButton');

      if (!button || button.parentElement !== form) {
        console.error('Botão de consulta não encontrado dentro do formulário.');
        return;
      }

      const nameGroup = document.createElement('div');
      nameGroup.className = 'form-group';
      nameGroup.id = 'simulatedBillerGroup';

      const nameLabel = document.createElement('label');
      nameLabel.htmlFor = 'simulatedBillerName';
      nameLabel.textContent = 'Beneficiário';

      const nameInput = document.createElement('input');
      nameInput.type = 'text';
      nameInput.id = 'simulatedBillerName';
      nameInput.name = 'simulatedBillerName';
      nameInput.maxLength = 120;
      nameInput.required = true;
      nameInput.autocomplete = 'organization';
      nameInput.placeholder = 'Ex.: Companhia de Energia';

      nameGroup.append(nameLabel, nameInput);

      const amountGroup = document.createElement('div');
      amountGroup.className = 'form-group';
      amountGroup.id = 'simulatedAmountGroup';

      const amountLabel = document.createElement('label');
      amountLabel.htmlFor = 'simulatedPaymentAmount';
      amountLabel.textContent = 'Valor do pagamento (R$)';

      const amountInput = document.createElement('input');
      amountInput.type = 'text';
      amountInput.id = 'simulatedPaymentAmount';
      amountInput.name = 'simulatedPaymentAmount';
      amountInput.inputMode = 'decimal';
      amountInput.autocomplete = 'off';
      amountInput.required = true;
      amountInput.placeholder = '0,00';

      amountGroup.append(amountLabel, amountInput);

      const note = document.createElement('small');
      note.className = 'input-help';
      note.id = 'simulationNote';
      note.textContent =
        'Ambiente acadêmico simulado. Informe o beneficiário e o valor para registrar um pagamento fictício.';

      // Insere os campos dentro do formulário, antes do botão.
      form.insertBefore(nameGroup, button);
      form.insertBefore(amountGroup, button);
      form.insertBefore(note, button);

      console.info('Campos de pagamento inseridos com sucesso.');
    }

    // --------------------------------------------------
    // SESSÃO E API
    // --------------------------------------------------

    function requireSession() {
      const token = sessionStorage.getItem(tokenKey);

      if (!token) {
        window.location.replace('/login.html');
        throw new Error('Sua sessão expirou. Entre novamente.');
      }

      return token;
    }

    async function api(path, options = {}) {
      const token = requireSession();

      const headers = Object.assign({
        Accept: 'application/json',
        Authorization: 'Bearer ' + token
      }, options.headers || {});

      if (options.body) {
        headers['Content-Type'] = 'application/json';
      }

      let response;

      try {
        response = await fetch('/api' + path, {
          ...options,
          headers,
          cache: 'no-store'
        });
      } catch {
        throw new Error('Não foi possível conectar ao servidor.');
      }

      const data = await response.json().catch(() => ({}));

      if (
        response.status === 428 &&
        data.error === 'MFA_REQUIRED' &&
        !headers['X-Transaction-TOTP']
      ) {
        const totp = window.prompt(
          'Informe o código de 6 dígitos do aplicativo autenticador.'
        );

        if (!totp || !/^\d{6}$/.test(totp.trim())) {
          throw new Error('Código MFA obrigatório.');
        }

        return api(path, {
          ...options,
          headers: {
            ...options.headers,
            'X-Transaction-TOTP': totp.trim()
          }
        });
      }

      if (response.status === 401) {
        sessionStorage.removeItem(tokenKey);
        sessionStorage.removeItem('bankCustomerName');
        window.location.replace('/login.html');

        throw new Error('Sua sessão expirou. Entre novamente.');
      }

      if (!response.ok) {
        throw new Error(
          data.error ||
          data.detail ||
          data.message ||
          'Erro HTTP ' + response.status
        );
      }

      return data;
    }

    // --------------------------------------------------
    // FORMATAÇÃO DE VALORES
    // --------------------------------------------------

    function amountToCents(value) {
      let s = String(value || '')
        .trim()
        .replace(/\s/g, '')
        .replace(/R\$/gi, '');

      if (!s) return NaN;

      if (s.includes(',')) {
        s = s.replace(/\./g, '').replace(',', '.');
      } else if (/^\d{1,3}(\.\d{3})+$/.test(s)) {
        s = s.replace(/\./g, '');
      }

      const number = Number(s);

      if (!Number.isFinite(number)) return NaN;

      return Math.round(number * 100);
    }

    function money(cents) {
      return new Intl.NumberFormat('pt-BR', {
        style: 'currency',
        currency: 'BRL'
      }).format(Number(cents || 0) / 100);
    }

    function randomKey() {
      return crypto.randomUUID
        ? crypto.randomUUID()
        : Date.now() + '-' + Math.random().toString(16).slice(2);
    }

    // --------------------------------------------------
    // MENSAGENS
    // --------------------------------------------------

    function displayError(message) {
      if (codeError) {
        codeError.textContent = message || '';
      }

      if (code) {
        code.classList.toggle('input-error', Boolean(message));
        code.setAttribute('aria-invalid', message ? 'true' : 'false');
      }

      const alert = $('paymentAlert');

      if (alert) {
        alert.hidden = !message;
        alert.textContent = message || '';
        alert.className = 'alert payment-alert warning';
      }
    }

    function clearError() {
      displayError('');
    }

    // --------------------------------------------------
    // CONTROLE DAS ETAPAS
    // --------------------------------------------------

    function setStep(step) {
      stepCode.hidden = step !== 1;
      stepConfirmation.hidden = step !== 2;
      stepResult.hidden = step !== 3;

      const indicators = $$('.step-indicator .step');

      indicators.forEach((indicator, index) => {
        const number = index + 1;

        indicator.classList.toggle('active', number === step);
        indicator.classList.toggle('completed', number < step);
      });

      const lines = $$('.step-indicator .step-line');

      lines.forEach((line, index) => {
        line.classList.toggle('completed', index < step - 1);
      });

      const indicator = qs('.step-indicator');

      if (indicator) {
        indicator.setAttribute('aria-label', 'Etapa ' + step + ' de 3');
      }

      window.scrollTo({
        top: 0,
        behavior: 'smooth'
      });
    }

    // --------------------------------------------------
    // CONTA DE ORIGEM
    // --------------------------------------------------

    async function loadSourceAccount() {
      try {
        const me = await api('/accounts/me');

        const source = qs('.source-account', stepConfirmation);

        if (!source || !me.account) return;

        const strong = qs('strong', source);
        const spans = $$('span', source);

        if (strong) {
          strong.textContent = 'Conta corrente';
        }

        if (spans[1]) {
          spans[1].textContent =
            'Conta ' + me.account.accountNumber;
        }
      } catch (error) {
        displayError(error.message);
      }
    }

    // --------------------------------------------------
    // ETAPA 1: CONSULTAR PAGAMENTO
    // --------------------------------------------------

    form.addEventListener('submit', (event) => {
      event.preventDefault();

      if (state.busy) return;

      clearError();

      const beneficiary = $('simulatedBillerName')?.value.trim() || '';
      const amountValue = $('simulatedPaymentAmount')?.value || '';
      const cents = amountToCents(amountValue);
      const reference = code.value.trim();

      if (reference.length < 3) {
        displayError('Informe o código de referência do pagamento.');
        code.focus();
        return;
      }

      if (!beneficiary) {
        displayError('Informe o beneficiário do pagamento.');
        $('simulatedBillerName').focus();
        return;
      }

      if (!Number.isSafeInteger(cents) || cents <= 0) {
        displayError('Informe um valor maior que R$ 0,00.');
        $('simulatedPaymentAmount').focus();
        return;
      }

      // Guarda os dados para as próximas etapas.
      state.code = reference;
      state.billerName = beneficiary;
      state.amountCents = cents;
      state.idempotencyKey = randomKey();

      // Atualiza o resumo da confirmação.
      $('paymentBeneficiary').textContent = beneficiary;

      $('paymentDescription').textContent =
        'Pagamento fictício · Referência ' + reference;

      $('paymentValue').textContent = money(cents);

      $('paymentUpdatedValue').textContent = money(cents);

      $('paymentDueDate').textContent = 'Não informado';

      // Avança para a etapa 2.
      setStep(2);
    });

    // --------------------------------------------------
    // VOLTAR PARA ETAPA 1
    // --------------------------------------------------

    backButton?.addEventListener('click', () => {
      clearError();
      setStep(1);
    });

    // --------------------------------------------------
    // ETAPA 2: CONFIRMAR PAGAMENTO
    // --------------------------------------------------

    confirmButton?.addEventListener('click', async () => {
      if (
        state.busy ||
        !state.billerName ||
        !state.amountCents ||
        !state.idempotencyKey
      ) {
        return;
      }

      state.busy = true;
      confirmButton.disabled = true;
      confirmButton.classList.add('loading');

      const spinner = $('confirmButtonSpinner');

      if (spinner) spinner.hidden = false;

      clearError();

      try {
        const result = await api('/payments/create', {
          method: 'POST',
          headers: {
            'Idempotency-Key': state.idempotencyKey
          },
          body: JSON.stringify({
            billerName: state.billerName,
            amountCents: state.amountCents
          })
        });

        state.result = result;

        $('resultBeneficiary').textContent = state.billerName;

        $('resultValue').textContent = money(
          result.amountCents || state.amountCents
        );

        $('resultDateTime').textContent = new Date(
          result.createdAt || Date.now()
        ).toLocaleString('pt-BR');

        $('resultTransactionId').textContent =
          String(result.transactionId || '—');

        setStep(3);

        const alert = $('paymentAlert');

        if (alert) {
          alert.hidden = false;
          alert.className = 'alert payment-alert success';
          alert.textContent =
            'Pagamento fictício registrado com sucesso.';
        }

      } catch (error) {
        displayError(
          error.message || 'Não foi possível concluir o pagamento.'
        );

      } finally {
        state.busy = false;
        confirmButton.disabled = false;
        confirmButton.classList.remove('loading');

        if (spinner) spinner.hidden = true;
      }
    });

    // --------------------------------------------------
    // NOVO PAGAMENTO
    // --------------------------------------------------

    newButton?.addEventListener('click', () => {
      if (state.busy) return;

      form.reset();

      state.billerName = '';
      state.amountCents = 0;
      state.code = '';
      state.idempotencyKey = null;
      state.result = null;

      clearError();

      setStep(1);

      code.focus();
    });

    // --------------------------------------------------
    // COMPROVANTE
    // --------------------------------------------------

    receiptButton?.addEventListener('click', () => {
      window.print();
    });

    // --------------------------------------------------
    // MODAL MFA
    // --------------------------------------------------

    $('closeMfa')?.addEventListener('click', () => {
      const modal = $('mfaModal');

      if (modal) modal.hidden = true;
    });

    $$('.modal-overlay').forEach((modal) => {
      modal.addEventListener('click', (event) => {
        if (event.target === modal) {
          modal.hidden = true;
        }
      });
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        $$('.modal-overlay').forEach((modal) => {
          modal.hidden = true;
        });
      }
    });

    // --------------------------------------------------
    // LOGOUT
    // --------------------------------------------------

    document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
      link.addEventListener('click', () => {
        sessionStorage.removeItem('bankToken');
        sessionStorage.removeItem('bankCustomerName');
        sessionStorage.removeItem('bankAuthMessage');
      });
    });

    // --------------------------------------------------
    // INICIALIZAÇÃO
    // --------------------------------------------------

    addSimulationFields();
    setStep(1);

    loadSourceAccount();

    console.info('Sistema de pagamentos inicializado.');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initPayments, { once: true });
  } else {
    initPayments();
  }
})();

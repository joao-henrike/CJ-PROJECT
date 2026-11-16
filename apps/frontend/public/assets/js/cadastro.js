'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const $ = (id) => document.getElementById(id);
  const form = $('firstAccessForm');
  const stepIdentification = $('stepIdentification');
  const stepCredentials = $('stepCredentials');
  const stepEmailVerification = $('stepEmailVerification');
  const successState = $('successState');
  const continueIdentification = $('continueIdentification');
  const continueCredentials = $('continueCredentials');
  const backToValidation = $('backToValidation');
  const verifyEmailCode = $('verifyEmailCode');
  const resendEmailCode = $('resendEmailCode');
  const cpf = $('cpf');
  const email = $('email');
  const phone = $('phone');
  const senha = $('senha');
  const confirmacaoSenha = $('confirmacaoSenha');
  const emailCode = $('emailCode');
  const togglePassword = $('togglePassword');
  const toggleConfirmPassword = $('toggleConfirmPassword');
  const tokenKey = 'bankToken';
  let challengeId = null;

  // A API exige nome completo. A entrada dinamica preserva o layout original.
  let fullName = $('fullName');
  if (!fullName && stepIdentification && continueIdentification) {
    const group = document.createElement('div');
    group.className = 'form-group';
    const label = document.createElement('label');
    label.htmlFor = 'fullName';
    label.textContent = 'Nome completo';
    fullName = document.createElement('input');
    fullName.id = 'fullName';
    fullName.name = 'fullName';
    fullName.type = 'text';
    fullName.autocomplete = 'name';
    fullName.maxLength = 120;
    fullName.required = true;
    group.append(label, fullName);
    continueIdentification.before(group);
  }

  const digits = (value) => String(value || '').replace(/\D/g, '');
  function showError(element, message) {
    if (!element) return;
    element.textContent = message || '';
    if (element.classList.contains('alert')) element.hidden = !message;
  }
  function setFieldError(input, id, message) {
    input?.classList.toggle('input-error', Boolean(message));
    input?.setAttribute('aria-invalid', message ? 'true' : 'false');
    showError($(id), message);
  }
  function cpfFormat(value) {
    const d = digits(value).slice(0, 11);
    if (d.length > 9) return d.replace(/^(\d{3})(\d{3})(\d{3})(\d{1,2})$/, '$1.$2.$3-$4');
    if (d.length > 6) return d.replace(/^(\d{3})(\d{3})(\d+)$/, '$1.$2.$3');
    if (d.length > 3) return d.replace(/^(\d{3})(\d+)$/, '$1.$2');
    return d;
  }

  function showStep(step) {
    if (stepIdentification) stepIdentification.hidden = step !== 1;
    if (stepCredentials) stepCredentials.hidden = step !== 2;
    if (stepEmailVerification) stepEmailVerification.hidden = step !== 3;
    if (successState) successState.hidden = true;
    document.querySelectorAll('.form-step').forEach((element) => {
      element.classList.toggle('active', !element.hidden);
    });
    const indicator = document.querySelector('.step-indicator');
    indicator?.setAttribute('aria-label', 'Etapa ' + step + ' de 3');
    indicator?.querySelectorAll('.step').forEach((span, index) => {
      span.classList.toggle('active', index + 1 === step);
    });
  }
  function toggle(input, button) {
    button?.addEventListener('click', () => {
      if (!input) return;
      input.type = input.type === 'password' ? 'text' : 'password';
      button.setAttribute('aria-label', input.type === 'password' ? 'Mostrar senha' : 'Ocultar senha');
      input.focus();
    });
  }
  async function postJson(path, body) {
    const response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      cache: 'no-store',
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || data.detail || data.message || 'Nao foi possivel completar a operacao.');
    }
    return data;
  }

  toggle(senha, togglePassword);
  toggle(confirmacaoSenha, toggleConfirmPassword);
  cpf?.addEventListener('input', () => {
    cpf.value = cpfFormat(cpf.value);
    setFieldError(cpf, 'cpfError', '');
    showError($('identificationError'), '');
  });
  email?.addEventListener('input', () => setFieldError(email, 'emailError', ''));
  phone?.addEventListener('input', () => setFieldError(phone, 'phoneError', ''));

  continueIdentification?.addEventListener('click', () => {
    showError($('identificationError'), '');
    const cpfDigits = digits(cpf?.value);
    if (cpfDigits.length !== 11) {
      setFieldError(cpf, 'cpfError', 'Informe um CPF com 11 digitos.');
      cpf?.focus();
      return;
    }
    if (!fullName?.value.trim()) {
      showError($('identificationError'), 'Informe seu nome completo.');
      fullName?.focus();
      return;
    }
    if (!email?.value.trim() || !email.checkValidity()) {
      setFieldError(email, 'emailError', 'Informe um e-mail valido.');
      email?.focus();
      return;
    }
    const rawPhone = phone?.value.trim() || '';
    const numeric = digits(rawPhone);
    if (rawPhone && !(rawPhone.startsWith('+') ? numeric.length >= 8 && numeric.length <= 15
      : (numeric.length === 10 || numeric.length === 11))) {
      setFieldError(phone, 'phoneError', 'Use telefone brasileiro com DDD ou formato + internacional.');
      phone?.focus();
      return;
    }
    showStep(2);
    senha?.focus();
  });

  backToValidation?.addEventListener('click', (event) => {
    event.preventDefault();
    showError($('credentialsError'), '');
    showStep(1);
    cpf?.focus();
  });

  continueCredentials?.addEventListener('click', async () => {
    showError($('credentialsError'), '');
    setFieldError(senha, 'senhaError', '');
    setFieldError(confirmacaoSenha, 'confirmacaoSenhaError', '');

    const password = senha?.value || '';
    const confirmation = confirmacaoSenha?.value || '';
    let valid = true;
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setFieldError(senha, 'senhaError', 'Use pelo menos 8 caracteres com letras e numeros.');
      valid = false;
    }
    if (password !== confirmation) {
      setFieldError(confirmacaoSenha, 'confirmacaoSenhaError', 'As senhas nao coincidem.');
      valid = false;
    }
    if (!valid) return;

    continueCredentials.disabled = true;
    const oldText = continueCredentials.textContent;
    continueCredentials.textContent = 'Enviando codigo...';
    try {
      const cpfDigits = digits(cpf.value);
      const data = await postJson('/api/auth/signup/start', {
        fullName: fullName.value.trim(),
        username: cpfDigits,
        documentId: cpfDigits,
        password,
        email: email.value.trim(),
        phone: phone?.value.trim() || null,
      });
      if (!data.challengeId) throw new Error('O servidor nao confirmou o envio do codigo.');
      challengeId = data.challengeId;
      $('verificationDestination').textContent = 'Confira a caixa de entrada de ' + email.value.trim() + '.';
      $('resendStatus').textContent = 'Aguarde 60 segundos antes de solicitar outro codigo.';
      resendEmailCode.disabled = true;
      window.setTimeout(() => { if (resendEmailCode) resendEmailCode.disabled = false; }, 60000);
      showStep(3);
      emailCode?.focus();
    } catch (error) {
      showError($('credentialsError'), error.message || 'Nao foi possivel enviar o codigo.');
    } finally {
      continueCredentials.disabled = false;
      continueCredentials.textContent = oldText;
    }
  });

  verifyEmailCode?.addEventListener('click', async () => {
    showError($('verificationError'), '');
    const code = emailCode?.value.trim() || '';
    if (!/^\d{6}$/.test(code)) {
      setFieldError(emailCode, 'emailCodeError', 'Informe os 6 digitos do e-mail.');
      emailCode?.focus();
      return;
    }
    verifyEmailCode.disabled = true;
    try {
      const data = await postJson('/api/auth/signup/verify', { challengeId, code });
      if (!data.token || !data.customer) throw new Error('O servidor nao criou uma sessao valida.');
      sessionStorage.setItem(tokenKey, data.token);
      sessionStorage.setItem('bankCustomerName', data.customer.fullName || '');
      if (form && successState) {
        form.hidden = true;
        successState.hidden = false;
        successState.scrollIntoView({ behavior: 'smooth', block: 'start' });
        window.setTimeout(() => window.location.assign('/dashboard.html'), 900);
      } else {
        window.location.assign('/dashboard.html');
      }
    } catch (error) {
      showError($('verificationError'), error.message || 'Codigo nao confirmado.');
    } finally {
      verifyEmailCode.disabled = false;
    }
  });

  resendEmailCode?.addEventListener('click', async () => {
    if (!challengeId) return;
    resendEmailCode.disabled = true;
    showError($('verificationError'), '');
    try {
      await postJson('/api/auth/signup/resend', { challengeId });
      $('resendStatus').textContent = 'Outro codigo foi enviado. Aguarde 60 segundos para reenviar.';
      window.setTimeout(() => { if (resendEmailCode) resendEmailCode.disabled = false; }, 60000);
    } catch (error) {
      showError($('verificationError'), error.message || 'Falha no reenvio.');
      resendEmailCode.disabled = false;
    }
  });

  form?.addEventListener('submit', (event) => event.preventDefault());
  if (sessionStorage.getItem(tokenKey)) window.location.replace('/dashboard.html');
  else showStep(1);
});

// Logout das paginas existentes, sem modificar seus contratos.
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

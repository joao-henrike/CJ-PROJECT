'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const $ = (id) => document.getElementById(id);
  const form = $('firstAccessForm');
  const stepIdentification = $('stepIdentification');
  const stepCredentials = $('stepCredentials');
  const successState = $('successState');
  const continueIdentification = $('continueIdentification');
  const continueCredentials = $('continueCredentials');
  const backToValidation = $('backToValidation');
  const cpf = $('cpf');
  const senha = $('senha');
  const confirmacaoSenha = $('confirmacaoSenha');
  const togglePassword = $('togglePassword');
  const toggleConfirmPassword = $('toggleConfirmPassword');
  const identificationError = $('identificationError');
  const credentialsError = $('credentialsError');
  const tokenKey = 'bankToken';

  // A API atual exige nome completo. O campo é inserido em runtime para
  // preservar os HTML/CSS originais e não inventar a identidade do titular.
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
    if (element) element.textContent = message || '';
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
    if (successState) successState.hidden = true;
    document.querySelectorAll('.form-step').forEach((el) => {
      el.classList.toggle('active', (step === 1 && el === stepIdentification) || (step === 2 && el === stepCredentials));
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
  toggle(senha, togglePassword);
  toggle(confirmacaoSenha, toggleConfirmPassword);

  cpf?.addEventListener('input', () => {
    cpf.value = cpfFormat(cpf.value);
    setFieldError(cpf, 'cpfError', '');
    showError(identificationError, '');
  });

  continueIdentification?.addEventListener('click', () => {
    showError(identificationError, '');
    setFieldError(cpf, 'cpfError', '');
    const cpfDigits = digits(cpf?.value);
    if (cpfDigits.length !== 11) {
      setFieldError(cpf, 'cpfError', 'Informe um CPF com 11 dígitos.');
      cpf?.focus();
      return;
    }
    if (!fullName?.value.trim()) {
      showError(identificationError, 'Informe seu nome completo.');
      fullName?.focus();
      return;
    }
    showStep(2);
    senha?.focus();
  });

  backToValidation?.addEventListener('click', (event) => {
    event.preventDefault();
    showError(credentialsError, '');
    showStep(1);
    cpf?.focus();
  });

  continueCredentials?.addEventListener('click', async () => {
    showError(credentialsError, '');
    setFieldError(senha, 'senhaError', '');
    setFieldError(confirmacaoSenha, 'confirmacaoSenhaError', '');

    const password = senha?.value || '';
    const confirmation = confirmacaoSenha?.value || '';
    let valid = true;
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setFieldError(senha, 'senhaError', 'A senha deve ter pelo menos 8 caracteres e conter letras e números.');
      valid = false;
    }
    if (password !== confirmation) {
      setFieldError(confirmacaoSenha, 'confirmacaoSenhaError', 'As senhas não coincidem.');
      valid = false;
    }
    if (!valid) return;

    continueCredentials.disabled = true;
    const oldText = continueCredentials.textContent;
    continueCredentials.textContent = 'Criando conta...';
    try {
      const cpfDigits = digits(cpf.value);
      const response = await fetch('/api/auth/signup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        cache: 'no-store',
        body: JSON.stringify({
          fullName: fullName.value.trim(),
          username: cpfDigits,
          documentId: cpfDigits,
          password
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || data.detail || data.message || 'Não foi possível concluir o cadastro.');
      if (!data.token || !data.customer) throw new Error('O servidor não retornou uma sessão válida.');
      sessionStorage.setItem(tokenKey, data.token);
      sessionStorage.setItem('bankCustomerName', data.customer.fullName || '');
      if (successState) {
        if (form) form.hidden = true;
        successState.hidden = false;
        successState.scrollIntoView({ behavior: 'smooth', block: 'start' });
        window.setTimeout(() => window.location.assign('/dashboard.html'), 900);
      } else {
        window.location.assign('/dashboard.html');
      }
    } catch (error) {
      showError(credentialsError, error.message || 'Não foi possível concluir o cadastro.');
    } finally {
      continueCredentials.disabled = false;
      continueCredentials.textContent = oldText || 'Continuar';
    }
  });

  form?.addEventListener('submit', (event) => event.preventDefault());
  if (sessionStorage.getItem(tokenKey)) window.location.replace('/dashboard.html');
  else showStep(1);
});


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

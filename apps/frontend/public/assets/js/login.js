'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const $ = (id) => document.getElementById(id);
  const form = $('loginForm');
  const cpf = $('cpf');
  const senha = $('senha');
  const loginError = $('loginError');
  const cpfError = $('cpfError');
  const senhaError = $('senhaError');
  const togglePassword = $('togglePassword');
  const eyeIcon = $('eyeIcon');
  const loginButton = $('loginButton');
  const loginButtonText = $('loginButtonText');
  const loginSpinner = $('loginSpinner');
  const firstAccess = $('firstAccess');

  const digits = (value) => String(value || '').replace(/\D/g, '');
  const tokenKey = 'bankToken';
  const nameKey = 'bankCustomerName';

  function messageFrom(data, fallback) {
    return data && (data.error || data.detail || data.message || data.mensagem) || fallback;
  }

  function showFieldError(input, errorElement, message) {
    if (errorElement) errorElement.textContent = message || '';
    if (input) {
      input.classList.toggle('input-error', Boolean(message));
      input.setAttribute('aria-invalid', message ? 'true' : 'false');
    }
  }

  function clearErrors() {
    showFieldError(cpf, cpfError, '');
    showFieldError(senha, senhaError, '');
    if (loginError) {
      loginError.textContent = '';
      loginError.hidden = true;
    }
  }

  function showLoginError(message) {
    if (!loginError) return;
    loginError.textContent = message;
    loginError.hidden = false;
  }

  async function postJson(url, body) {
    let response;
    try {
      response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        cache: 'no-store',
        body: JSON.stringify(body)
      });
    } catch {
      throw new Error('Não foi possível conectar ao servidor.');
    }

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(messageFrom(data, 'Não foi possível realizar o login.'));
      error.status = response.status;
      throw error;
    }
    return data;
  }

  if (togglePassword && senha) {
    togglePassword.addEventListener('click', () => {
      const show = senha.type === 'password';
      senha.type = show ? 'text' : 'password';
      togglePassword.setAttribute('aria-label', show ? 'Ocultar senha' : 'Mostrar senha');
      if (eyeIcon) eyeIcon.textContent = show ? '○' : '◉';
      senha.focus();
    });
  }

  cpf?.addEventListener('input', () => {
    if (/^[\d.\-/\s]*$/.test(cpf.value)) {
      const value = digits(cpf.value).slice(0, 11);
      let formatted = value;
      if (value.length > 9) formatted = value.replace(/^(\d{3})(\d{3})(\d{3})(\d{1,2}).*$/, '$1.$2.$3-$4');
      else if (value.length > 6) formatted = value.replace(/^(\d{3})(\d{3})(\d+).*$/, '$1.$2.$3');
      else if (value.length > 3) formatted = value.replace(/^(\d{3})(\d+).*$/, '$1.$2');
      cpf.value = formatted;
    }
    showFieldError(cpf, cpfError, '');
  });

  senha?.addEventListener('input', () => showFieldError(senha, senhaError, ''));

  firstAccess?.addEventListener('click', (event) => {
    event.preventDefault();
    window.location.assign('/cadastro.html');
  });

  // Mostra o login Google apenas se o backend confirmar que OAuth está configurado.
  const googleLink = document.createElement('a');
  googleLink.href = '/api/auth/google';
  googleLink.className = 'login-button';
  googleLink.style.display = 'block';
  googleLink.style.marginTop = '12px';
  googleLink.style.textAlign = 'center';
  googleLink.textContent = 'Entrar com Google';
  googleLink.hidden = true;
  firstAccess?.before(googleLink);

  fetch('/api/auth/health', { headers: { Accept: 'application/json' }, cache: 'no-store' })
    .then((response) => response.ok ? response.json() : null)
    .then((data) => { googleLink.hidden = data?.googleOauth !== true; })
    .catch(() => { googleLink.hidden = true; });

  form?.addEventListener('submit', async (event) => {
    event.preventDefault();
    clearErrors();

    const rawUser = cpf?.value.trim() || '';
    const username = /^[\d.\-/\s]+$/.test(rawUser) && digits(rawUser).length === 11
      ? digits(rawUser)
      : rawUser;
    const password = senha?.value || '';
    let valid = true;

    if (username.length < 3 || username.length > 60) {
      showFieldError(cpf, cpfError, 'Informe um CPF ou usuário válido.');
      valid = false;
    } else if (/^[\d.\-/\s]+$/.test(rawUser) && digits(rawUser).length !== 11) {
      showFieldError(cpf, cpfError, 'O CPF deve possuir 11 dígitos.');
      valid = false;
    }
    if (!password) {
      showFieldError(senha, senhaError, 'Informe sua senha.');
      valid = false;
    }
    if (!valid) return;

    if (loginButton) loginButton.disabled = true;
    if (loginButtonText) loginButtonText.textContent = 'Entrando...';
    if (loginSpinner) loginSpinner.hidden = false;

    try {
      const data = await postJson('/api/auth/login', { username, password });
      if (!data.token || !data.customer) {
        throw new Error('O servidor não retornou uma sessão válida.');
      }
      sessionStorage.setItem(tokenKey, data.token);
      sessionStorage.setItem(nameKey, data.customer.fullName || '');
      form.reset();
      window.location.assign('/dashboard.html');
    } catch (error) {
      showLoginError(error.status === 401
        ? 'Usuário ou senha inválidos.'
        : error.message || 'Não foi possível realizar o login. Tente novamente.');
      if (senha) senha.value = '';
    } finally {
      if (loginButton) loginButton.disabled = false;
      if (loginButtonText) loginButtonText.textContent = 'Entrar';
      if (loginSpinner) loginSpinner.hidden = true;
    }
  });

  const savedAuthMessage = sessionStorage.getItem('bankAuthMessage');
  if (savedAuthMessage) {
    showLoginError(savedAuthMessage);
    sessionStorage.removeItem('bankAuthMessage');
  }

  if (sessionStorage.getItem(tokenKey)) {
    window.location.replace('/dashboard.html');
  }
});


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

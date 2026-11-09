'use strict';

/* Rotinas compartilhadas pelas telas bancárias: sessão, API e MFA de transação. */
(() => {
  const TOKEN_KEY = 'bankToken';

  function logout() {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  }

  function token() {
    const value = sessionStorage.getItem(TOKEN_KEY);
    if (!value) {
      window.location.replace('/login.html');
      throw new Error('Sua sessão expirou. Entre novamente.');
    }
    return value;
  }

  function askTransactionMfa() {
    const modal = document.getElementById('mfaModal');
    const input = document.getElementById('mfaCode');
    const form = document.getElementById('mfaForm');
    const button = document.getElementById('confirmMfa');
    const close = modal?.querySelector('.modal-close');
    const errorLabel = document.getElementById('mfaError');

    if (!modal || !input || (!form && !button)) {
      return Promise.reject(new Error('Autenticação adicional indisponível nesta tela.'));
    }

    return new Promise((resolve, reject) => {
      const previousFocus = document.activeElement;
      const showError = (message) => {
        if (errorLabel) errorLabel.textContent = message;
        input.setAttribute('aria-invalid', message ? 'true' : 'false');
      };
      const cleanup = () => {
        modal.hidden = true;
        form?.removeEventListener('submit', submit);
        button?.removeEventListener('click', submit);
        close?.removeEventListener('click', cancel);
        modal.removeEventListener('click', outside);
        document.removeEventListener('keydown', escape);
        previousFocus?.focus?.();
      };
      const cancel = (event) => {
        event?.preventDefault();
        cleanup();
        reject(new Error('Autenticação cancelada.'));
      };
      const submit = (event) => {
        event.preventDefault();
        const value = input.value.trim();
        if (!/^\d{6}$/.test(value)) {
          showError('Informe os 6 dígitos do aplicativo autenticador.');
          input.focus();
          return;
        }
        cleanup();
        resolve(value);
      };
      const outside = (event) => { if (event.target === modal) cancel(event); };
      const escape = (event) => { if (event.key === 'Escape') cancel(event); };

      input.value = '';
      showError('');
      modal.hidden = false;
      form?.addEventListener('submit', submit);
      button?.addEventListener('click', submit);
      close?.addEventListener('click', cancel);
      modal.addEventListener('click', outside);
      document.addEventListener('keydown', escape);
      input.focus();
    });
  }

  async function api(path, options = {}) {
    const headers = { Accept: 'application/json', Authorization: 'Bearer ' + token(), ...(options.headers || {}) };
    if (options.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json';

    let response;
    try {
      response = await fetch('/api' + path, { ...options, headers, cache: 'no-store' });
    } catch {
      throw new Error('Não foi possível conectar ao servidor.');
    }

    const data = response.status === 204 ? {} : await response.json().catch(() => ({}));
    if (response.status === 401) {
      logout();
      window.location.replace('/login.html');
      throw new Error('Sua sessão expirou. Entre novamente.');
    }
    if (response.status === 428 && data.error === 'MFA_REQUIRED' && !headers['X-Transaction-TOTP']) {
      const code = await askTransactionMfa();
      return api(path, { ...options, headers: { ...(options.headers || {}), 'X-Transaction-TOTP': code } });
    }
    if (!response.ok) {
      const detail = data.error || data.detail || data.message;
      const message = typeof detail === 'string' ? detail : 'Erro HTTP ' + response.status;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
      link.addEventListener('click', logout);
    });
    // Botões de cabeçalho sem fluxo local levam às páginas existentes.
    if (!window.location.pathname.endsWith('/dashboard.html')) {
      document.querySelectorAll('.notification-button').forEach((button) => {
        button.addEventListener('click', () => window.location.assign('/dashboard.html#notificacoes'));
      });
    }
    if (!['/dashboard.html', '/conta.html', '/perfil.html'].includes(window.location.pathname)) {
      document.querySelectorAll('.profile-button').forEach((button) => {
        button.addEventListener('click', () => window.location.assign('/perfil.html'));
      });
    }
  });

  window.CJBank = Object.freeze({ api, logout });
})();

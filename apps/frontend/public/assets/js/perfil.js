'use strict';

document.addEventListener('DOMContentLoaded', () => {
  const $ = (id) => document.getElementById(id);
  const qs = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));
  const tokenKey = 'bankToken';
  const state = { profile: null };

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

  function setText(id, value) {
    const node = $(id);
    if (node) node.textContent = value == null || value === '' ? 'Não informado' : String(value);
  }

  function initials(name) {
    return String(name || '').trim().split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part.charAt(0).toUpperCase()).join('') || 'CA';
  }

  function setLoadError(error) {
    const container = qs('.profile-content');
    if (!container) return;
    let node = qs('.profile-load-error', container);
    if (!node) {
      node = document.createElement('div');
      node.className = 'security-notice profile-load-error';
      node.setAttribute('role', 'alert');
      container.prepend(node);
    }
    node.textContent = error || 'Não foi possível carregar o perfil.';
  }

  function renderProfile(profile) {
    const name = profile.fullName || sessionStorage.getItem('bankCustomerName') || 'Cliente Aurora';
    const accountNumber = profile.account && profile.account.accountNumber ? profile.account.accountNumber : '—';
    setText('topProfileName', name);
    setText('profileName', name);
    setText('fieldName', name);
    setText('fieldCpf', profile.documentId || 'Não informado');
    setText('profileEmail', 'Não informado pela API atual');
    setText('fieldEmail', 'Não informado pela API atual');
    setText('fieldPhone', 'Não informado pela API atual');
    const avatar = initials(name);
    setText('profileAvatar', avatar);
    setText('largeProfileAvatar', avatar);

    const mfaStatus = $('mfaStatus');
    if (mfaStatus) {
      mfaStatus.textContent = 'Não implementado no backend atual';
      mfaStatus.classList.remove('active');
      mfaStatus.classList.add('inactive');
    }

    const devices = qs('.devices-list, .devicesList, #devicesList');
    if (devices) devices.textContent = 'O backend atual não disponibiliza inventário de dispositivos.';
    const history = qs('.access-list');
    if (history) history.textContent = 'O backend atual não disponibiliza histórico de acessos.';
    const accountMeta = qs('.profile-content .section-label');
    if (accountMeta && profile.account && accountNumber) accountMeta.title = 'Conta ' + accountNumber;
  }

  function openPasswordModal() {
    const modal = $('passwordModal');
    if (!modal) return;
    $('passwordForm')?.reset();
    const message = $('passwordMessage');
    if (message) { message.textContent = ''; message.className = 'form-message'; }
    modal.hidden = false;
    $('currentPassword')?.focus();
  }

  function closePasswordModal() {
    const modal = $('passwordModal');
    if (modal) modal.hidden = true;
    $('passwordForm')?.reset();
    const message = $('passwordMessage');
    if (message) { message.textContent = ''; message.className = 'form-message'; }
  }

  function passwordMessage(message, kind) {
    const node = $('passwordMessage');
    if (!node) return;
    node.textContent = message;
    node.className = 'form-message ' + (kind || 'error');
  }

  $('changePasswordButton')?.addEventListener('click', openPasswordModal);
  $('closePasswordModal')?.addEventListener('click', closePasswordModal);
  $('cancelPasswordButton')?.addEventListener('click', closePasswordModal);
  $('passwordModal')?.addEventListener('click', (event) => {
    if (event.target === $('passwordModal')) closePasswordModal();
  });

  $('passwordForm')?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const currentPassword = $('currentPassword')?.value || '';
    const newPassword = $('newPassword')?.value || '';
    const confirmPassword = $('confirmPassword')?.value || '';
    if (!currentPassword || newPassword.length < 8) {
      passwordMessage('Informe a senha atual e uma nova senha com pelo menos 8 caracteres.', 'error');
      return;
    }
    if (newPassword !== confirmPassword) {
      passwordMessage('A confirmação da nova senha não corresponde.', 'error');
      $('confirmPassword')?.focus();
      return;
    }
    const button = $('passwordForm').querySelector('button[type="submit"]');
    const original = button?.textContent || 'Alterar senha';
    if (button) { button.disabled = true; button.textContent = 'Alterando...'; }
    try {
      await api('/auth/password', {
        method: 'PUT',
        body: JSON.stringify({ currentPassword: currentPassword, newPassword: newPassword })
      });
      passwordMessage('Senha alterada com sucesso.', 'success');
      window.setTimeout(closePasswordModal, 900);
    } catch (error) {
      passwordMessage(error.message || 'Não foi possível alterar a senha.', 'error');
    } finally {
      if (button) { button.disabled = false; button.textContent = original; }
    }
  });

  $('securityPreferencesButton')?.addEventListener('click', () => {
    window.alert('Preferências de segurança e MFA ainda não possuem API no backend. Nenhuma configuração foi alterada.');
  });
  qs('.profile-button')?.addEventListener('click', () => window.location.assign('/perfil.html'));
  $$('.modal-overlay').forEach((modal) => modal.addEventListener('click', (event) => {
    if (event.target === modal && modal.id === 'passwordModal') closePasswordModal();
  }));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closePasswordModal();
  });

  api('/accounts/me').then((profile) => {
    state.profile = profile;
    renderProfile(profile);
  }).catch((error) => setLoadError(error.message));
});
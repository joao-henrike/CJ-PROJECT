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

function money(value) {
    const cents = Number(value);

    if (!Number.isFinite(cents)) {
        return 'R$ 0,00';
    }

    return (cents / 100).toLocaleString('pt-BR', {
        style: 'currency',
        currency: 'BRL'
    });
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
      mfaStatus.textContent = 'Consulte a configuração atual na seção Conta e segurança.';
      mfaStatus.classList.remove('active');
      mfaStatus.classList.add('inactive');
    }

    const devices = qs('.devices-list, .devicesList, #devicesList');
    if (devices) devices.textContent = 'As sessões registradas e seus controles estão na seção Conta e segurança.';
    const history = qs('.access-list');
    if (history) history.textContent = 'O histórico de autenticação está disponível na seção Conta e segurança.';
    const accountMeta = qs('.profile-content .section-label');
    if (accountMeta && profile.account && accountNumber) accountMeta.title = 'Conta ' + accountNumber;
  }

  function createPixKeysSection() {
    const container = qs('.profile-content');
    if (!container) return null;
    let section = qs('.pix-keys-card', container);
    if (section) return section;

    section = document.createElement('section');
    section.className = 'profile-card pix-keys-card';

    const header = document.createElement('div');
    header.className = 'profile-card-header';
    const titleWrap = document.createElement('div');
    titleWrap.className = 'profile-card-title';
    const icon = document.createElement('div');
    icon.className = 'profile-section-icon personal';
    icon.textContent = '◇';
    const titleContent = document.createElement('div');
    const eyebrow = document.createElement('span');
    eyebrow.className = 'section-label';
    eyebrow.textContent = 'Pagamentos';
    const title = document.createElement('h3');
    title.textContent = 'Minhas chaves Pix';
    const description = document.createElement('p');
    description.textContent = 'Cadastre e remova as chaves Pix disponíveis para esta conta.';
    titleContent.append(eyebrow, title, description);
    titleWrap.append(icon, titleContent);
    header.appendChild(titleWrap);

    const actions = document.createElement('div');
    actions.className = 'profile-fields';
    const keyOptions = [
      ['cpf', 'Cadastrar chave CPF'],
      ['email', 'Cadastrar chave e-mail'],
      ['random', 'Gerar chave aleatória'],
      ['phone', 'Cadastrar chave por telefone verificado']
    ];
    keyOptions.forEach(([type, label]) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'secondary-button';
      button.textContent = label;
      button.addEventListener('click', () => createPixKey(type, button));
      actions.appendChild(button);
    });

    const status = document.createElement('p');
    status.className = 'form-message';
    status.setAttribute('role', 'status');
    status.hidden = true;

    const list = document.createElement('div');
    list.className = 'profile-fields pix-key-list';
    list.setAttribute('aria-label', 'Chaves Pix cadastradas');

    section.append(header, actions, status, list);
    const anchor = qs('.access-history-card', container) || qs('.security-notice', container);
    if (anchor) container.insertBefore(section, anchor);
    else container.appendChild(section);
    return section;
  }

  function setPixKeyMessage(message, kind) {
    const section = qs('.pix-keys-card');
    const status = qs('.form-message', section);
    if (!status) return;
    status.textContent = message || '';
    status.className = 'form-message ' + (kind || '');
    status.hidden = !message;
  }

  async function loadPixKeys() {
    const section = createPixKeysSection();
    if (!section) return;
    const list = qs('.pix-key-list', section);
    if (!list) return;
    list.replaceChildren();

    try {
      const data = await api('/accounts/pix/keys');
      const items = Array.isArray(data.items) ? data.items : [];
      if (!items.length) {
        const empty = document.createElement('p');
        empty.className = 'form-message';
        empty.textContent = 'Nenhuma chave Pix cadastrada.';
        list.appendChild(empty);
        return;
      }

      items.forEach((key) => {
        const field = document.createElement('div');
        field.className = 'profile-field';

        const label = document.createElement('span');
        label.textContent = key.type === 'random' ? 'Chave aleatória' :
          key.type === 'cpf' ? 'CPF' : key.type === 'email' ? 'E-mail' :
          key.type === 'phone' ? 'Telefone verificado' : String(key.type || 'Chave Pix');

        const value = document.createElement('strong');
        value.textContent = String(key.value || '—');

        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'secondary-button';
        remove.textContent = 'Remover';
        remove.setAttribute('aria-label', 'Remover chave Pix ' + String(key.type || ''));

        remove.addEventListener('click', async () => {
          remove.disabled = true;
          try {
            await api('/accounts/pix/keys/' + encodeURIComponent(key.id), { method: 'DELETE' });
            setPixKeyMessage('Chave Pix removida.', 'success');
            await loadPixKeys();
          } catch (error) {
            remove.disabled = false;
            setPixKeyMessage(error.message || 'Não foi possível remover a chave Pix.', 'error');
          }
        });

        field.append(label, value, remove);
        list.appendChild(field);
      });
    } catch (error) {
      setPixKeyMessage(error.message || 'Não foi possível carregar as chaves Pix.', 'error');
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'secondary-button';
      retry.textContent = 'Tentar novamente';
      retry.addEventListener('click', loadPixKeys);
      list.appendChild(retry);
    }
  }

  async function createPixKey(type, button) {
    if (!button || button.disabled) return;
    button.disabled = true;
    const original = button.textContent;
    button.textContent = 'Processando...';
    try {
      await api('/accounts/pix/keys', {
        method: 'POST',
        body: JSON.stringify({ keyType: type })
      });
      setPixKeyMessage('Chave Pix cadastrada ou já existente.', 'success');
      await loadPixKeys();
    } catch (error) {
      setPixKeyMessage(error.message || 'Não foi possível cadastrar a chave Pix.', 'error');
    } finally {
      button.disabled = false;
      button.textContent = original;
    }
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


  function addSecurityButton(label, action, className) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = className || 'secondary-button';
    button.textContent = label;
    button.addEventListener('click', action);
    return button;
  }

  
  function fieldLabel(labelText, input) {
    const label = document.createElement('label');
    label.className = 'profile-input-field';
    const caption = document.createElement('span');
    caption.className = 'profile-input-label';
    caption.textContent = labelText;
    label.append(caption, input);
    return label;
  }


  
function makeInput(type, value, placeholder, autocomplete) {
    const input = document.createElement('input');

    input.type = type;
    input.className = 'bank-input';

    input.value = value || '';
    input.placeholder = placeholder || '';

    if (autocomplete) {
        input.autocomplete = autocomplete;
    }

    input.maxLength = type === 'email' ? 160 : 16;

    if (autocomplete === 'one-time-code') {
        input.inputMode = 'numeric';
        input.maxLength = 6;
        input.pattern = '[0-9]{6}';
    }

    if (type === 'email') {
        input.spellcheck = false;
    }

    return input;
}


  function sectionHeading(titleText, descriptionText) {
    const block = document.createElement('div');
    block.className = 'profile-card-header';
    const title = document.createElement('div');
    title.className = 'profile-card-title';
    const h = document.createElement('h3');
    h.textContent = titleText;
    const p = document.createElement('p');
    p.textContent = descriptionText;
    title.append(h, p);
    block.appendChild(title);
    return block;
  }

  function createExtendedSecurityCard() {
    const container = qs('.profile-content');
    if (!container || qs('.extended-security-card', container)) return;
    const card = document.createElement('section');
    card.className = 'profile-card extended-security-card';
    card.appendChild(sectionHeading('Conta e segurança', 'Contatos, autenticação, sessões e saldo disponível.'));

    const status = document.createElement('p');
    status.className = 'form-message';
    status.setAttribute('role', 'status');
    status.hidden = true;
    card.appendChild(status);
    function report(message, kind) {
      status.textContent = message || '';
      status.className = 'form-message ' + (kind || '');
      status.hidden = !message;
    }

    const balance = document.createElement('div');
    balance.className = 'profile-fields balance-summary';
    const balanceText = document.createElement('p');
    balanceText.textContent = 'Carregando saldo...';
    balance.appendChild(balanceText);
    card.appendChild(balance);

    const contactForm = document.createElement('form');
    contactForm.className = 'profile-fields security-contact-form';
    const emailInput = makeInput('email', '', 'nome@exemplo.com', 'email');
    emailInput.maxLength = 160;
    const phoneInput = makeInput('tel', '', '+5511999999999', 'tel');
    phoneInput.maxLength = 16;
    const saveContacts = document.createElement('button');
    saveContacts.type = 'submit';
    saveContacts.className = 'secondary-button';
    saveContacts.textContent = 'Salvar contato e preferências';
    contactForm.append(fieldLabel('E-mail de contato', emailInput), fieldLabel('Telefone em formato internacional (+55...)', phoneInput));
    const preferences = document.createElement('div');
    preferences.className = 'profile-fields security-preferences';
    const preferenceInputs = {};
    const preferenceLabels = [
      ['emailNotifications', 'Preferir notificações por e-mail'],
      ['smsNotifications', 'Preferir notificações por SMS'],
      ['loginAlerts', 'Alertas de login'],
      ['transferAlerts', 'Alertas de transferência']
    ];
    preferenceLabels.forEach(([key, labelText]) => {
      const label = document.createElement('label');
      label.className = 'profile-field';
      const input = document.createElement('input');
      input.type = 'checkbox';
      preferenceInputs[key] = input;
      const caption = document.createElement('span');
      caption.textContent = labelText;
      label.append(input, caption);
      preferences.appendChild(label);
    });
    contactForm.append(preferences, saveContacts);
    card.appendChild(sectionHeading('Contato e preferências', 'As preferências são armazenadas; o envio de avisos depende de provedores externos configurados.'));
    card.appendChild(contactForm);

    const phoneStatus = document.createElement('p');
    phoneStatus.className = 'form-message';
    phoneStatus.setAttribute('role', 'status');
    const phoneCodeInput = makeInput('text', '', 'Código SMS de 6 dígitos', 'one-time-code');
    phoneCodeInput.inputMode = 'numeric';
    phoneCodeInput.maxLength = 6;
    const sendSms = addSecurityButton('Enviar código SMS', async () => {
      try {
        await api('/accounts/security/phone/send-code', { method: 'POST', body: '{}' });
        phoneStatus.textContent = 'Código enviado. Ele expira em 5 minutos.';
        phoneStatus.className = 'form-message success';
      } catch (error) {
        phoneStatus.textContent = error.message || 'Não foi possível enviar o SMS.';
        phoneStatus.className = 'form-message error';
      }
    });
    const verifyPhone = addSecurityButton('Verificar telefone', async () => {
      try {
        await api('/accounts/security/phone/verify', {
          method: 'POST', body: JSON.stringify({ code: phoneCodeInput.value.trim() })
        });
        phoneStatus.textContent = 'Telefone verificado. Agora a chave Pix por telefone pode ser cadastrada.';
        phoneStatus.className = 'form-message success';
        await loadSecuritySettings();
      } catch (error) {
        phoneStatus.textContent = error.message || 'Código inválido ou expirado.';
        phoneStatus.className = 'form-message error';
      }
    });
    card.appendChild(sectionHeading('Verificação de telefone', 'A ativação exige um gateway SMS real configurado no servidor.'));
    card.append(fieldLabel('Código recebido por SMS', phoneCodeInput), sendSms, verifyPhone, phoneStatus);

    const mfaArea = document.createElement('div');
    mfaArea.className = 'profile-fields mfa-settings';
    const mfaStatus = document.createElement('p');
    mfaStatus.className = 'form-message';
    const mfaSecretView = document.createElement('p');
    mfaSecretView.className = 'form-message';
    const mfaUriView = document.createElement('p');
    mfaUriView.className = 'form-message';
    const mfaCode = makeInput('text', '', 'Código autenticador de 6 dígitos', 'one-time-code');
    mfaCode.inputMode = 'numeric';
    mfaCode.maxLength = 6;
    let pendingMfaSecret = '';
    const enableMfa = addSecurityButton('Ativar MFA com este código', async () => {
      if (!pendingMfaSecret) {
        report('Primeiro gere um segredo MFA.', 'error');
        return;
      }
      try {
        await api('/accounts/security/mfa/enable', {
          method: 'POST', body: JSON.stringify({ secret: pendingMfaSecret, code: mfaCode.value.trim() })
        });
        pendingMfaSecret = '';
        mfaSecretView.textContent = '';
        mfaUriView.textContent = '';
        mfaCode.value = '';
        report('MFA ativado. As próximas transferências, Pix e pagamentos exigirão o código TOTP.', 'success');
        await loadSecuritySettings();
      } catch (error) {
        report(error.message || 'Não foi possível ativar MFA.', 'error');
      }
    });
    const setupMfa = addSecurityButton('Configurar MFA (aplicativo autenticador)', async () => {
      try {
        const data = await api('/accounts/security/mfa/setup', { method: 'POST', body: '{}' });
        pendingMfaSecret = data.secret;
        mfaSecretView.textContent = 'Segredo de configuração (guarde em local privado): ' + data.secret;
        mfaUriView.textContent = 'URI para o aplicativo autenticador: ' + data.otpauthUri;
        mfaStatus.textContent = 'Adicione esse segredo no aplicativo autenticador e informe o código abaixo.';
      } catch (error) {
        report(error.message || 'Não foi possível iniciar configuração MFA.', 'error');
      }
    });
    const disableMfa = addSecurityButton('Desativar MFA', async () => {
      const code = window.prompt('Digite o código TOTP atual para desativar o MFA:');
      if (!code) return;
      try {
        await api('/accounts/security/mfa', { method: 'DELETE', body: JSON.stringify({ code: code.trim() }) });
        report('MFA desativado.', 'success');
        await loadSecuritySettings();
      } catch (error) {
        report(error.message || 'Não foi possível desativar MFA.', 'error');
      }
    });
    mfaArea.append(mfaStatus, mfaSecretView, mfaUriView, fieldLabel('Código TOTP', mfaCode), setupMfa, enableMfa, disableMfa);
    card.appendChild(sectionHeading('Autenticação multifator (MFA)', 'TOTP compatível com aplicativos autenticadores; os segredos são criptografados no banco.'));
    card.appendChild(mfaArea);

    const sessionsList = document.createElement('div');
    sessionsList.className = 'profile-fields security-sessions-list';
    const historyList = document.createElement('div');
    historyList.className = 'profile-fields security-access-history';
    const schedulesList = document.createElement('div');
    schedulesList.className = 'profile-fields security-schedules-list';
    card.appendChild(sectionHeading('Dispositivos e sessões', 'Revogue sessões para bloquear imediatamente seus próximos pedidos.'));
    card.append(addSecurityButton('Atualizar sessões', loadSessions), sessionsList);
    card.appendChild(sectionHeading('Histórico de acessos', 'Últimos eventos de autenticação registrados pelo servidor.'));
    card.append(addSecurityButton('Atualizar histórico', loadAccessHistory), historyList);
    card.appendChild(sectionHeading('Transferências agendadas', 'O valor reservado sai do saldo disponível e é liberado se cancelar ou se o agendamento falhar.'));
    card.append(addSecurityButton('Atualizar agendamentos', loadScheduledTransfers), schedulesList);

    async function loadSecuritySettings() {
      try {
        const data = await api('/accounts/security/settings');
        emailInput.value = data.contactEmail || '';
        phoneInput.value = data.phoneE164 || '';
        preferenceLabels.forEach(([key]) => { preferenceInputs[key].checked = Boolean(data[key]); });
        balanceText.textContent = 'Saldo contábil: ' + money(data.balanceCents) +
          ' · Saldo bloqueado: ' + money(data.blockedBalanceCents) +
          ' · Saldo disponível: ' + money(data.availableBalanceCents);
        setText('profileEmail', data.contactEmail || 'Não informado');
        setText('fieldEmail', data.contactEmail || 'Não informado');
        setText('fieldPhone', data.phoneE164 ? data.phoneE164 + (data.phoneVerified ? ' (verificado)' : ' (não verificado)') : 'Não informado');
        mfaStatus.textContent = data.transactionMfaEnabled ? 'MFA de transação ativado.' : 'MFA de transação desativado.';
        setupMfa.hidden = Boolean(data.transactionMfaEnabled);
        enableMfa.hidden = Boolean(data.transactionMfaEnabled);
        disableMfa.hidden = !data.transactionMfaEnabled;
        phoneStatus.textContent = data.phoneVerified ? 'Telefone verificado.' : 'Telefone ainda não verificado.';
        phoneStatus.className = data.phoneVerified ? 'form-message success' : 'form-message';
        return data;
      } catch (error) {
        report(error.message || 'Não foi possível carregar as preferências.', 'error');
      }
    }

    async function loadSessions() {
      sessionsList.replaceChildren();
      try {
        const data = await api('/accounts/security/sessions');
        const items = Array.isArray(data.items) ? data.items : [];
        if (!items.length) {
          const p = document.createElement('p');
          p.textContent = 'Nenhuma sessão registrada para este usuário ainda.';
          sessionsList.appendChild(p);
          return;
        }
        items.forEach((item) => {
          const line = document.createElement('div');
          line.className = 'profile-field';
          const description = document.createElement('span');
          description.textContent = (item.deviceLabel || item.userAgent || 'Dispositivo') + ' · IP ' +
            (item.ipAddress || 'desconhecido') + ' · criada em ' + new Date(item.createdAt).toLocaleString('pt-BR') +
            (item.current ? ' · sessão atual' : '') + (item.revoked ? ' · revogada' : '');
          line.appendChild(description);
          if (!item.revoked) {
            line.appendChild(addSecurityButton('Revogar', async () => {
              try {
                await api('/accounts/security/sessions/' + encodeURIComponent(item.sessionId), { method: 'DELETE' });
                if (item.current) {
                  sessionStorage.removeItem('bankToken');
                  sessionStorage.removeItem('bankCustomerName');
                  window.location.replace('/login.html');
                  return;
                }
                await loadSessions();
                report('Sessão revogada.', 'success');
              } catch (error) {
                report(error.message || 'Não foi possível revogar a sessão.', 'error');
              }
            }));
          }
          sessionsList.appendChild(line);
        });
      } catch (error) {
        const p = document.createElement('p');
        p.textContent = error.message || 'Não foi possível carregar as sessões.';
        sessionsList.appendChild(p);
      }
    }

    async function loadAccessHistory() {
      historyList.replaceChildren();
      try {
        const data = await api('/accounts/security/access-history');
        const items = Array.isArray(data.items) ? data.items : [];
        if (!items.length) {
          const p = document.createElement('p');
          p.textContent = 'Nenhum evento de acesso registrado.';
          historyList.appendChild(p);
          return;
        }
        items.forEach((item) => {
          const p = document.createElement('p');
          p.className = 'profile-field';
          p.textContent = new Date(item.createdAt).toLocaleString('pt-BR') + ' · ' +
            (item.eventType || 'acesso') + ' · ' + (item.success ? 'sucesso' : 'falha') +
            ' · IP ' + (item.ipAddress || 'desconhecido') + ' · ' + (item.userAgent || 'cliente desconhecido');
          historyList.appendChild(p);
        });
      } catch (error) {
        const p = document.createElement('p');
        p.textContent = error.message || 'Não foi possível carregar o histórico.';
        historyList.appendChild(p);
      }
    }

    async function loadScheduledTransfers() {
      schedulesList.replaceChildren();
      try {
        const data = await api('/accounts/scheduled-transfers');
        const items = Array.isArray(data.items) ? data.items : [];
        if (!items.length) {
          const p = document.createElement('p');
          p.textContent = 'Nenhuma transferência agendada.';
          schedulesList.appendChild(p);
          return;
        }
        items.forEach((item) => {
          const row = document.createElement('div');
          row.className = 'profile-field';
          const text = document.createElement('span');
          text.textContent = '#' + item.id + ' · ' + money(item.amountCents) + ' · ' +
            new Date(item.scheduledFor).toLocaleString('pt-BR') + ' · status: ' + item.status;
          row.appendChild(text);
          if (item.status === 'scheduled') {
            row.appendChild(addSecurityButton('Cancelar e liberar saldo', async () => {
              try {
                await api('/accounts/scheduled-transfers/' + encodeURIComponent(item.id), { method: 'DELETE' });
                report('Agendamento cancelado; o saldo reservado foi liberado.', 'success');
                await loadScheduledTransfers();
                await loadSecuritySettings();
              } catch (error) {
                report(error.message || 'Não foi possível cancelar o agendamento.', 'error');
              }
            }));
          }
          schedulesList.appendChild(row);
        });
      } catch (error) {
        const p = document.createElement('p');
        p.textContent = error.message || 'Não foi possível carregar agendamentos.';
        schedulesList.appendChild(p);
      }
    }

    contactForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      saveContacts.disabled = true;
      try {
        const payload = {
          contactEmail: emailInput.value.trim(),
          phoneE164: phoneInput.value.trim()
        };
        preferenceLabels.forEach(([key]) => { payload[key] = preferenceInputs[key].checked; });
        const data = await api('/accounts/security/settings', { method: 'PUT', body: JSON.stringify(payload) });
        await loadSecuritySettings();
        report(data.phoneVerified ? 'Contatos e preferências salvos. Telefone verificado.' :
          'Contatos e preferências salvos. Para usar o telefone como chave Pix, verifique-o por SMS.', 'success');
      } catch (error) {
        report(error.message || 'Não foi possível salvar os contatos e preferências.', 'error');
      } finally {
        saveContacts.disabled = false;
      }
    });

    container.appendChild(card);
    void loadSecuritySettings();
    void loadSessions();
    void loadAccessHistory();
    void loadScheduledTransfers();
    return card;
  }

  $('securityPreferencesButton')?.addEventListener('click', () => {
    qs('.extended-security-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
  createExtendedSecurityCard();
  loadPixKeys();
});


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

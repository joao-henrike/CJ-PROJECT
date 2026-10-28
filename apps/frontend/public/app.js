'use strict';

/*
 * Compatibilidade da URL histórica /app.html.
 * O HTML/CSS da shell antiga permanece intacto; a experiência ativa usa as
 * telas originais preservadas da branch Tiago.
 */
(() => {
  const TOKEN_KEY = 'bankToken';
  const NAME_KEY = 'bankCustomerName';
  const MESSAGE_KEY = 'bankAuthMessage';

  function cleanUrl() {
    history.replaceState(null, '', window.location.pathname);
  }

  // O callback do Google retorna o JWT no fragmento para que ele não seja
  // enviado a servidores/proxies como parte da requisição HTTP.
  if (window.location.hash.startsWith('#token=')) {
    const params = new URLSearchParams(window.location.hash.slice(1));
    const token = params.get('token');
    const name = params.get('name') || '';

    if (token) {
      sessionStorage.setItem(TOKEN_KEY, token);
      sessionStorage.setItem(NAME_KEY, name);
      sessionStorage.removeItem(MESSAGE_KEY);
    } else {
      sessionStorage.setItem(MESSAGE_KEY, 'O login com Google não retornou uma sessão válida. Tente novamente.');
    }
    cleanUrl();
  }

  const query = new URLSearchParams(window.location.search);
  const oauthError = query.get('oauth_error');
  if (oauthError) {
    const messages = {
      access_denied: 'O login com Google foi cancelado.',
      state_invalido: 'A sessão de autenticação expirou. Tente entrar novamente.'
    };
    sessionStorage.setItem(
      MESSAGE_KEY,
      messages[oauthError] || 'Não foi possível autenticar com o Google. Tente novamente.'
    );
    cleanUrl();
  }

  const destination = sessionStorage.getItem(TOKEN_KEY) ? '/dashboard.html' : '/login.html';
  window.location.replace(destination);
})();
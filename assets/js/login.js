
'use strict';

document.addEventListener('DOMContentLoaded', () => {

    // ELEMENTOS

    const form = document.getElementById('loginForm');
    const cpf = document.getElementById('cpf');
    const senha = document.getElementById('senha');

    const cpfError = document.getElementById('cpfError');
    const senhaError = document.getElementById('senhaError');
    const loginError = document.getElementById('loginError');

    const loginButton = document.getElementById('loginButton');
    const loginButtonText = document.getElementById('loginButtonText');
    const loginSpinner = document.getElementById('loginSpinner');

    const togglePassword = document.getElementById('togglePassword');
    const eyeIcon = document.getElementById('eyeIcon');

    const mfaModal = document.getElementById('mfaModal');
    const mfaForm = document.getElementById('mfaForm');
    const mfaCode = document.getElementById('mfaCode');
    const mfaError = document.getElementById('mfaError');
    const mfaButton = document.getElementById('mfaButton');
    const closeMfa = document.getElementById('closeMfa');

    const messageModal = document.getElementById('messageModal');
    const messageTitle = document.getElementById('messageTitle');
    const messageText = document.getElementById('messageText');
    const messageIcon = document.getElementById('messageIcon');
    const closeMessage = document.getElementById('closeMessage');

    const elementosObrigatorios = [
        form, cpf, senha, cpfError, senhaError, loginError,
        loginButton, loginButtonText, loginSpinner,
        togglePassword, eyeIcon, mfaModal, mfaForm,
        mfaCode, mfaError, mfaButton, closeMfa,
        messageModal, messageTitle, messageText,
        messageIcon, closeMessage
    ];

    if (elementosObrigatorios.some(elemento => !elemento)) {
        console.error(
            'Login: um ou mais elementos necessários não foram encontrados no HTML.'
        );
        return;
    }

    let loginLoading = false;
    let mfaLoading = false;

    // CONFIGURACAO

    const API = {
        login: '/api/auth/login',
        mfa: '/api/auth/mfa'
    };

    const PAGINA_DASHBOARD = 'dashboard.html';


    let mfaChallengeId = null;

    // UTILITARIOS

    function apenasNumeros(valor) {
        return String(valor).replace(/\D/g, '');
    }

    function formatarCPF(valor) {
        const numeros = apenasNumeros(valor).slice(0, 11);

        if (numeros.length <= 3) {
            return numeros;
        }

        if (numeros.length <= 6) {
            return numeros.replace(
                /^(\d{3})(\d+)$/,
                '$1.$2'
            );
        }

        if (numeros.length <= 9) {
            return numeros.replace(
                /^(\d{3})(\d{3})(\d+)$/,
                '$1.$2.$3'
            );
        }

        return numeros.replace(
            /^(\d{3})(\d{3})(\d{3})(\d{1,2})$/,
            '$1.$2.$3-$4'
        );
    }

    function normalizarIdentificador(valor) {
        const texto = valor.trim();

        if (/^[\d.\-/\s]+$/.test(texto)) {
            const numeros = apenasNumeros(texto);

            if (numeros.length === 11) {
                return numeros;
            }
        }

        return texto;
    }

    function erroCampo(input, elemento, mensagem) {
        elemento.textContent = mensagem;

        input.setAttribute(
            'aria-invalid',
            mensagem ? 'true' : 'false'
        );

        input.classList.toggle(
            'input-error',
            Boolean(mensagem)
        );
    }

    function limparErros() {
        erroCampo(cpf, cpfError, '');
        erroCampo(senha, senhaError, '');

        loginError.textContent = '';
        loginError.hidden = true;
    }

    function mostrarErro(mensagem) {
        loginError.textContent = mensagem;
        loginError.hidden = false;
    }

    function loadingLogin(ativo) {
        loginLoading = ativo;

        loginButton.disabled = ativo;
        cpf.disabled = ativo;
        senha.disabled = ativo;
        togglePassword.disabled = ativo;

        loginButton.classList.toggle('loading', ativo);
        loginSpinner.hidden = !ativo;

        loginButtonText.textContent = ativo
            ? 'Entrando...'
            : 'Entrar';
    }

    function loadingMfa(ativo) {
        mfaLoading = ativo;

        mfaButton.disabled = ativo;
        mfaCode.disabled = ativo;
        closeMfa.disabled = ativo;

        mfaButton.textContent = ativo
            ? 'Confirmando...'
            : 'Confirmar código';
    }

    // COMUNICACAO COM O BACKEND

    async function requisicaoAPI(url, dados) {
        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            credentials: 'same-origin',
            cache: 'no-store',
            body: JSON.stringify(dados)
        });

        let resposta;

        try {
            resposta = await response.json();
        } catch {
            throw new Error('INVALID_SERVER_RESPONSE');
        }

        return {
            httpOk: response.ok,
            statusCode: response.status,
            dados: resposta
        };
    }

    // FORMATACAO DO CPF

    cpf.addEventListener('input', () => {
        const valorOriginal = cpf.value;
        const posicaoOriginal =
            cpf.selectionStart ?? valorOriginal.length;

        if (/[a-zA-Z]/.test(valorOriginal)) {
            erroCampo(cpf, cpfError, '');
            loginError.hidden = true;
            return;
        }

        const digitosAntesCursor = apenasNumeros(
            valorOriginal.slice(0, posicaoOriginal)
        ).length;

        const valorFormatado = formatarCPF(valorOriginal);

        cpf.value = valorFormatado;

        let novaPosicao = 0;
        let digitosContados = 0;

        while (
            novaPosicao < valorFormatado.length &&
            digitosContados < digitosAntesCursor
        ) {
            if (/\d/.test(valorFormatado[novaPosicao])) {
                digitosContados++;
            }

            novaPosicao++;
        }

        if (
            digitosAntesCursor > 0 &&
            digitosContados === digitosAntesCursor &&
            novaPosicao < valorFormatado.length &&
            /[.-]/.test(valorFormatado[novaPosicao])
        ) {
            novaPosicao++;
        }

        if (document.activeElement === cpf) {
            cpf.setSelectionRange(novaPosicao, novaPosicao);
        }

        erroCampo(cpf, cpfError, '');
        loginError.hidden = true;
    });

    // VALIDACAO

    function validarLogin() {
        limparErros();

        const usuario = cpf.value.trim();
        const password = senha.value;

        let valido = true;

        if (usuario.length < 3 || usuario.length > 50) {
            erroCampo(
                cpf,
                cpfError,
                'Digite um CPF ou usuário válido.'
            );

            valido = false;

        } else if (
            /^[\d.\-/\s]+$/.test(usuario) &&
            apenasNumeros(usuario).length !== 11
        ) {
            erroCampo(
                cpf,
                cpfError,
                'O CPF deve possuir 11 dígitos.'
            );

            valido = false;
        }

        if (!password) {
            erroCampo(
                senha,
                senhaError,
                'Digite sua senha.'
            );

            valido = false;
        }

        if (!valido) {
            form.querySelector(
                '[aria-invalid="true"]'
            )?.focus();
        }

        return valido;
    }

    // LOGIN

    form.addEventListener('submit', async event => {
        event.preventDefault();

        if (loginLoading || mfaLoading || !validarLogin()) {
            return;
        }

        loadingLogin(true);

        const usuario = normalizarIdentificador(cpf.value);
        const password = senha.value;

        try {
            const resultado = await requisicaoAPI(API.login, {
                username: usuario,
                password
            });

            const resposta = resultado.dados;

            senha.value = '';


            const mfaObrigatorio =
                resposta?.mfaRequired === true ||
                resposta?.status === 'MFA_REQUIRED';

            if (resultado.httpOk && resposta?.ok === true) {
                if (mfaObrigatorio) {
                    mfaChallengeId =
                        typeof resposta.challengeId === 'string' &&
                        resposta.challengeId.length > 0
                            ? resposta.challengeId
                            : null;

                    abrirMfa();
                    return;
                }

                if (resposta.status === 'AUTHENTICATED') {
                    window.location.assign(PAGINA_DASHBOARD);
                    return;
                }
            }

            if (
                resposta?.status === 'INVALID_CREDENTIALS' ||
                resultado.statusCode === 401
            ) {
                mostrarErro('Usuário ou senha inválidos.');
                return;
            }

            mostrarErro(
                'Não foi possível realizar o login. Tente novamente.'
            );

        } catch (erro) {
            console.error('Erro durante o login:', erro);

            senha.value = '';

            mostrarErro(
                'Não foi possível realizar o login. Tente novamente.'
            );

        } finally {
            loadingLogin(false);
        }
    });

    // MFA

    mfaForm.addEventListener('submit', async event => {
        event.preventDefault();

        if (mfaLoading || mfaModal.hidden) {
            return;
        }

        const code = mfaCode.value.trim();

        erroCampo(mfaCode, mfaError, '');

        if (!/^\d{6}$/.test(code)) {
            erroCampo(
                mfaCode,
                mfaError,
                'Digite um código de 6 dígitos.'
            );

            mfaCode.focus();
            return;
        }

        loadingMfa(true);

        try {
            const dadosMfa = { code };


            if (mfaChallengeId) {
                dadosMfa.challengeId = mfaChallengeId;
            }

            const resultado = await requisicaoAPI(
                API.mfa,
                dadosMfa
            );

            const resposta = resultado.dados;

            if (
                resultado.httpOk &&
                resposta?.ok === true &&
                resposta.status === 'AUTHENTICATED'
            ) {
                mfaChallengeId = null;
                mfaCode.value = '';
                mfaModal.hidden = true;

                window.location.assign(PAGINA_DASHBOARD);
                return;
            }

            if (
                resposta?.status === 'INVALID_MFA' ||
                resposta?.status === 'MFA_EXPIRED' ||
                resultado.statusCode === 401 ||
                resultado.statusCode === 422
            ) {
                erroCampo(
                    mfaCode,
                    mfaError,
                    resposta?.status === 'MFA_EXPIRED'
                        ? 'O código expirou. Faça login novamente.'
                        : 'Código inválido ou expirado.'
                );

                if (resposta?.status === 'MFA_EXPIRED') {
                    mfaChallengeId = null;
                }

                mfaCode.focus();
                return;
            }

            mfaError.textContent =
                'Não foi possível validar o código. Tente novamente.';

        } catch (erro) {
            console.error('Erro durante o MFA:', erro);

            mfaError.textContent =
                'Não foi possível validar o código. Tente novamente.';

        } finally {
            loadingMfa(false);
        }
    });

    // MOSTRAR / OCULTAR SENHA

    togglePassword.addEventListener('click', () => {
        const mostrar = senha.type === 'password';

        senha.type = mostrar ? 'text' : 'password';

        togglePassword.setAttribute(
            'aria-label',
            mostrar ? 'Ocultar senha' : 'Mostrar senha'
        );

        eyeIcon.textContent = mostrar ? '○' : '◉';

        senha.focus();
    });

    // MODAL MFA

    function abrirMfa() {
        mfaError.textContent = '';
        mfaCode.value = '';

        mfaCode.setAttribute('aria-invalid', 'false');
        mfaCode.classList.remove('input-error');

        mfaModal.hidden = false;
        mfaCode.focus();
    }

    closeMfa.addEventListener('click', () => {
        if (!mfaLoading) {
            mfaModal.hidden = true;
            mfaCode.value = '';
            mfaChallengeId = null;
        }
    });

    // MODAL DE MENSAGEM

    function mostrarMensagem(titulo, texto, sucesso) {
        messageTitle.textContent = titulo;
        messageText.textContent = texto;
        messageIcon.textContent = sucesso ? '✓' : '!';

        messageModal.hidden = false;
        closeMessage.focus();
    }

    closeMessage.addEventListener('click', () => {
        messageModal.hidden = true;
    });

    // ENTRADA DO MFA

    mfaCode.addEventListener('input', () => {
        mfaCode.value = apenasNumeros(mfaCode.value).slice(0, 6);

        if (mfaCode.getAttribute('aria-invalid') === 'true') {
            erroCampo(mfaCode, mfaError, '');
        }
    });

    // LIMPEZA DE ERROS

    senha.addEventListener('input', () => {
        erroCampo(senha, senhaError, '');
        loginError.hidden = true;
    });

    // TECLA ESC

    document.addEventListener('keydown', event => {
        if (event.key !== 'Escape') {
            return;
        }

        if (!mfaModal.hidden && !mfaLoading) {
            mfaModal.hidden = true;
            mfaCode.value = '';
            mfaChallengeId = null;
        }

        if (!messageModal.hidden) {
            messageModal.hidden = true;
        }
    });

});

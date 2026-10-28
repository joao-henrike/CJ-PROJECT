'use strict';

document.addEventListener('DOMContentLoaded', () => {

    // =========================================================
    // ELEMENTOS
    // =========================================================

    const form = document.getElementById('firstAccessForm');

    const stepIdentification =
        document.getElementById('stepIdentification');

    const stepCredentials =
        document.getElementById('stepCredentials');

    const successState =
        document.getElementById('successState');

    const continueIdentification =
        document.getElementById('continueIdentification');

    const continueCredentials =
        document.getElementById('continueCredentials');

    const backToCredentials =
        document.getElementById('backToCredentials');

    const cpf = document.getElementById('cpf');

    const senha = document.getElementById('senha');

    const confirmacaoSenha =
        document.getElementById('confirmacaoSenha');

    const togglePassword =
        document.getElementById('togglePassword');

    const toggleConfirmPassword =
        document.getElementById('toggleConfirmPassword');


    // =========================================================
    // CONFIGURAÇÃO
    // =========================================================

    const REDIRECIONAR_APOS_CADASTRO = true;

    const API = {
        identificacao: '/api/primeiro-acesso/identificacao',
        cadastro: '/api/primeiro-acesso'
    };

    const PAGINA_DASHBOARD = 'dashboard.html';

    let currentStep = 1;


    // =========================================================
    // UTILITÁRIOS
    // =========================================================

    function apenasNumeros(valor) {
        return valor.replace(/\D/g, '');
    }


    function limparErro(campo, erroId) {

        if (campo) {
            campo.classList.remove('input-error');
            campo.setAttribute('aria-invalid', 'false');
        }

        const erro = document.getElementById(erroId);

        if (erro) {
            erro.textContent = '';
        }
    }


    function mostrarErro(campo, erroId, mensagem) {

        if (campo) {
            campo.classList.add('input-error');
            campo.setAttribute('aria-invalid', 'true');
        }

        const erro = document.getElementById(erroId);

        if (erro) {
            erro.textContent = mensagem;
        }

        return false;
    }


    function mostrarErroGeral(id, mensagem) {

        const elemento = document.getElementById(id);

        if (!elemento) {
            return;
        }

        elemento.textContent = mensagem;
        elemento.hidden = false;
    }


    function limparErroGeral(id) {

        const elemento = document.getElementById(id);

        if (!elemento) {
            return;
        }

        elemento.textContent = '';
        elemento.hidden = true;
    }


    async function lerResposta(response) {

        let resposta;

        try {
            resposta = await response.json();
        } catch {
            throw new Error('INVALID_RESPONSE');
        }

        if (!response.ok) {
            throw new Error(
                resposta.mensagem || 'REQUEST_FAILED'
            );
        }

        return resposta;
    }


    // =========================================================
    // ETAPAS
    // =========================================================

    function mostrarEtapa(numero) {

        const etapas = [
            stepIdentification,
            stepCredentials
        ];

        etapas.forEach((etapa, index) => {

            if (!etapa) {
                return;
            }

            const ativa = index + 1 === numero;

            etapa.hidden = !ativa;
            etapa.classList.toggle('active', ativa);
        });


        const steps = document.querySelectorAll(
            '.step-indicator .step'
        );

        steps.forEach((step, index) => {

            const numeroEtapa = index + 1;

            step.classList.remove(
                'active',
                'completed'
            );

            if (numeroEtapa === numero) {
                step.classList.add('active');
            }

            if (numeroEtapa < numero) {
                step.classList.add('completed');
            }
        });


        const indicador = document.querySelector(
            '.step-indicator'
        );

        if (indicador) {
            indicador.setAttribute(
                'aria-label',
                `Etapa ${numero} de 2`
            );
        }


        currentStep = numero;

        window.scrollTo({
            top: 0,
            behavior: 'smooth'
        });
    }


    // =========================================================
    // CPF: FORMATAÇÃO
    // =========================================================

    function formatarCPF(valor) {

        const numero = apenasNumeros(valor)
            .substring(0, 11);

        if (numero.length > 9) {

            return numero.replace(
                /^(\d{3})(\d{3})(\d{3})(\d{1,2})$/,
                '$1.$2.$3-$4'
            );

        }

        if (numero.length > 6) {

            return numero.replace(
                /^(\d{3})(\d{3})(\d{1,3})$/,
                '$1.$2.$3'
            );

        }

        if (numero.length > 3) {

            return numero.replace(
                /^(\d{3})(\d{1,3})$/,
                '$1.$2'
            );
        }

        return numero;
    }


    cpf.addEventListener('input', () => {

        cpf.value = formatarCPF(cpf.value);

        limparErro(cpf, 'cpfError');

        limparErroGeral('identificationError');
    });


    // =========================================================
    // SENHAS: MOSTRAR / OCULTAR
    // =========================================================

    function configurarSenha(botao, campo) {

        if (!botao || !campo) {
            return;
        }

        botao.addEventListener('click', () => {

            const ocultando = campo.type === 'text';

            campo.type = ocultando
                ? 'password'
                : 'text';

            botao.setAttribute(
                'aria-label',
                ocultando
                    ? 'Mostrar senha'
                    : 'Ocultar senha'
            );

            const icone = botao.querySelector('span');

            if (icone) {
                icone.textContent = ocultando
                    ? '◉'
                    : '◌';
            }
        });
    }


    configurarSenha(togglePassword, senha);

    configurarSenha(
        toggleConfirmPassword,
        confirmacaoSenha
    );


    // =========================================================
    // VALIDAÇÃO DA SENHA
    // =========================================================

    function validarSenha(valor) {

        return (
            valor.length >= 8 &&
            /[A-Za-z]/.test(valor) &&
            /\d/.test(valor)
        );
    }


    // =========================================================
    // ETAPA 1: IDENTIFICAÇÃO VIA BACKEND REAL
    // =========================================================

    continueIdentification.addEventListener(
        'click',
        async () => {

            limparErro(cpf, 'cpfError');

            limparErroGeral('identificationError');


            if (!cpf.value.trim()) {

                mostrarErro(
                    cpf,
                    'cpfError',
                    'Informe seu CPF.'
                );

                cpf.focus();

                return;
            }


            continueIdentification.disabled = true;

            continueIdentification.textContent =
                'Verificando...';


            try {

                const response = await fetch(
                    API.identificacao,
                    {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Accept': 'application/json'
                        },
                        credentials: 'same-origin',
                        cache: 'no-store',
                        body: JSON.stringify({
                            cpf: apenasNumeros(cpf.value)
                        })
                    }
                );

                const resposta = await lerResposta(response);

                if (resposta.status !== 'OK') {
                    throw new Error('IDENTIFICATION_FAILED');
                }


                mostrarEtapa(2);

                senha.focus();

            } catch (error) {

                mostrarErroGeral(
                    'identificationError',
                    'Não foi possível prosseguir. Tente novamente.'
                );

            } finally {

                continueIdentification.disabled = false;

                continueIdentification.textContent =
                    'Continuar';
            }
        }
    );


    // =========================================================
    // ETAPA 2: CRIAÇÃO DE SENHA E CADASTRO REAL
    // =========================================================

    continueCredentials.addEventListener(
        'click',
        async () => {

            limparErro(senha, 'senhaError');

            limparErro(
                confirmacaoSenha,
                'confirmacaoSenhaError'
            );

            limparErroGeral('credentialsError');


            let valido = true;


            if (!senha.value) {

                mostrarErro(
                    senha,
                    'senhaError',
                    'Informe uma senha.'
                );

                valido = false;

            } else if (!validarSenha(senha.value)) {

                mostrarErro(
                    senha,
                    'senhaError',
                    'A senha deve ter no mínimo 8 caracteres e conter letras e números.'
                );

                valido = false;
            }


            if (!confirmacaoSenha.value) {

                mostrarErro(
                    confirmacaoSenha,
                    'confirmacaoSenhaError',
                    'Confirme sua senha.'
                );

                valido = false;

            } else if (
                senha.value !== confirmacaoSenha.value
            ) {

                mostrarErro(
                    confirmacaoSenha,
                    'confirmacaoSenhaError',
                    'As senhas não coincidem.'
                );

                valido = false;
            }


            if (!valido) {

                const primeiroErro = document.querySelector(
                    '.form-step.active .input-error'
                );

                primeiroErro?.focus();

                return;
            }


            continueCredentials.disabled = true;

            continueCredentials.textContent =
                'Concluindo cadastro...';


            try {

                const dadosCadastro = {
                    cpf: apenasNumeros(cpf.value),
                    senha: senha.value
                };


                const response = await fetch(
                    API.cadastro,
                    {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Accept': 'application/json'
                        },
                        credentials: 'same-origin',
                        cache: 'no-store',
                        body: JSON.stringify(dadosCadastro)
                    }
                );

                const resposta = await lerResposta(response);


                if (resposta.status !== 'AUTHENTICATED') {
                    throw new Error('REGISTRATION_FAILED');
                }


                // Cadastro concluído.

                if (REDIRECIONAR_APOS_CADASTRO) {

                    window.location.href = PAGINA_DASHBOARD;

                    return;
                }


                form.hidden = true;

                successState.hidden = false;

                successState.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });


            } catch (error) {

                mostrarErroGeral(
                    'credentialsError',
                    'Não foi possível concluir o cadastro. Tente novamente.'
                );

            } finally {

                continueCredentials.disabled = false;

                continueCredentials.textContent =
                    'Continuar';
            }
        }
    );


    // =========================================================
    // LIMPEZA DE ERROS
    // =========================================================

    senha.addEventListener('input', () => {

        limparErro(senha, 'senhaError');

        limparErroGeral('credentialsError');
    });


    confirmacaoSenha.addEventListener('input', () => {

        limparErro(
            confirmacaoSenha,
            'confirmacaoSenhaError'
        );

        limparErroGeral('credentialsError');
    });


    // =========================================================
    // SUBMISSÃO DO FORMULÁRIO
    // =========================================================

    form.addEventListener('submit', (event) => {

        event.preventDefault();

        if (currentStep === 1) {
            continueIdentification.click();
        } else {
            continueCredentials.click();
        }
    });


    // =========================================================
    // INICIALIZAÇÃO
    // =========================================================

    mostrarEtapa(1);

});

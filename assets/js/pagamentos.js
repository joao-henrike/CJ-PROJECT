'use strict';

document.addEventListener('DOMContentLoaded', () => {

    // =========================================================
    // CONFIGURAÇÃO
    // =========================================================

    const REDIRECIONAR_APOS_PAGAMENTO = false;
    const PAGINA_DASHBOARD = '../dashboard/index.html';

    const API = {
        consultar: '/api/pagamentos/consultar',
        confirmar: '/api/pagamentos/confirmar',
        mfa: '/api/pagamentos/mfa'
    };

    // =========================================================
    // ELEMENTOS HTML
    // =========================================================

    const $ = id => document.getElementById(id);

    const paymentCodeForm = $('paymentCodeForm');
    const paymentCode = $('paymentCode');
    const paymentCodeError = $('paymentCodeError');
    const paymentAlert = $('paymentAlert');

    const consultPaymentButton = $('consultPaymentButton');
    const consultButtonText = $('consultButtonText');
    const consultButtonSpinner = $('consultButtonSpinner');

    const paymentStepCode = $('paymentStepCode');
    const paymentStepConfirmation = $('paymentStepConfirmation');
    const paymentStepResult = $('paymentStepResult');

    const backToPaymentCode = $('backToPaymentCode');
    const confirmPaymentButton = $('confirmPaymentButton');
    const confirmButtonSpinner = $('confirmButtonSpinner');

    const paymentBeneficiary = $('paymentBeneficiary');
    const paymentDescription = $('paymentDescription');
    const paymentValue = $('paymentValue');
    const paymentDueDate = $('paymentDueDate');
    const paymentUpdatedValue = $('paymentUpdatedValue');

    const resultBeneficiary = $('resultBeneficiary');
    const resultValue = $('resultValue');
    const resultDateTime = $('resultDateTime');
    const resultTransactionId = $('resultTransactionId');

    const newPaymentButton = $('newPaymentButton');
    const paymentReceiptButton = $('paymentReceiptButton');

    const mfaModal = $('mfaModal');
    const mfaForm = $('mfaForm');
    const mfaCode = $('mfaCode');
    const mfaError = $('mfaError');
    const mfaConfirmButton = $('mfaConfirmButton');
    const closeMfa = $('closeMfa');

    // =========================================================
    // VERIFICAÇÃO DOS ELEMENTOS ESSENCIAIS
    // =========================================================

    const elementosObrigatorios = [
        paymentCodeForm,
        paymentCode,
        paymentStepCode,
        paymentStepConfirmation,
        paymentStepResult,
        consultPaymentButton,
        confirmPaymentButton,
        mfaModal,
        mfaForm,
        mfaCode,
        mfaConfirmButton
    ];

    if (elementosObrigatorios.some(elemento => !elemento)) {
        console.error(
            'Elementos necessários da página de pagamentos não encontrados.'
        );
        return;
    }

    // =========================================================
    // ESTADO
    // =========================================================

    let pagamentoAtual = null;
    let codigoPagamentoAtual = '';
    let respostaPagamentoAtual = null;
    let mfaChallengeId = null;

    let consultaEmAndamento = false;
    let confirmacaoEmAndamento = false;
    let mfaEmAndamento = false;

    let scrollAnterior = '';

    // =========================================================
    // UTILITÁRIOS
    // =========================================================

    function formatarMoeda(valor) {
        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return '—';
        }

        return new Intl.NumberFormat('pt-BR', {
            style: 'currency',
            currency: 'BRL'
        }).format(numero);
    }

    function dataAtualFormatada() {
        return new Intl.DateTimeFormat('pt-BR', {
            dateStyle: 'short',
            timeStyle: 'short'
        }).format(new Date());
    }

    async function requisicaoAPI(endpoint, dados) {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            credentials: 'same-origin',
            cache: 'no-store',
            body: JSON.stringify(dados)
        });

        const resposta = await response.json().catch(() => null);

        if (!response.ok) {
            const erro = new Error(
                resposta?.message ||
                'Não foi possível processar a solicitação.'
            );

            erro.status = response.status;
            erro.codigo = resposta?.code;

            throw erro;
        }

        if (!resposta || typeof resposta !== 'object') {
            throw new Error('RESPOSTA_INVALIDA');
        }

        return resposta;
    }

    // =========================================================
    // ALERTAS E VALIDAÇÃO
    // =========================================================

    function mostrarErroCampo(mensagem) {
        if (paymentCodeError) {
            paymentCodeError.textContent = mensagem;
        }

        paymentCode.classList.add('input-error');
        paymentCode.setAttribute('aria-invalid', 'true');
    }

    function limparErroCampo() {
        if (paymentCodeError) {
            paymentCodeError.textContent = '';
        }

        paymentCode.classList.remove('input-error');
        paymentCode.setAttribute('aria-invalid', 'false');
    }

    function mostrarAlerta(mensagem, tipo = 'error') {
        if (!paymentAlert) return;

        paymentAlert.textContent = mensagem;
        paymentAlert.classList.remove('success', 'warning');

        if (tipo === 'success') {
            paymentAlert.classList.add('success');
        } else if (tipo === 'warning') {
            paymentAlert.classList.add('warning');
        }

        paymentAlert.hidden = false;
    }

    function limparAlerta() {
        if (!paymentAlert) return;

        paymentAlert.textContent = '';
        paymentAlert.classList.remove('success', 'warning');
        paymentAlert.hidden = true;
    }

    // =========================================================
    // CONTROLE DAS ETAPAS
    // =========================================================

    function mostrarEtapa(numero) {
        paymentStepCode.hidden = numero !== 1;
        paymentStepConfirmation.hidden = numero !== 2;
        paymentStepResult.hidden = numero !== 3;

        const steps = document.querySelectorAll(
            '.step-indicator .step'
        );

        const linhas = document.querySelectorAll(
            '.step-indicator .step-line'
        );

        steps.forEach((step, index) => {
            const etapa = index + 1;

            step.classList.remove('active', 'completed');

            if (etapa === numero) {
                step.classList.add('active');
            }

            if (etapa < numero) {
                step.classList.add('completed');
            }
        });

        linhas.forEach((linha, index) => {
            const etapa = index + 1;

            linha.classList.remove('completed');

            if (etapa < numero) {
                linha.classList.add('completed');
            }
        });

        const indicador = document.querySelector('.step-indicator');

        if (indicador) {
            indicador.setAttribute(
                'aria-label',
                `Etapa ${numero} de 3`
            );
        }
    }

    // =========================================================
    // PREENCHIMENTO DOS DADOS DO PAGAMENTO
    // =========================================================

    function preencherResumo(pagamento) {
        if (!pagamento || typeof pagamento !== 'object') {
            throw new Error('DADOS_PAGAMENTO_INVALIDOS');
        }

        const valor = Number(pagamento.value);
        const valorAtualizado = Number(pagamento.updatedValue);

        if (
            typeof pagamento.beneficiary !== 'string' ||
            !pagamento.beneficiary.trim() ||
            typeof pagamento.description !== 'string' ||
            !pagamento.description.trim() ||
            !Number.isFinite(valor) ||
            valor < 0 ||
            !Number.isFinite(valorAtualizado) ||
            valorAtualizado < 0 ||
            typeof pagamento.dueDate !== 'string' ||
            !pagamento.dueDate.trim()
        ) {
            throw new Error('DADOS_PAGAMENTO_INVALIDOS');
        }

        if (paymentBeneficiary) {
            paymentBeneficiary.textContent = pagamento.beneficiary;
        }

        if (paymentDescription) {
            paymentDescription.textContent = pagamento.description;
        }

        if (paymentValue) {
            paymentValue.textContent = formatarMoeda(valor);
        }

        if (paymentDueDate) {
            paymentDueDate.textContent = pagamento.dueDate;
        }

        if (paymentUpdatedValue) {
            paymentUpdatedValue.textContent =
                formatarMoeda(valorAtualizado);
        }
    }

    function limparDadosPagamento() {
        const campos = [
            paymentBeneficiary,
            paymentDescription,
            paymentValue,
            paymentDueDate,
            paymentUpdatedValue,
            resultBeneficiary,
            resultValue,
            resultDateTime,
            resultTransactionId
        ];

        campos.forEach(campo => {
            if (campo) campo.textContent = '—';
        });
    }

    // =========================================================
    // CÓDIGO DE PAGAMENTO
    // =========================================================

    paymentCode.addEventListener('input', () => {
        paymentCode.value = paymentCode.value
            .replace(/\D/g, '')
            .substring(0, 48);

        limparErroCampo();
        limparAlerta();
    });

    // =========================================================
    // CONSULTAR PAGAMENTO
    // =========================================================

    paymentCodeForm.addEventListener('submit', async event => {
        event.preventDefault();

        if (consultaEmAndamento || confirmacaoEmAndamento) {
            return;
        }

        limparErroCampo();
        limparAlerta();

        const codigo = paymentCode.value.trim();

        if (!codigo) {
            mostrarErroCampo('Informe o código de pagamento.');
            paymentCode.focus();
            return;
        }

        if (codigo.length < 8 || codigo.length > 48) {
            mostrarErroCampo(
                'Informe um código de pagamento válido, com 8 a 48 dígitos.'
            );
            paymentCode.focus();
            return;
        }

        consultaEmAndamento = true;
        consultPaymentButton.disabled = true;

        if (consultButtonText) {
            consultButtonText.textContent = 'Consultando...';
        }

        if (consultButtonSpinner) {
            consultButtonSpinner.hidden = false;
        }

        try {
            const resposta = await requisicaoAPI(API.consultar, {
                codigo
            });

            if (
                resposta.status !== 'FOUND' ||
                !resposta.pagamento
            ) {
                throw new Error('PAYMENT_NOT_FOUND');
            }

            preencherResumo(resposta.pagamento);

            pagamentoAtual = resposta.pagamento;
            codigoPagamentoAtual = codigo;
            respostaPagamentoAtual = null;
            mfaChallengeId = null;

            mostrarEtapa(2);
            limparAlerta();

        } catch (erro) {
            console.error('Erro ao consultar pagamento:', erro);

            pagamentoAtual = null;

            mostrarAlerta(
                erro.message === 'DADOS_PAGAMENTO_INVALIDOS'
                    ? 'Os dados recebidos para o pagamento são inválidos.'
                    : 'Não foi possível consultar o pagamento. Verifique o código e tente novamente.'
            );
        } finally {
            consultaEmAndamento = false;
            consultPaymentButton.disabled = false;

            if (consultButtonText) {
                consultButtonText.textContent = 'Consultar pagamento';
            }

            if (consultButtonSpinner) {
                consultButtonSpinner.hidden = true;
            }
        }
    });

    // =========================================================
    // VOLTAR PARA O CÓDIGO
    // =========================================================

    if (backToPaymentCode) {
        backToPaymentCode.addEventListener('click', () => {
            if (confirmacaoEmAndamento || mfaEmAndamento) return;

            mostrarEtapa(1);
            limparAlerta();

            requestAnimationFrame(() => paymentCode.focus());
        });
    }

    // =========================================================
    // CONFIRMAR PAGAMENTO
    // =========================================================

    if (confirmPaymentButton) {
        confirmPaymentButton.addEventListener('click', async () => {
            if (
                confirmacaoEmAndamento ||
                mfaEmAndamento ||
                !pagamentoAtual
            ) {
                return;
            }

            confirmacaoEmAndamento = true;
            confirmPaymentButton.disabled = true;

            if (confirmButtonSpinner) {
                confirmButtonSpinner.hidden = false;
            }

            limparAlerta();

            try {
                const resposta = await requisicaoAPI(
                    API.confirmar,
                    {
                        codigo: codigoPagamentoAtual
                    }
                );

                if (resposta.mfaRequired === true) {
                    if (
                        typeof resposta.challengeId === 'string' &&
                        resposta.challengeId.length > 0
                    ) {
                        mfaChallengeId = resposta.challengeId;
                    } else {
                        mfaChallengeId = null;
                    }

                    abrirMfa();
                    return;
                }

                if (
                    resposta.mfaRequired === false &&
                    resposta.status === 'COMPLETED'
                ) {
                    respostaPagamentoAtual = resposta;
                    finalizarPagamento(resposta);
                    return;
                }

                throw new Error('PAYMENT_CONFIRMATION_FAILED');

            } catch (erro) {
                console.error(
                    'Erro ao confirmar pagamento:',
                    erro
                );

                mostrarAlerta(
                    'Não foi possível confirmar o pagamento. Tente novamente.'
                );
            } finally {
                confirmacaoEmAndamento = false;
                confirmPaymentButton.disabled = false;

                if (confirmButtonSpinner) {
                    confirmButtonSpinner.hidden = true;
                }
            }
        });
    }

    // =========================================================
    // ABRIR MFA
    // =========================================================

    function abrirMfa() {
        if (!mfaModal) {
            mostrarAlerta(
                'Não foi possível abrir a autenticação adicional.'
            );
            return;
        }

        if (mfaError) {
            mfaError.textContent = '';
        }

        if (mfaCode) {
            mfaCode.value = '';
            mfaCode.setAttribute('aria-invalid', 'false');
        }

        scrollAnterior = document.body.style.overflow;

        mfaModal.hidden = false;
        mfaModal.classList.add('modal-open');

        document.body.style.overflow = 'hidden';

        requestAnimationFrame(() => {
            if (mfaCode) mfaCode.focus();
        });
    }

    // =========================================================
    // FECHAR MFA
    // =========================================================

    function fecharMfa() {
        if (!mfaModal || mfaEmAndamento) return;

        mfaModal.hidden = true;
        mfaModal.classList.remove('modal-open');

        document.body.style.overflow = scrollAnterior;

        if (mfaCode) {
            mfaCode.value = '';
        }

        requestAnimationFrame(() => {
            if (confirmPaymentButton) {
                confirmPaymentButton.focus();
            }
        });
    }

    if (closeMfa) {
        closeMfa.addEventListener('click', fecharMfa);
    }

    if (mfaModal) {
        mfaModal.addEventListener('click', event => {
            if (
                event.target === mfaModal &&
                !mfaEmAndamento
            ) {
                fecharMfa();
            }
        });
    }

    document.addEventListener('keydown', event => {
        if (
            event.key === 'Escape' &&
            mfaModal &&
            !mfaModal.hidden &&
            !mfaEmAndamento
        ) {
            fecharMfa();
        }
    });

    // =========================================================
    // CAMPO MFA
    // =========================================================

    if (mfaCode) {
        mfaCode.addEventListener('input', () => {
            mfaCode.value = mfaCode.value
                .replace(/\D/g, '')
                .substring(0, 6);

            if (mfaError) {
                mfaError.textContent = '';
            }

            mfaCode.setAttribute('aria-invalid', 'false');
        });
    }

    // =========================================================
    // VALIDAR MFA
    // =========================================================

    if (mfaForm) {
        mfaForm.addEventListener('submit', async event => {
            event.preventDefault();

            if (
                mfaEmAndamento ||
                confirmacaoEmAndamento ||
                !pagamentoAtual
            ) {
                return;
            }

            const codigo = mfaCode.value.trim();

            if (mfaError) {
                mfaError.textContent = '';
            }

            if (!/^\d{6}$/.test(codigo)) {
                if (mfaError) {
                    mfaError.textContent =
                        'Digite um código de 6 dígitos.';
                }

                mfaCode.setAttribute('aria-invalid', 'true');
                mfaCode.focus();
                return;
            }

            mfaEmAndamento = true;
            mfaConfirmButton.disabled = true;
            mfaConfirmButton.textContent = 'Validando...';

            try {
                const dadosMfa = {
                    code: codigo,
                    codigoPagamento: codigoPagamentoAtual
                };

                if (mfaChallengeId) {
                    dadosMfa.challengeId = mfaChallengeId;
                }

                const respostaMfa = await requisicaoAPI(
                    API.mfa,
                    dadosMfa
                );

                if (respostaMfa.status !== 'AUTHENTICATED') {
                    if (mfaError) {
                        mfaError.textContent =
                            'Código inválido ou expirado.';
                    }

                    mfaCode.value = '';
                    mfaCode.setAttribute('aria-invalid', 'true');
                    mfaCode.focus();
                    return;
                }

                const dadosConfirmacao = {
                    codigo: codigoPagamentoAtual
                };

                if (mfaChallengeId) {
                    dadosConfirmacao.challengeId = mfaChallengeId;
                }

                const respostaPagamento = await requisicaoAPI(
                    API.confirmar,
                    dadosConfirmacao
                );

                if (respostaPagamento.status !== 'COMPLETED') {
                    throw new Error('PAYMENT_NOT_COMPLETED');
                }

                respostaPagamentoAtual = respostaPagamento;
                mfaChallengeId = null;

                mfaModal.hidden = true;
                mfaModal.classList.remove('modal-open');

                document.body.style.overflow = scrollAnterior;

                finalizarPagamento(respostaPagamentoAtual);

            } catch (erro) {
                console.error('Erro durante a validação MFA:', erro);

                if (mfaError) {
                    mfaError.textContent =
                        'Não foi possível validar o código ou concluir o pagamento. Tente novamente.';
                }
            } finally {
                mfaEmAndamento = false;
                mfaConfirmButton.disabled = false;
                mfaConfirmButton.textContent = 'Confirmar código';
            }
        });
    }

    // =========================================================
    // FINALIZAR PAGAMENTO
    // =========================================================

    function finalizarPagamento(resposta) {
        if (!pagamentoAtual || !resposta) return;

        if (resposta.status !== 'COMPLETED') {
            mostrarAlerta(
                'O pagamento ainda não foi confirmado.'
            );
            return;
        }

        if (resultBeneficiary) {
            resultBeneficiary.textContent =
                pagamentoAtual.beneficiary || '—';
        }

        if (resultValue) {
            resultValue.textContent = formatarMoeda(
                pagamentoAtual.updatedValue
            );
        }

        if (resultDateTime) {
            resultDateTime.textContent =
                resposta.dateTime || dataAtualFormatada();
        }

        if (resultTransactionId) {
            resultTransactionId.textContent =
                resposta.transactionId || '—';
        }

        limparAlerta();
        mostrarEtapa(3);

        if (REDIRECIONAR_APOS_PAGAMENTO) {
            window.setTimeout(() => {
                window.location.assign(PAGINA_DASHBOARD);
            }, 1500);
        }
    }

    // =========================================================
    // NOVO PAGAMENTO
    // =========================================================

    if (newPaymentButton) {
        newPaymentButton.addEventListener('click', () => {
            if (
                mfaEmAndamento ||
                consultaEmAndamento ||
                confirmacaoEmAndamento
            ) {
                return;
            }

            pagamentoAtual = null;
            codigoPagamentoAtual = '';
            respostaPagamentoAtual = null;
            mfaChallengeId = null;

            paymentCode.value = '';

            limparErroCampo();
            limparAlerta();
            limparDadosPagamento();

            mostrarEtapa(1);

            requestAnimationFrame(() => paymentCode.focus());
        });
    }

    // =========================================================
    // COMPROVANTE
    // =========================================================

    if (paymentReceiptButton) {
        paymentReceiptButton.addEventListener('click', () => {
            if (
                !respostaPagamentoAtual ||
                respostaPagamentoAtual.status !== 'COMPLETED'
            ) {
                mostrarAlerta(
                    'Não há um pagamento concluído para imprimir.'
                );
                return;
            }

            window.print();
        });
    }

    // =========================================================
    // INICIALIZAÇÃO
    // =========================================================

    limparDadosPagamento();
    limparErroCampo();
    limparAlerta();
    mostrarEtapa(1);

});

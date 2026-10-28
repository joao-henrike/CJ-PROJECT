"use strict";

/* ======================================================
   CONFIGURAÇÃO
====================================================== */

const CONFIG = {
    endpoints: {
        conta: "/api/minha-conta",
        destinatario: "/api/destinatarios/consultar",
        transferencias: "/api/transferencias",
        validarMfa: "/api/transferencias/validar-mfa",
        historico: "/api/transferencias"
    }
};

/* ======================================================
   ELEMENTOS HTML
====================================================== */

const transferForm = document.getElementById("transferForm");
const confirmationModal = document.getElementById("confirmationModal");
const mfaModal = document.getElementById("mfaModal");
const resultModal = document.getElementById("resultModal");
const mfaForm = document.getElementById("mfaForm");

const contaOrigem = document.getElementById("contaOrigem");
const contaDestino = document.getElementById("contaDestino");
const valor = document.getElementById("valor");
const dataAgendada = document.getElementById("dataAgendada");
const mfaCode = document.getElementById("mfaCode");

const saldoElement = document.querySelector(".field-help strong");
const connectionError = document.getElementById("connectionError");

const confirmationRecipient = confirmationModal?.querySelector(
    ".confirmation-details div:nth-child(1) strong"
);

const confirmationInstitution = confirmationModal?.querySelector(
    ".confirmation-details div:nth-child(2) strong"
);

const confirmationAccount = confirmationModal?.querySelector(
    ".confirmation-details div:nth-child(3) strong"
);

const confirmationValue = confirmationModal?.querySelector(
    ".confirmation-total strong"
);

const confirmationButton = confirmationModal?.querySelector(".modal-button");

const resultTitle = document.getElementById("resultTitle");
const resultDescription = document.getElementById("resultDescription");

const resultTransactionId = resultModal?.querySelector(
    ".result-card div:nth-child(1) strong"
);

const resultDateTime = resultModal?.querySelector(
    ".result-card div:nth-child(2) strong"
);

const resultValue = resultModal?.querySelector(
    ".result-card div:nth-child(3) strong"
);

const resultStatus = resultModal?.querySelector(
    ".result-card div:nth-child(4) strong"
);

const historyLink = document.querySelector(".history-link");

const cancelButton = document.querySelector(
    ".form-actions .secondary-button"
);

const receiptButton = resultModal?.querySelector(".secondary-button");
const dashboardButton = resultModal?.querySelector(".primary-button");

/* ======================================================
   ESTADO
====================================================== */

const state = {
    etapa: 1,
    conta: null,
    destinatario: null,
    transferencia: null,
    resultado: null,
    desafioMfaId: null,
    requerMfa: false,
    processando: false,
    carregando: false,
    offline: !navigator.onLine
};

/* ======================================================
   UTILITÁRIOS
====================================================== */

function parseMoney(value) {
    if (typeof value === "number") {
        return Number.isFinite(value) ? value : 0;
    }

    if (!value) {
        return 0;
    }

    let text = String(value)
        .replace(/\s/g, "")
        .replace(/R\$/gi, "");

    if (text.includes(",")) {
        text = text.replace(/\./g, "").replace(",", ".");
    }

    const number = Number(text);

    return Number.isFinite(number) ? number : 0;
}

function formatMoney(value) {
    const number = Number(value);

    return (Number.isFinite(number) ? number : 0).toLocaleString(
        "pt-BR",
        {
            style: "currency",
            currency: "BRL"
        }
    );
}

function formatDate(value) {
    if (!value) {
        return "--";
    }

    const parts = String(value).split("-");

    if (parts.length !== 3) {
        return String(value);
    }

    return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

function formatDateTime(value) {
    if (!value) {
        return "--";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return String(value);
    }

    return date.toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"
    });
}

function todayISO() {
    const now = new Date();
    const offset = now.getTimezoneOffset() * 60000;

    return new Date(now.getTime() - offset)
        .toISOString()
        .slice(0, 10);
}

function obterTokenCSRF() {
    return document.querySelector('meta[name="csrf-token"]')
        ?.getAttribute("content") || "";
}

function mostrarAvisoPagina(mensagem) {
    if (!connectionError) {
        return;
    }

    connectionError.textContent = mensagem;
    connectionError.hidden = false;
}

function limparAvisoPagina() {
    if (!connectionError) {
        return;
    }

    connectionError.textContent = "";
    connectionError.hidden = true;
}

/* ======================================================
   COMUNICAÇÃO COM O BACKEND
====================================================== */

class ApiError extends Error {
    constructor(message, status, data) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.data = data;
    }
}

class NetworkError extends Error {
    constructor() {
        super("Não foi possível conectar ao servidor.");
        this.name = "NetworkError";
    }
}

async function apiRequest(url, options = {}) {
    if (!navigator.onLine) {
        state.offline = true;
        throw new NetworkError();
    }

    const headers = new Headers(options.headers || {});

    headers.set("Accept", "application/json");

    if (options.body !== undefined) {
        headers.set("Content-Type", "application/json");
    }

    const csrfToken = obterTokenCSRF();

    if (csrfToken) {
        headers.set("X-CSRF-Token", csrfToken);
    }

    let response;

    try {
        response = await fetch(url, {
            ...options,
            headers,
            credentials: "same-origin"
        });
    } catch {
        state.offline = !navigator.onLine;
        throw new NetworkError();
    }

    state.offline = false;

    let data = null;

    try {
        const contentType = response.headers.get("content-type") || "";

        if (contentType.includes("application/json")) {
            data = await response.json();
        } else {
            const text = await response.text();

            if (text) {
                data = { mensagem: text };
            }
        }
    } catch {
        throw new ApiError(
            "O servidor retornou uma resposta inválida.",
            response.status,
            null
        );
    }

    if (!response.ok) {
        throw new ApiError(
            data?.mensagem ||
            data?.message ||
            "Não foi possível concluir a solicitação.",
            response.status,
            data
        );
    }

    return data;
}

/* ======================================================
   TRATAMENTO DE ERROS
====================================================== */

function mensagemErro(error) {
    if (error instanceof NetworkError) {
        return "Sem conexão com o servidor. Verifique sua conexão e tente novamente.";
    }

    if (error instanceof ApiError) {
        return error.message;
    }

    return error?.message || "Ocorreu um erro inesperado.";
}

function tratarErro(error, contexto) {
    if (!(error instanceof NetworkError)) {
        console.error(contexto, error);
    }
}

window.addEventListener("offline", () => {
    state.offline = true;
});

window.addEventListener("online", () => {
    state.offline = false;
    limparAvisoPagina();
});

/* ======================================================
   FUNÇÕES DE ACESSO AO BACKEND REAL
====================================================== */

async function obterContaReal() {
    return apiRequest(CONFIG.endpoints.conta, {
        method: "GET"
    });
}

async function consultarDestinatarioReal(numeroConta) {
    return apiRequest(CONFIG.endpoints.destinatario, {
        method: "POST",
        body: JSON.stringify({
            contaDestino: numeroConta
        })
    });
}

async function iniciarTransferenciaReal(dados) {
    return apiRequest(CONFIG.endpoints.transferencias, {
        method: "POST",
        body: JSON.stringify({
            contaOrigem: dados.origem.id,
            contaDestino: dados.destino.conta,
            valor: dados.valor,
            data: dados.data
        })
    });
}

async function confirmarTransferenciaComMfa(dados, codigo) {
    return apiRequest(CONFIG.endpoints.validarMfa, {
        method: "POST",
        body: JSON.stringify({
            desafioMfaId: state.desafioMfaId,
            codigoMfa: codigo,
            contaOrigem: dados.origem.id,
            contaDestino: dados.destino.conta,
            valor: dados.valor,
            data: dados.data
        })
    });
}

async function carregarHistoricoReal() {
    return apiRequest(CONFIG.endpoints.historico, {
        method: "GET"
    });
}

/* ======================================================
   CARREGAR DADOS DA CONTA
====================================================== */

async function carregarConta() {
    if (state.carregando) {
        return;
    }

    state.carregando = true;

    if (transferForm) {
        transferForm.querySelectorAll("input, select, button")
            .forEach(element => {
                element.disabled = true;
            });
    }

    try {
        const conta = await obterContaReal();

        if (!conta?.id) {
            throw new Error("O servidor retornou dados inválidos da conta.");
        }

        state.conta = conta;

        if (contaOrigem) {
            contaOrigem.replaceChildren();

            const option = document.createElement("option");
            option.value = conta.id;
            option.textContent =
                `${conta.tipo} · Agência ${conta.agencia} · ${conta.numero}`;

            contaOrigem.appendChild(option);
        }

        if (saldoElement) {
            saldoElement.textContent = formatMoney(conta.saldoDisponivel);
        }

        if (dataAgendada && !dataAgendada.value) {
            dataAgendada.value = todayISO();
        }

        limparAvisoPagina();
    } catch (error) {
        tratarErro(error, "Erro ao carregar conta:");

        if (error instanceof NetworkError) {
            mostrarAvisoPagina(
                "Não foi possível conectar ao servidor. Os dados da conta serão carregados quando a conexão estiver disponível."
            );
        } else {
            mostrarAvisoPagina(mensagemErro(error));
        }
    } finally {
        state.carregando = false;

        if (transferForm) {
            transferForm.querySelectorAll("input, select, button")
                .forEach(element => {
                    element.disabled = false;
                });
        }
    }
}

/* ======================================================
   CONTROLE DOS MODAIS
====================================================== */

function openModal(modal) {
    if (!modal) {
        return;
    }

    modal.hidden = false;
    document.body.style.overflow = "hidden";

    modal.querySelector(
        'button:not(:disabled), input:not(:disabled), select:not(:disabled), a'
    )?.focus();
}

function closeModal(modal) {
    if (!modal) {
        return;
    }

    modal.hidden = true;

    const algumAberto = [
        confirmationModal,
        mfaModal,
        resultModal
    ].some(element => element && !element.hidden);

    if (!algumAberto) {
        document.body.style.overflow = "";
    }
}

function closeAllModals() {
    [
        confirmationModal,
        mfaModal,
        resultModal
    ].forEach(closeModal);

    document.body.style.overflow = "";
}

/* ======================================================
   ETAPAS VISUAIS
====================================================== */

function setStep(step) {
    state.etapa = step;

    document.querySelectorAll(".steps .step")
        .forEach((element, index) => {
            const number = index + 1;

            element.classList.remove("active", "completed");

            if (number < step) {
                element.classList.add("completed");
            }

            if (number === step) {
                element.classList.add("active");
            }
        });
}

/* ======================================================
   DADOS DO FORMULÁRIO
====================================================== */

function collectTransferData() {
    return {
        origem: {
            id: contaOrigem?.value || "",
            descricao:
                contaOrigem?.selectedOptions?.[0]?.textContent?.trim() || ""
        },
        destino: {
            conta: contaDestino?.value.trim() || "",
            nome: "",
            banco: "",
            agencia: ""
        },
        valor: parseMoney(valor?.value),
        data: dataAgendada?.value || ""
    };
}

/* ======================================================
   VALIDAÇÃO DO FORMULÁRIO
====================================================== */

function getErrorElement(field) {
    return field?.closest(".field-group")
        ?.querySelector(".field-error") || null;
}

function setError(field, message) {
    if (!field) {
        return;
    }

    field.classList.add("input-error");
    field.setAttribute("aria-invalid", "true");

    const error = getErrorElement(field);

    if (error) {
        error.textContent = message;
    }
}

function clearError(field) {
    if (!field) {
        return;
    }

    field.classList.remove("input-error");
    field.setAttribute("aria-invalid", "false");

    const error = getErrorElement(field);

    if (error) {
        error.textContent = "";
    }
}

function clearFormErrors() {
    [contaDestino, valor, dataAgendada].forEach(clearError);
}

function validateTransfer() {
    clearFormErrors();

    let valid = true;

    const conta = contaDestino?.value.trim() || "";
    const numerosConta = conta.replace(/\D/g, "");

    if (numerosConta.length < 5 || numerosConta.length > 20) {
        setError(contaDestino, "Informe uma conta de destino válida.");
        valid = false;
    }

    const amount = parseMoney(valor?.value);

    if (!Number.isFinite(amount) || amount <= 0) {
        setError(valor, "Informe um valor maior que R$ 0,00.");
        valid = false;
    }

    if (!dataAgendada?.value) {
        setError(dataAgendada, "Informe a data da transferência.");
        valid = false;
    } else if (dataAgendada.value < todayISO()) {
        setError(dataAgendada, "A data não pode estar no passado.");
        valid = false;
    }

    if (!contaOrigem?.value || !state.conta) {
        mostrarAvisoPagina(
            "Os dados da conta não estão disponíveis. Verifique a conexão e tente novamente."
        );

        valid = false;
    }

    return valid;
}

/* ======================================================
   FORMATAÇÃO DO VALOR
====================================================== */

function formatValueInput() {
    if (!valor) {
        return;
    }

    const digits = valor.value.replace(/\D/g, "");

    if (!digits) {
        valor.value = "";
        return;
    }

    const padded = digits.padStart(3, "0");
    const cents = padded.slice(-2);

    let integer = padded.slice(0, -2);
    integer = integer.replace(/^0+(?=\d)/, "");
    integer = integer.replace(/\B(?=(\d{3})+(?!\d))/g, ".");

    valor.value = `${integer},${cents}`;
}

valor?.addEventListener("input", () => {
    formatValueInput();
    clearError(valor);
});

contaDestino?.addEventListener("input", () => {
    contaDestino.value = contaDestino.value.replace(/[^\d-]/g, "");
    clearError(contaDestino);
});

[contaDestino, dataAgendada].forEach(field => {
    field?.addEventListener("input", () => clearError(field));
});

/* ======================================================
   CONSULTA DO DESTINATÁRIO
====================================================== */

async function updateConfirmation() {
    const data = state.transferencia;

    if (!data) {
        return false;
    }

    try {
        const destinatario = await consultarDestinatarioReal(
            data.destino.conta
        );

        if (!destinatario?.conta || !destinatario?.nome) {
            throw new Error(
                "O servidor retornou dados incompletos do destinatário."
            );
        }

        state.destinatario = destinatario;

        data.destino = {
            ...data.destino,
            ...destinatario
        };

        if (confirmationRecipient) {
            confirmationRecipient.textContent = destinatario.nome;
        }

        if (confirmationInstitution) {
            confirmationInstitution.textContent =
                destinatario.banco || "Não informado";
        }

        if (confirmationAccount) {
            confirmationAccount.textContent =
                `Agência ${destinatario.agencia || "--"} · ${destinatario.conta}`;
        }

        if (confirmationValue) {
            confirmationValue.textContent = formatMoney(data.valor);
        }

        limparAvisoPagina();

        return true;
    } catch (error) {
        tratarErro(error, "Erro ao consultar destinatário:");

        mostrarAvisoPagina(mensagemErro(error));

        return false;
    }
}

/* ======================================================
   ETAPA 1 — ENVIO DO FORMULÁRIO
====================================================== */

transferForm?.addEventListener("submit", async event => {
    event.preventDefault();

    if (state.processando || state.carregando) {
        return;
    }

    if (!validateTransfer()) {
        transferForm.querySelector(".input-error")?.focus();
        return;
    }

    const submitButton = transferForm.querySelector(
        'button[type="submit"]'
    );

    if (submitButton) {
        submitButton.disabled = true;
    }

    try {
        state.transferencia = collectTransferData();

        const consultado = await updateConfirmation();

        if (!consultado) {
            state.transferencia = null;
            return;
        }

        setStep(2);
        openModal(confirmationModal);
    } finally {
        if (submitButton) {
            submitButton.disabled = false;
        }
    }
});

/* ======================================================
   ETAPA 2 — CONFIRMAÇÃO DA TRANSFERÊNCIA
====================================================== */

confirmationButton?.addEventListener("click", async () => {
    if (!state.transferencia || state.processando) {
        return;
    }

    state.processando = true;
    confirmationButton.disabled = true;

    try {
        const resposta = await iniciarTransferenciaReal(
            state.transferencia
        );

        if (resposta?.requerMfa === true) {
            if (!resposta.desafioMfaId) {
                throw new Error(
                    "O servidor não retornou o identificador do desafio MFA."
                );
            }

            state.requerMfa = true;
            state.desafioMfaId = resposta.desafioMfaId;

            if (mfaCode) {
                mfaCode.value = "";
                clearMfaError();
            }

            closeModal(confirmationModal);
            setStep(3);
            openModal(mfaModal);

            return;
        }

        if (resposta?.requerMfa !== false) {
            throw new Error(
                resposta?.mensagem ||
                "O servidor não informou se o MFA é necessário."
            );
        }

        if (resposta.sucesso !== true) {
            throw new Error(
                resposta.mensagem ||
                "A transferência não foi concluída."
            );
        }

        state.requerMfa = false;
        state.desafioMfaId = null;
        state.resultado = resposta;

        showSuccess(resposta);
    } catch (error) {
        tratarErro(error, "Erro ao iniciar transferência:");

        if (error instanceof NetworkError) {
            mostrarAvisoPagina(mensagemErro(error));
        } else {
            showError(mensagemErro(error));
        }
    } finally {
        state.processando = false;
        confirmationButton.disabled = false;
    }
});

/* ======================================================
   AUTENTICAÇÃO MFA
====================================================== */

function setMfaError(message) {
    const error = document.getElementById("mfaError");

    if (error) {
        error.textContent = message;
    }

    if (mfaCode) {
        mfaCode.classList.add("input-error");
        mfaCode.setAttribute("aria-invalid", "true");
    }
}

function clearMfaError() {
    const error = document.getElementById("mfaError");

    if (error) {
        error.textContent = "";
    }

    if (mfaCode) {
        mfaCode.classList.remove("input-error");
        mfaCode.setAttribute("aria-invalid", "false");
    }
}

mfaCode?.addEventListener("input", () => {
    mfaCode.value = mfaCode.value.replace(/\D/g, "").slice(0, 6);
    clearMfaError();
});

mfaForm?.addEventListener("submit", async event => {
    event.preventDefault();

    if (state.processando || !state.transferencia) {
        return;
    }

    clearMfaError();

    const code = mfaCode?.value.trim() || "";

    if (!/^\d{6}$/.test(code)) {
        setMfaError("Informe um código de 6 dígitos.");
        mfaCode?.focus();
        return;
    }

    if (!state.requerMfa || !state.desafioMfaId) {
        setMfaError(
            "Não há um desafio MFA válido. Reinicie a operação."
        );
        return;
    }

    await processTransfer(code);
});

/* ======================================================
   PROCESSAMENTO DA TRANSFERÊNCIA
====================================================== */

async function processTransfer(code) {
    if (
        state.processando ||
        !state.transferencia ||
        !state.requerMfa ||
        !state.desafioMfaId
    ) {
        return;
    }

    state.processando = true;

    const submitButton = mfaForm?.querySelector(
        'button[type="submit"]'
    );

    const originalText = submitButton?.textContent || "";

    if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = "Validando...";
    }

    try {
        const resposta = await confirmarTransferenciaComMfa(
            state.transferencia,
            code
        );

        if (resposta?.sucesso !== true) {
            throw new Error(
                resposta?.mensagem ||
                "A transferência não foi autorizada."
            );
        }

        state.resultado = resposta;
        state.desafioMfaId = null;

        showSuccess(resposta);
    } catch (error) {
        tratarErro(error, "Erro ao validar MFA:");

        setMfaError(mensagemErro(error));

        if (error instanceof NetworkError) {
            mostrarAvisoPagina(mensagemErro(error));
        }

        mfaCode?.select();
    } finally {
        state.processando = false;

        if (submitButton) {
            submitButton.disabled = false;
            submitButton.textContent = originalText;
        }
    }
}

/* ======================================================
   RESULTADO — SUCESSO
====================================================== */

function showSuccess(response) {
    closeModal(confirmationModal);
    closeModal(mfaModal);

    if (resultTitle) {
        resultTitle.textContent = "Transferência processada";
    }

    if (resultDescription) {
        resultDescription.textContent =
            response.mensagem ||
            "A operação foi processada pelo servidor.";
    }

    if (resultTransactionId) {
        resultTransactionId.textContent =
            response.transactionId || "Não informado";
    }

    if (resultDateTime) {
        resultDateTime.textContent = formatDateTime(response.data);
    }

    if (resultValue) {
        resultValue.textContent = formatMoney(
            response.valor ?? state.transferencia?.valor ?? 0
        );
    }

    if (resultStatus) {
        resultStatus.textContent = response.status || "PROCESSADA";
        resultStatus.classList.add("success-text");
    }

    limparAvisoPagina();

    setStep(3);
    openModal(resultModal);
}

/* ======================================================
   RESULTADO — ERRO
====================================================== */

function showError(message) {
    closeModal(confirmationModal);
    closeModal(mfaModal);

    if (resultTitle) {
        resultTitle.textContent = "Não foi possível concluir";
    }

    if (resultDescription) {
        resultDescription.textContent =
            message || "Ocorreu um erro durante o processamento.";
    }

    if (resultTransactionId) {
        resultTransactionId.textContent = "Não confirmado";
    }

    if (resultDateTime) {
        resultDateTime.textContent = formatDateTime(new Date());
    }

    if (resultValue) {
        resultValue.textContent = formatMoney(
            state.transferencia?.valor || 0
        );
    }

    if (resultStatus) {
        resultStatus.textContent = "NÃO CONFIRMADA";
        resultStatus.classList.remove("success-text");
    }

    openModal(resultModal);
}

/* ======================================================
   FECHAMENTO DOS MODAIS
====================================================== */

document.querySelectorAll(".modal-close").forEach(button => {
    button.addEventListener("click", () => {
        const modal = button.closest(".modal-overlay");

        if (!state.processando) {
            closeModal(modal);
        }
    });
});

[
    confirmationModal,
    mfaModal,
    resultModal
].forEach(modal => {
    modal?.addEventListener("click", event => {
        if (event.target === modal && !state.processando) {
            closeModal(modal);
        }
    });
});

document.addEventListener("keydown", event => {
    if (event.key !== "Escape" || state.processando) {
        return;
    }

    const aberto = [
        resultModal,
        mfaModal,
        confirmationModal
    ].find(modal => modal && !modal.hidden);

    if (aberto) {
        closeModal(aberto);
    }
});

/* ======================================================
   CANCELAMENTO
====================================================== */

cancelButton?.addEventListener("click", event => {
    event.preventDefault();

    if (state.processando) {
        return;
    }

    transferForm?.reset();

    if (dataAgendada) {
        dataAgendada.value = todayISO();
    }

    clearFormErrors();
    clearMfaError();
    limparAvisoPagina();

    state.transferencia = null;
    state.destinatario = null;
    state.resultado = null;
    state.desafioMfaId = null;
    state.requerMfa = false;

    setStep(1);
    closeAllModals();
});

/* ======================================================
   HISTÓRICO
====================================================== */

historyLink?.addEventListener("click", async event => {
    event.preventDefault();

    try {
        const historico = await carregarHistoricoReal();

        document.dispatchEvent(
            new CustomEvent("transferencias:historico-carregado", {
                detail: historico
            })
        );
    } catch (error) {
        tratarErro(error, "Erro ao carregar histórico:");
        mostrarAvisoPagina(mensagemErro(error));
    }
});

/* ======================================================
   NOTIFICAÇÕES E PERFIL
====================================================== */

document.querySelector(".notification-button")?.addEventListener(
    "click",
    () => {
        document.dispatchEvent(
            new CustomEvent("notificacoes:solicitadas")
        );
    }
);

document.querySelector(".profile-button")?.addEventListener(
    "click",
    () => {
        document.dispatchEvent(
            new CustomEvent("perfil:solicitado")
        );
    }
);

/* ======================================================
   COMPROVANTE
====================================================== */

receiptButton?.addEventListener("click", event => {
    event.preventDefault();

    const data = state.transferencia;
    const resposta = state.resultado;

    if (!data || !resposta || resposta.sucesso !== true) {
        return;
    }

    const receipt = [
        "COMPROVANTE DE TRANSFERÊNCIA",
        "--------------------------------",
        `ID: ${resposta.transactionId || "-"}`,
        `Destinatário: ${data.destino.nome || "-"}`,
        `Banco: ${data.destino.banco || "-"}`,
        `Agência: ${data.destino.agencia || "-"}`,
        `Conta: ${data.destino.conta || "-"}`,
        `Valor: ${formatMoney(resposta.valor ?? data.valor)}`,
        `Data agendada: ${formatDate(data.data)}`,
        `Data do processamento: ${formatDateTime(resposta.data)}`,
        `Status: ${resposta.status || "-"}`
    ].join("\n");

    const printWindow = window.open(
        "",
        "_blank",
        "width=700,height=700"
    );

    if (!printWindow) {
        mostrarAvisoPagina(
            "Permita pop-ups no navegador para visualizar o comprovante."
        );
        return;
    }

    const title = printWindow.document.createElement("title");
    title.textContent = "Comprovante de transferência";

    const heading = printWindow.document.createElement("h1");
    heading.textContent = "Comprovante de transferência";

    const content = printWindow.document.createElement("pre");
    content.textContent = receipt;

    const printButton = printWindow.document.createElement("button");
    printButton.textContent = "Imprimir";
    printButton.addEventListener("click", () => printWindow.print());

    printWindow.document.head.appendChild(title);
    printWindow.document.body.append(heading, content, printButton);

    printWindow.document.body.style.fontFamily = "Arial, sans-serif";
    printWindow.document.body.style.padding = "40px";
    content.style.whiteSpace = "pre-wrap";
    content.style.lineHeight = "1.7";

    printWindow.document.close();
});

/* ======================================================
   DASHBOARD
====================================================== */

dashboardButton?.addEventListener("click", event => {
    event.preventDefault();
    window.location.href = "dashboard.html";
});

/* ======================================================
   INICIALIZAÇÃO
====================================================== */

async function initialize() {
    closeAllModals();
    setStep(1);

    state.etapa = 1;
    state.transferencia = null;
    state.destinatario = null;
    state.resultado = null;
    state.desafioMfaId = null;
    state.requerMfa = false;
    state.processando = false;
    state.carregando = false;

    [
        contaDestino,
        valor,
        dataAgendada,
        mfaCode
    ].forEach(field => {
        field?.setAttribute("aria-invalid", "false");
    });

    if (dataAgendada) {
        dataAgendada.value = todayISO();
    }

    await carregarConta();
}

initialize();

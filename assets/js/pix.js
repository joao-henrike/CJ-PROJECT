"use strict";

const CONFIG = {
    apiBaseUrl: "/api",
    credentials: "include",
    endpoints: {
        conta: "/conta",
        consultarChave: "/pix/consultar-chave",
        iniciarPix: "/pix/iniciar",
        autenticarPix: "/pix/autenticar",
        executarPix: "/pix/execute"
    }
};

/* =========================================================
   ESTADO
========================================================= */

const state = {
    currentStep: 1,
    pixKeyType: "email",
    pixKey: "",
    amount: 0,
    recipient: null,
    account: null,

    intentId: null,
    mfaChallengeId: null,
    mfaRequired: false,

    transactionId: null,
    transactionDate: null,
    transactionStatus: null,

    processing: false
};

/* =========================================================
   ELEMENTOS EXISTENTES
========================================================= */

const elements = {
    recipientStep: document.getElementById("recipientStep"),
    confirmationStep: document.getElementById("confirmationStep"),
    resultStep: document.getElementById("resultStep"),

    pixKeyType: document.getElementById("pixKeyType"),
    pixKey: document.getElementById("pixKey"),
    pixKeyError: document.getElementById("pixKeyError"),
    consultPixKey: document.getElementById("consultPixKey"),

    recipientCard: document.getElementById("recipientCard"),
    recipientName: document.getElementById("recipientName"),
    recipientInstitution: document.getElementById("recipientInstitution"),
    recipientDocument: document.getElementById("recipientDocument"),

    pixAmount: document.getElementById("pixAmount"),
    pixAmountError: document.getElementById("pixAmountError"),
    continuePix: document.getElementById("continuePix"),

    backToRecipient: document.getElementById("backToRecipient"),
    confirmPix: document.getElementById("confirmPix"),

    confirmationRecipient: document.getElementById("confirmationRecipient"),
    confirmationInstitution: document.getElementById("confirmationInstitution"),
    confirmationKey: document.getElementById("confirmationKey"),
    confirmationAmount: document.getElementById("confirmationAmount"),

    resultIcon: document.getElementById("resultIcon"),
    resultStatus: document.getElementById("resultStatus"),
    resultTitle: document.getElementById("resultTitle"),
    resultDescription: document.getElementById("resultDescription"),
    resultAmount: document.getElementById("resultAmount"),
    transactionId: document.getElementById("transactionId"),
    resultRecipient: document.getElementById("resultRecipient"),
    resultDate: document.getElementById("resultDate"),
    receiptButton: document.getElementById("receiptButton"),

    mfaModal: document.getElementById("mfaModal"),
    closeMfa: document.getElementById("closeMfa"),
    mfaCode: document.getElementById("mfaCode"),
    mfaError: document.getElementById("mfaError"),
    confirmMfa: document.getElementById("confirmMfa"),

    receiptModal: document.getElementById("receiptModal"),
    closeReceipt: document.getElementById("closeReceipt"),
    closeReceiptButton: document.getElementById("closeReceiptButton")
};

/* =========================================================
   ELEMENTOS SEM ID
========================================================= */

function findAccountSourceElements() {
    const container = document.querySelector(".account-source");

    if (!container) return {};

    return {
        description: container.querySelector("strong"),
        balance: container.querySelector(".available-balance")
    };
}

function findConfirmationAccountElement() {
    const rows = document.querySelectorAll(
        "#confirmationStep .summary-row"
    );

    for (const row of rows) {
        const label = row.querySelector("span");

        if (
            label &&
            label.textContent.trim().toLowerCase() === "conta de origem"
        ) {
            return row.querySelector("strong");
        }
    }

    return null;
}

function findReceiptElements() {
    const modal = elements.receiptModal;

    if (!modal) return {};

    const result = {};

    modal.querySelectorAll(".receipt-row").forEach(row => {
        const label = row.querySelector("span");
        const value = row.querySelector("strong");

        if (!label || !value) return;

        const key = label.textContent.trim().toLowerCase();

        if (key === "status") result.status = value;
        if (key === "valor") result.amount = value;
        if (key === "destinatário") result.recipient = value;
        if (key === "instituição") result.institution = value;
        if (key === "chave pix") result.pixKey = value;
        if (key === "id da transação") result.transactionId = value;
        if (key === "data e hora") result.date = value;
    });

    return result;
}

const accountElements = findAccountSourceElements();
const confirmationAccountElement = findConfirmationAccountElement();
const receiptElements = findReceiptElements();

/* =========================================================
   UTILITÁRIOS
========================================================= */

function formatCurrency(value) {
    return new Intl.NumberFormat("pt-BR", {
        style: "currency",
        currency: "BRL"
    }).format(Number(value) || 0);
}

function parseAmount(value) {
    if (value == null || value === "") return 0;

    let normalized = String(value)
        .replace(/\s/g, "")
        .replace(/R\$/gi, "");

    if (normalized.includes(",")) {
        normalized = normalized
            .replace(/\./g, "")
            .replace(",", ".");
    }

    const amount = Number(normalized);

    return Number.isFinite(amount) ? amount : 0;
}

function clearErrors() {
    [
        elements.pixKeyError,
        elements.pixAmountError,
        elements.mfaError
    ].forEach(element => {
        if (element) element.textContent = "";
    });
}

function setButtonLoading(button, loading, loadingText, originalText) {
    if (!button) return;

    button.disabled = loading;
    button.textContent = loading ? loadingText : originalText;
}

function showError(element, message) {
    if (element) element.textContent = message;
}

/* =========================================================
   CLIENTE HTTP
========================================================= */

async function readResponse(response) {
    if (response.status === 204) return {};

    const contentType = response.headers.get("content-type") || "";

    if (contentType.includes("application/json")) {
        return response.json();
    }

    const text = await response.text();

    return text ? { message: text } : {};
}

function createApiError(response, data) {
    const error = new Error(
        data?.mensagem ||
        data?.message ||
        data?.error_description ||
        `Erro na comunicação com o servidor (${response.status}).`
    );

    error.status = response.status;
    error.data = data;

    return error;
}

async function apiRequest(path, options = {}) {
    const headers = {
        Accept: "application/json",
        ...options.headers
    };

    const response = await fetch(
        `${CONFIG.apiBaseUrl}${path}`,
        {
            ...options,
            credentials: CONFIG.credentials,
            headers
        }
    );

    const data = await readResponse(response);

    if (!response.ok) {
        throw createApiError(response, data);
    }

    return data;
}

/* =========================================================
   CARREGAR CONTA
========================================================= */

async function apiGetAccount() {
    return apiRequest(CONFIG.endpoints.conta, {
        method: "GET"
    });
}

function renderAccount(account) {
    if (!account) return;

    if (accountElements.description) {
        accountElements.description.textContent =
            `Conta corrente · ${account.number}`;
    }

    if (accountElements.balance) {
        accountElements.balance.textContent =
            `Saldo: ${formatCurrency(account.balance)}`;
    }

    if (confirmationAccountElement) {
        confirmationAccountElement.textContent =
            `${account.branch} · ${account.number}`;
    }
}

/* =========================================================
   CONSULTAR CHAVE PIX
========================================================= */

async function apiConsultarPixKey() {
    return apiRequest(CONFIG.endpoints.consultarChave, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            tipo: state.pixKeyType,
            chave: state.pixKey
        })
    });
}

async function consultPixKey() {
    clearErrors();

    const key = elements.pixKey?.value.trim();

    if (!key) {
        showError(elements.pixKeyError, "Informe uma chave PIX.");
        elements.pixKey?.focus();
        return;
    }

    state.pixKey = key;
    state.pixKeyType = elements.pixKeyType.value;
    state.recipient = null;

    if (elements.recipientCard) {
        elements.recipientCard.hidden = true;
    }

    const originalText = elements.consultPixKey.textContent;

    setButtonLoading(
        elements.consultPixKey,
        true,
        "Consultando...",
        originalText
    );

    try {
        const response = await apiConsultarPixKey();

        const recipient = response.recipient;

        if (response.success === false || !recipient) {
            throw new Error("O servidor não retornou o destinatário.");
        }

        state.recipient = recipient;

        elements.recipientName.textContent =
            recipient.name || "Não informado";

        elements.recipientInstitution.textContent =
            recipient.institution || "Não informada";

        elements.recipientDocument.textContent =
            recipient.document || "Não informado";

        elements.recipientCard.hidden = false;

    } catch (error) {
        state.recipient = null;

        if (elements.recipientCard) {
            elements.recipientCard.hidden = true;
        }

        showError(
            elements.pixKeyError,
            error.message || "Não foi possível consultar a chave PIX."
        );
    } finally {
        setButtonLoading(
            elements.consultPixKey,
            false,
            "Consultando...",
            originalText
        );
    }
}

/* =========================================================
   VALIDAR PRIMEIRA ETAPA
========================================================= */

function validateRecipientStep() {
    clearErrors();

    let valid = true;

    const key = elements.pixKey.value.trim();
    const amount = parseAmount(elements.pixAmount.value);

    if (!key) {
        showError(elements.pixKeyError, "Informe uma chave PIX.");
        valid = false;
    }

    if (!state.recipient || key !== state.pixKey) {
        showError(
            elements.pixKeyError,
            "Consulte novamente a chave PIX antes de continuar."
        );

        valid = false;
    }

    if (!amount || amount <= 0) {
        showError(elements.pixAmountError, "Informe um valor válido.");
        valid = false;
    } else if (!state.account) {
        showError(
            elements.pixAmountError,
            "Os dados da conta não estão disponíveis."
        );

        valid = false;
    } else if (amount > Number(state.account.balance)) {
        showError(elements.pixAmountError, "Saldo insuficiente.");
        valid = false;
    }

    return valid;
}

/* =========================================================
   CRIAR INTENÇÃO PIX
========================================================= */

async function apiCreatePixIntent() {
    return apiRequest(CONFIG.endpoints.iniciarPix, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            tipoChave: state.pixKeyType,
            chave: state.pixKey,
            valor: state.amount
        })
    });
}


function prepareConfirmation() {
    elements.confirmationRecipient.textContent =
        state.recipient.name || "Não informado";

    elements.confirmationInstitution.textContent =
        state.recipient.institution || "Não informada";

    elements.confirmationKey.textContent = state.pixKey;

    elements.confirmationAmount.textContent =
        formatCurrency(state.amount);

    if (confirmationAccountElement && state.account) {
        confirmationAccountElement.textContent =
            `${state.account.branch} · ${state.account.number}`;
    }
}

async function continueToConfirmation() {
    if (state.processing || !validateRecipientStep()) {
        return;
    }

    state.pixKey = elements.pixKey.value.trim();
    state.pixKeyType = elements.pixKeyType.value;
    state.amount = parseAmount(elements.pixAmount.value);

    prepareConfirmation();
    showStep(2);
}

/* =========================================================
   NAVEGAÇÃO
========================================================= */

function updateStepsIndicator(stepNumber) {
    document.querySelectorAll(".steps .step").forEach((step, index) => {
        const number = index + 1;

        step.classList.remove("active", "completed");

        if (number < stepNumber) {
            step.classList.add("completed");
        }

        if (number === stepNumber) {
            step.classList.add("active");
        }
    });

    const indicator = document.querySelector(".step-indicator");

    if (indicator) {
        indicator.textContent = `Etapa ${stepNumber} de 3`;
    }
}

function showStep(stepNumber) {
    state.currentStep = stepNumber;

    if (elements.recipientStep) {
        elements.recipientStep.hidden = stepNumber !== 1;
    }

    if (elements.confirmationStep) {
        elements.confirmationStep.hidden = stepNumber !== 2;
    }

    if (elements.resultStep) {
        elements.resultStep.hidden = stepNumber !== 3;
    }

    updateStepsIndicator(stepNumber);

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}

function backToRecipient() {
    if (state.processing) return;

    showStep(1);
}

/* =========================================================
   CONFIRMAR PIX
========================================================= */

async function confirmPix() {
    if (state.processing || !state.recipient || !state.account) {
        return;
    }

    state.processing = true;

    const originalText = elements.confirmPix.textContent;

    setButtonLoading(
        elements.confirmPix,
        true,
        "Preparando PIX...",
        originalText
    );

    try {
        const intent = await apiCreatePixIntent();

        if (intent.success === false || !intent.intentId) {
            throw new Error(
                intent.mensagem ||
                intent.message ||
                "Não foi possível iniciar o PIX."
            );
        }

        state.intentId = intent.intentId;

        state.mfaRequired =
            intent.mfaRequired === true ||
            intent.mfa_required === true;

        state.mfaChallengeId =
            intent.mfaChallengeId ||
            intent.mfa_challenge_id ||
            null;

        if (state.mfaRequired) {
            if (!state.mfaChallengeId) {
                throw new Error(
                    "O servidor exige MFA, mas não retornou o identificador do desafio."
                );
            }

            openMfa();
            return;
        }

        await executePix();

    } catch (error) {
        console.error("Erro ao confirmar PIX:", error);

        showError(
            elements.pixAmountError,
            error.message || "Não foi possível confirmar o PIX."
        );
    } finally {
        state.processing = false;

        setButtonLoading(
            elements.confirmPix,
            false,
            "Preparando PIX...",
            originalText
        );
    }
}

/* =========================================================
   VALIDAR MFA
========================================================= */

async function apiAuthenticatePix(code) {
    return apiRequest(CONFIG.endpoints.autenticarPix, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            intentId: state.intentId,
            mfaChallengeId: state.mfaChallengeId,
            codigoMfa: code
        })
    });
}


async function confirmMfa() {
    if (state.processing) return;

    const code = elements.mfaCode?.value.trim() || "";

    if (!code) {
        showError(elements.mfaError, "Informe o código de verificação.");
        elements.mfaCode?.focus();
        return;
    }

    state.processing = true;

    const originalText = elements.confirmMfa.textContent;

    setButtonLoading(
        elements.confirmMfa,
        true,
        "Validando...",
        originalText
    );

    try {
        const response = await apiAuthenticatePix(code);

        if (
            response.success === false ||
            response.status === "FAILED" ||
            response.status === "INVALID"
        ) {
            throw new Error(
                response.mensagem ||
                response.message ||
                "O código MFA é inválido ou expirou."
            );
        }

        closeMfa();

        await executePix();

    } catch (error) {
        console.error("Erro na autenticação MFA:", error);

        showError(
            elements.mfaError,
            error.message || "Não foi possível validar o código."
        );
    } finally {
        state.processing = false;

        setButtonLoading(
            elements.confirmMfa,
            false,
            "Validando...",
            originalText
        );
    }
}

/* =========================================================
   EFETIVAR PIX
========================================================= */

async function apiExecutePix() {
    return apiRequest(CONFIG.endpoints.executarPix, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            intentId: state.intentId
        })
    });
}


async function executePix() {
    const result = await apiExecutePix();

    if (
        result.success === false ||
        result.status !== "COMPLETED" ||
        !result.transactionId
    ) {
        throw new Error(
            result.mensagem ||
            result.message ||
            "O servidor não confirmou a conclusão do PIX."
        );
    }

    state.transactionId = result.transactionId;
    state.transactionDate =
        result.transactionDate || result.dataHora || "";

    state.transactionStatus = result.status;

    showResult(result);
    showStep(3);
}

/* =========================================================
   MODAL MFA
========================================================= */

function openMfa() {
    if (!elements.mfaModal) {
        throw new Error("O modal de MFA não foi encontrado no HTML.");
    }

    clearErrors();

    elements.mfaCode.value = "";
    elements.mfaModal.hidden = false;
    elements.mfaCode.focus();
}

function closeMfa() {
    if (!elements.mfaModal) return;

    elements.mfaModal.hidden = true;
    elements.mfaCode.value = "";

    if (elements.mfaError) {
        elements.mfaError.textContent = "";
    }
}

/* =========================================================
   RESULTADO E COMPROVANTE
========================================================= */

function showResult(result) {
    const status = result.status || state.transactionStatus;

    elements.resultStatus.textContent = "Concluído";
    elements.resultTitle.textContent = "PIX enviado com sucesso";
    elements.resultDescription.textContent =
        "A transferência foi confirmada pelo servidor.";

    elements.resultAmount.textContent =
        formatCurrency(state.amount);

    elements.transactionId.textContent =
        state.transactionId;

    elements.resultRecipient.textContent =
        state.recipient?.name || "Não informado";

    elements.resultDate.textContent =
        state.transactionDate || "Não informado";

    if (elements.resultIcon) {
        elements.resultIcon.classList.remove("processing");
    }

    renderReceipt({
        ...result,
        status
    });
}

function renderReceipt(result) {
    if (receiptElements.status) {
        receiptElements.status.textContent =
            result.status === "COMPLETED"
                ? "Concluído"
                : result.status || "Não informado";
    }

    if (receiptElements.amount) {
        receiptElements.amount.textContent =
            formatCurrency(state.amount);
    }

    if (receiptElements.recipient) {
        receiptElements.recipient.textContent =
            state.recipient?.name || "Não informado";
    }

    if (receiptElements.institution) {
        receiptElements.institution.textContent =
            state.recipient?.institution || "Não informada";
    }

    if (receiptElements.pixKey) {
        receiptElements.pixKey.textContent =
            state.pixKey || "Não informado";
    }

    if (receiptElements.transactionId) {
        receiptElements.transactionId.textContent =
            state.transactionId || "Não informado";
    }

    if (receiptElements.date) {
        receiptElements.date.textContent =
            state.transactionDate || "Não informado";
    }
}

/* =========================================================
   COMPROVANTE
========================================================= */

function openReceipt() {
    if (elements.receiptModal) {
        elements.receiptModal.hidden = false;
    }
}

function closeReceipt() {
    if (elements.receiptModal) {
        elements.receiptModal.hidden = true;
    }
}

/* =========================================================
   CAMPOS
========================================================= */

function setupAmountInput() {
    if (!elements.pixAmount) return;

    elements.pixAmount.addEventListener("input", () => {
        elements.pixAmount.value =
            elements.pixAmount.value.replace(/[^0-9.,]/g, "");

        showError(elements.pixAmountError, "");
    });
}

function setupPixKeyInput() {
    if (!elements.pixKey) return;

    elements.pixKey.addEventListener("input", () => {

        state.recipient = null;
        state.intentId = null;
        state.mfaChallengeId = null;

        if (elements.recipientCard) {
            elements.recipientCard.hidden = true;
        }

        showError(elements.pixKeyError, "");
    });
}

function setupKeyboardEvents() {
    elements.pixKey?.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();
            consultPixKey();
        }
    });

    elements.pixAmount?.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();
            continueToConfirmation();
        }
    });

    elements.mfaCode?.addEventListener("keydown", event => {
        if (event.key === "Enter") {
            event.preventDefault();
            confirmMfa();
        }
    });
}

/* =========================================================
   EVENTOS DOS MODAIS
========================================================= */

function setupModalEvents() {
    elements.closeMfa?.addEventListener("click", closeMfa);

    elements.mfaModal?.addEventListener("click", event => {
        if (event.target === elements.mfaModal) {
            closeMfa();
        }
    });

    elements.receiptButton?.addEventListener("click", openReceipt);
    elements.closeReceipt?.addEventListener("click", closeReceipt);
    elements.closeReceiptButton?.addEventListener("click", closeReceipt);

    elements.receiptModal?.addEventListener("click", event => {
        if (event.target === elements.receiptModal) {
            closeReceipt();
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;

        if (elements.mfaModal && !elements.mfaModal.hidden) {
            closeMfa();
        }

        if (elements.receiptModal && !elements.receiptModal.hidden) {
            closeReceipt();
        }
    });
}

/* =========================================================
   EVENTOS PRINCIPAIS
========================================================= */

function setupEvents() {
    elements.consultPixKey?.addEventListener("click", consultPixKey);

    elements.continuePix?.addEventListener(
        "click",
        continueToConfirmation
    );

    elements.backToRecipient?.addEventListener(
        "click",
        backToRecipient
    );

    elements.confirmPix?.addEventListener("click", confirmPix);

    elements.confirmMfa?.addEventListener("click", confirmMfa);

    setupModalEvents();
    setupAmountInput();
    setupPixKeyInput();
    setupKeyboardEvents();
}

/* =========================================================
   INICIALIZAÇÃO
========================================================= */

async function initializePixPage() {
    setupEvents();
    showStep(1);

    if (elements.continuePix) {
        elements.continuePix.disabled = true;
    }

    if (elements.confirmPix) {
        elements.confirmPix.disabled = true;
    }

    try {
        const response = await apiGetAccount();


        if (response.success === false || !response.account) {
            throw new Error("O servidor não retornou a conta de origem.");
        }

        state.account = response.account;
        renderAccount(state.account);

    } catch (error) {
        console.error("Erro ao carregar conta:", error);

        showError(
            elements.pixAmountError,
            error.message || "Não foi possível carregar a conta."
        );
    } finally {
        if (elements.continuePix) {
            elements.continuePix.disabled = !state.account;
        }

        if (elements.confirmPix) {
            elements.confirmPix.disabled = !state.account;
        }
    }
}

/* =========================================================
   INICIAR
========================================================= */

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializePixPage);
} else {
    initializePixPage();
}

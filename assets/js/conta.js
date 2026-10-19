"use strict";

(() => {

    /* =====================================================
       CONFIGURAÇÃO
    ===================================================== */

    const CONFIG = {
        itensPorPagina: 4,

        apiBaseUrl: "/api",

        rotas: {
            perfil: "perfil.html",
            notificacoes: "notificacoes.html"
        }
    };


    /* =====================================================
       ESTADO DA APLICAÇÃO
    ===================================================== */

    const state = {
        conta: null,
        transacoes: [],
        transacoesFiltradas: [],
        paginaAtual: 1,
        transacaoAtual: null,
        carregando: false
    };


    /* =====================================================
       ELEMENTOS DO HTML
    ===================================================== */

    const elements = {
        saldoDisponivel: document.querySelector(
            ".balance-card.available .balance-value"
        ),

        saldoBloqueado: document.querySelector(
            ".balance-card.blocked .balance-value"
        ),

        saldoTotal: document.querySelector(
            ".balance-card.total .balance-value"
        ),

        contaIdentificacao: document.querySelector(
            ".account-data-item:nth-child(1) strong"
        ),

        agencia: document.querySelector(
            ".account-data-item:nth-child(2) strong"
        ),

        numeroConta: document.querySelector(
            ".account-data-item:nth-child(3) strong"
        ),

        tipoConta: document.querySelector(
            ".account-data-item:nth-child(4) strong"
        ),

        filtroForm: document.getElementById(
            "statementFilterForm"
        ),

        dataInicio: document.getElementById(
            "dataInicio"
        ),

        dataFim: document.getElementById(
            "dataFim"
        ),

        tipoMovimentacao: document.getElementById(
            "tipoMovimentacao"
        ),

        limparFiltros: document.getElementById(
            "clearFilters"
        ),

        statementSection: document.querySelector(
            ".statement-section"
        ),

        statementCard: document.querySelector(
            ".statement-card"
        ),

        statementFooter: document.querySelector(
            ".statement-footer"
        ),

        statementSummary: document.querySelector(
            ".statement-summary"
        ),

        transactionModal: document.getElementById(
            "transactionModal"
        ),

        receiptModal: document.getElementById(
            "receiptModal"
        ),

        closeTransactionModal: document.getElementById(
            "closeTransactionModal"
        ),

        closeTransaction: document.getElementById(
            "closeTransaction"
        ),

        receiptButton: document.getElementById(
            "receiptButton"
        ),

        closeReceiptModal: document.getElementById(
            "closeReceiptModal"
        ),

        closeReceipt: document.getElementById(
            "closeReceipt"
        ),

        printReceipt: document.getElementById(
            "printReceipt"
        ),

        transactionTitle: document.getElementById(
            "transactionModalTitle"
        ),

        transactionValue: document.querySelector(
            ".transaction-detail-value"
        ),

        transactionDetails: document.querySelector(
            ".transaction-details"
        ),

        receiptTitle: document.getElementById(
            "receiptTitle"
        ),

        receiptValue: document.querySelector(
            ".receipt-main-value"
        ),

        receiptDescription: document.querySelector(
            ".receipt-description"
        ),

        receiptBody: document.querySelector(
            ".receipt-body"
        ),

        notificationButton: document.querySelector(
            ".notification-button"
        ),

        profileButton: document.querySelector(
            ".profile-button"
        )
    };


    /* =====================================================
       UTILITÁRIOS
    ===================================================== */

    function formatMoney(value) {
        return new Intl.NumberFormat("pt-BR", {
            style: "currency",
            currency: "BRL"
        }).format(value);
    }


    function formatDate(dateString) {
        if (!dateString) {
            return "--";
        }

        const parts = dateString.split("-");

        if (parts.length !== 3) {
            return dateString;
        }

        return `${parts[2]}/${parts[1]}/${parts[0]}`;
    }


    function getMonth(dateString) {
        const months = [
            "JAN", "FEV", "MAR", "ABR",
            "MAI", "JUN", "JUL", "AGO",
            "SET", "OUT", "NOV", "DEZ"
        ];

        if (!dateString) {
            return "";
        }

        const month = Number(dateString.split("-")[1]);

        return months[month - 1] || "";
    }


    function escapeHtml(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }


    function formatSignedMoney(transaction) {
        const sinal =
            transaction.natureza === "CREDITO" ? "+" : "-";

        return `${sinal} ${formatMoney(transaction.valor)}`;
    }


    function normalizeText(value) {
        return String(value || "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase();
    }


    function validarTexto(value, campo) {
        if (
            typeof value !== "string" ||
            !value.trim()
        ) {
            throw new Error(`${campo} ausente ou inválido.`);
        }

        return value.trim();
    }


    async function requisicaoGET(endpoint) {
        let response;

        try {
            response = await fetch(
                `${CONFIG.apiBaseUrl}${endpoint}`,
                {
                    method: "GET",

                    headers: {
                        "Accept": "application/json"
                    },

                    credentials: "same-origin",
                    cache: "no-store"
                }
            );
        } catch {
            throw new Error(
                "Não foi possível conectar ao servidor."
            );
        }

        if (!response.ok) {
            throw new Error(
                `Falha na API: HTTP ${response.status}`
            );
        }

        try {
            return await response.json();
        } catch {
            throw new Error(
                "O servidor retornou uma resposta JSON inválida."
            );
        }
    }


    /* =====================================================
       CONSULTA AO BACKEND REAL
    ===================================================== */

    async function carregarConta() {
        const data = await requisicaoGET("/conta");

        if (
            !data ||
            typeof data !== "object" ||
            Array.isArray(data)
        ) {
            throw new Error("Resposta da conta inválida.");
        }

        const conta = data.conta || data;

        const saldoDisponivel = Number(
            conta.saldoDisponivel
        );

        const saldoBloqueado = Number(
            conta.saldoBloqueado
        );

        if (
            conta.saldoDisponivel === null ||
            conta.saldoDisponivel === undefined ||
            conta.saldoDisponivel === "" ||
            !Number.isFinite(saldoDisponivel)
        ) {
            throw new Error("Saldo disponível inválido.");
        }

        if (
            conta.saldoBloqueado === null ||
            conta.saldoBloqueado === undefined ||
            conta.saldoBloqueado === "" ||
            !Number.isFinite(saldoBloqueado)
        ) {
            throw new Error("Saldo bloqueado inválido.");
        }

        if (saldoDisponivel < 0 || saldoBloqueado < 0) {
            throw new Error("Os saldos recebidos são inválidos.");
        }

        return {
            id: validarTexto(conta.id, "Identificação da conta"),
            agencia: validarTexto(conta.agencia, "Agência"),
            numero: validarTexto(conta.numero, "Número da conta"),
            tipo: validarTexto(conta.tipo, "Tipo da conta"),
            saldoDisponivel,
            saldoBloqueado
        };
    }


    async function carregarExtrato() {
        const data = await requisicaoGET("/conta/extrato");

        const transacoes = Array.isArray(data)
            ? data
            : data?.transacoes;

        if (!Array.isArray(transacoes)) {
            throw new Error(
                "A resposta do extrato não contém uma lista de transações."
            );
        }

        return transacoes.map(validarTransacao);
    }


    function validarTransacao(transaction) {
        if (
            !transaction ||
            typeof transaction !== "object" ||
            Array.isArray(transaction)
        ) {
            throw new Error("Transação inválida.");
        }

        if (
            transaction.natureza !== "CREDITO" &&
            transaction.natureza !== "DEBITO"
        ) {
            throw new Error(
                "Natureza da transação inválida."
            );
        }

        const valor = Number(transaction.valor);
        const saldoApos = Number(transaction.saldoApos);

        if (
            transaction.valor === null ||
            transaction.valor === undefined ||
            transaction.valor === "" ||
            !Number.isFinite(valor) ||
            valor < 0
        ) {
            throw new Error(
                "Valor de transação inválido."
            );
        }

        if (
            transaction.saldoApos === null ||
            transaction.saldoApos === undefined ||
            transaction.saldoApos === "" ||
            !Number.isFinite(saldoApos)
        ) {
            throw new Error(
                "Saldo após a transação inválido."
            );
        }

        const data = validarTexto(
            transaction.data,
            "Data da transação"
        );

        if (!/^\d{4}-\d{2}-\d{2}$/.test(data)) {
            throw new Error(
                "A data da transação deve estar no formato AAAA-MM-DD."
            );
        }

        return {
            id: validarTexto(
                transaction.id,
                "Identificação da transação"
            ),

            data,

            hora:
                typeof transaction.hora === "string"
                    ? transaction.hora
                    : "",

            descricao: validarTexto(
                transaction.descricao,
                "Descrição da transação"
            ),

            origem:
                typeof transaction.origem === "string"
                    ? transaction.origem
                    : "",

            tipo: validarTexto(
                transaction.tipo,
                "Tipo da transação"
            ),

            natureza: transaction.natureza,
            valor,
            saldoApos
        };
    }


    /* =====================================================
       ATUALIZAÇÃO DOS DADOS DA CONTA
    ===================================================== */

    function atualizarDadosConta(conta) {
        if (elements.saldoDisponivel) {
            elements.saldoDisponivel.textContent =
                formatMoney(conta.saldoDisponivel);
        }

        if (elements.saldoBloqueado) {
            elements.saldoBloqueado.textContent =
                formatMoney(conta.saldoBloqueado);
        }

        if (elements.saldoTotal) {
            elements.saldoTotal.textContent =
                formatMoney(
                    conta.saldoDisponivel +
                    conta.saldoBloqueado
                );
        }

        if (elements.contaIdentificacao) {
            elements.contaIdentificacao.textContent =
                conta.id;
        }

        if (elements.agencia) {
            elements.agencia.textContent =
                conta.agencia;
        }

        if (elements.numeroConta) {
            elements.numeroConta.textContent =
                conta.numero;
        }

        if (elements.tipoConta) {
            elements.tipoConta.textContent =
                conta.tipo;
        }
    }


    /* =====================================================
       FILTRAGEM DAS TRANSAÇÕES
    ===================================================== */

    function filtrarTransacoes() {
        const inicio = elements.dataInicio?.value || "";
        const fim = elements.dataFim?.value || "";

        const tipo = elements.tipoMovimentacao?.value || "TODOS";

        if (inicio && fim && inicio > fim) {
            alert(
                "A data inicial não pode ser posterior à data final."
            );
            return;
        }

        state.transacoesFiltradas =
            state.transacoes.filter(transaction => {
                if (inicio && transaction.data < inicio) {
                    return false;
                }

                if (fim && transaction.data > fim) {
                    return false;
                }

                if (
                    tipo !== "TODOS" &&
                    transaction.natureza !== tipo
                ) {
                    return false;
                }

                return true;
            });

        state.paginaAtual = 1;

        renderExtrato();
    }


    /* =====================================================
       CABEÇALHO DO EXTRATO
    ===================================================== */

    function garantirCabecalhoExtrato() {
        if (!elements.statementCard) {
            return;
        }

        let header = elements.statementCard.querySelector(
            ".statement-table-header"
        );

        if (!header) {
            header = document.createElement("div");

            header.className = "statement-table-header";

            header.innerHTML = `
                <span>Data</span>
                <span>Descrição</span>
                <span>Tipo</span>
                <span>Valor</span>
                <span>Saldo após</span>
                <span>Ações</span>
            `;

            elements.statementCard.prepend(header);
        }
    }


    /* =====================================================
       RENDERIZAÇÃO DO EXTRATO
    ===================================================== */

    function renderExtrato() {
        if (!elements.statementCard) {
            console.error(
                "Elemento .statement-card não encontrado no HTML."
            );
            return;
        }

        garantirCabecalhoExtrato();

        const total = state.transacoesFiltradas.length;

        const totalPaginas = Math.max(
            1,
            Math.ceil(total / CONFIG.itensPorPagina)
        );

        state.paginaAtual = Math.min(
            Math.max(1, state.paginaAtual),
            totalPaginas
        );

        const inicio =
            (state.paginaAtual - 1) *
            CONFIG.itensPorPagina;

        const pagina = state.transacoesFiltradas.slice(
            inicio,
            inicio + CONFIG.itensPorPagina
        );

        elements.statementCard
            .querySelectorAll(
                ".statement-row, .statement-empty"
            )
            .forEach(element => element.remove());

        if (pagina.length === 0) {
            const vazio = document.createElement("div");

            vazio.className = "statement-empty";
            vazio.style.padding = "30px";
            vazio.style.textAlign = "center";

            vazio.textContent =
                "Nenhuma movimentação encontrada para os filtros selecionados.";

            elements.statementCard.appendChild(vazio);
        } else {
            const fragment = document.createDocumentFragment();

            pagina.forEach(transaction => {
                const template = document.createElement("template");

                template.innerHTML =
                    createTransactionHTML(transaction).trim();

                if (template.content.firstElementChild) {
                    fragment.appendChild(
                        template.content.firstElementChild
                    );
                }
            });

            elements.statementCard.appendChild(fragment);
        }

        renderResumo();
        renderPaginacao();
    }


    /* =====================================================
       HTML DE UMA TRANSAÇÃO
    ===================================================== */

    function createTransactionHTML(transaction) {
        const credito = transaction.natureza === "CREDITO";

        const sinal = credito ? "+" : "-";
        const classe = credito ? "positive" : "negative";

        const tipoNormalizado = normalizeText(transaction.tipo)
            .replace(/[^a-z0-9]/g, "");

        const tipoClasse = tipoNormalizado === "pix"
            ? "pix"
            : tipoNormalizado === "pagamento"
                ? "payment"
                : tipoNormalizado === "transferencia"
                    ? "transfer"
                    : tipoNormalizado === "cartao"
                        ? "card"
                        : "";

        return `
            <article class="statement-row">

                <div class="statement-date">
                    <strong>
                        ${escapeHtml(transaction.data.split("-")[2])}
                    </strong>

                    <span>
                        ${escapeHtml(getMonth(transaction.data))}
                    </span>
                </div>

                <div class="transaction-description">
                    <strong>
                        ${escapeHtml(transaction.descricao)}
                    </strong>

                    <span>
                        ${escapeHtml(transaction.origem)}
                        ·
                        ${escapeHtml(transaction.id)}
                    </span>
                </div>

                <div>
                    <span class="transaction-type ${tipoClasse}">
                        ${escapeHtml(transaction.tipo)}
                    </span>

                    <span class="transaction-nature">
                        ${credito ? "Entrada" : "Saída"}
                    </span>
                </div>

                <div class="transaction-amount ${classe}">
                    ${sinal} ${formatMoney(transaction.valor)}
                </div>

                <div class="after-balance">
                    ${formatMoney(transaction.saldoApos)}
                </div>

                <button
                    type="button"
                    class="transaction-action"
                    data-transaction="${escapeHtml(transaction.id)}"
                >
                    Detalhes
                </button>

            </article>
        `;
    }


    /* =====================================================
       RESUMO DOS FILTROS
    ===================================================== */

    function renderResumo() {
        if (!elements.statementSummary) {
            return;
        }

        let entradas = 0;
        let saidas = 0;

        state.transacoesFiltradas.forEach(transaction => {
            if (transaction.natureza === "CREDITO") {
                entradas += transaction.valor;
            } else {
                saidas += transaction.valor;
            }
        });

        const inicio = elements.dataInicio?.value || "";
        const fim = elements.dataFim?.value || "";

        const valores =
            elements.statementSummary.querySelectorAll(
                ".statement-summary-item strong"
            );

        if (valores[0]) {
            valores[0].textContent =
                `+ ${formatMoney(entradas)}`;
        }

        if (valores[1]) {
            valores[1].textContent =
                `- ${formatMoney(saidas)}`;
        }

        if (valores[2]) {
            valores[2].textContent =
                `${inicio ? formatDate(inicio) : "--"} — ${
                    fim ? formatDate(fim) : "--"
                }`;
        }
    }


    /* =====================================================
       PAGINAÇÃO
    ===================================================== */

    function renderPaginacao() {
        if (!elements.statementFooter) {
            return;
        }

        const total = state.transacoesFiltradas.length;

        const totalPaginas = Math.max(
            1,
            Math.ceil(total / CONFIG.itensPorPagina)
        );

        const paginaAtual = state.paginaAtual;

        const texto = elements.statementFooter.querySelector(
            ":scope > span"
        );

        if (texto) {
            const inicio = total === 0
                ? 0
                : (paginaAtual - 1) *
                    CONFIG.itensPorPagina + 1;

            const fim = Math.min(
                paginaAtual * CONFIG.itensPorPagina,
                total
            );

            texto.textContent = total === 0
                ? "Nenhuma movimentação encontrada"
                : `Exibindo ${inicio}–${fim} de ${total} movimentações`;
        }

        let pagination = elements.statementFooter.querySelector(
            ".pagination"
        );

        if (!pagination) {
            pagination = document.createElement("div");
            pagination.className = "pagination";
            elements.statementFooter.appendChild(pagination);
        }

        pagination.replaceChildren();

        for (let page = 1; page <= totalPaginas; page++) {
            const button = document.createElement("button");

            button.type = "button";
            button.className = "pagination-button";
            button.textContent = String(page);

            if (page === paginaAtual) {
                button.classList.add("active");
                button.setAttribute("aria-current", "page");
            }

            button.addEventListener("click", () => {
                state.paginaAtual = page;
                renderExtrato();
            });

            pagination.appendChild(button);
        }

        if (totalPaginas > 1) {
            const next = document.createElement("button");

            next.type = "button";
            next.className = "pagination-next";
            next.textContent = "Próxima →";
            next.disabled = paginaAtual >= totalPaginas;

            next.addEventListener("click", () => {
                if (state.paginaAtual < totalPaginas) {
                    state.paginaAtual++;
                    renderExtrato();
                }
            });

            pagination.appendChild(next);
        }
    }


    /* =====================================================
       DETALHES DA TRANSAÇÃO
    ===================================================== */

    function bindTransactionButtons() {
        if (!elements.statementCard) {
            return;
        }

        elements.statementCard.addEventListener(
            "click",
            event => {
                const button = event.target.closest(
                    ".transaction-action"
                );

                if (
                    !button ||
                    !elements.statementCard.contains(button)
                ) {
                    return;
                }

                const id = button.dataset.transaction;

                const transaction = state.transacoes.find(
                    item => item.id === id
                );

                if (!transaction) {
                    return;
                }

                state.transacaoAtual = transaction;

                openTransactionModal(transaction);
            }
        );
    }


    function openTransactionModal(transaction) {
        if (!elements.transactionModal) {
            return;
        }

        const credito = transaction.natureza === "CREDITO";

        if (elements.transactionTitle) {
            elements.transactionTitle.textContent =
                transaction.descricao;
        }

        if (elements.transactionValue) {
            elements.transactionValue.textContent =
                formatSignedMoney(transaction);

            elements.transactionValue.classList.remove(
                "positive",
                "negative"
            );

            elements.transactionValue.classList.add(
                credito ? "positive" : "negative"
            );
        }

        if (elements.transactionDetails) {
            const detalhes = [
                ["Identificação", transaction.id],
                ["Data", formatDate(transaction.data)],
                ["Horário", transaction.hora],
                ["Tipo", transaction.tipo],
                ["Natureza", credito ? "Crédito" : "Débito"],
                ["Origem", transaction.origem],
                ["Saldo após transação", formatMoney(transaction.saldoApos)]
            ];

            elements.transactionDetails.replaceChildren();

            detalhes.forEach(([label, value]) => {
                const row = document.createElement("div");
                row.className = "detail-row";

                const span = document.createElement("span");
                span.textContent = label;

                const strong = document.createElement("strong");
                strong.textContent = value;

                if (label === "Natureza") {
                    strong.classList.add(
                        credito ? "positive" : "negative"
                    );
                }

                row.append(span, strong);
                elements.transactionDetails.appendChild(row);
            });
        }

        elements.transactionModal.hidden = false;
        document.body.style.overflow = "hidden";

        elements.closeTransactionModal?.focus();
    }


    function closeTransactionModal() {
        if (elements.transactionModal) {
            elements.transactionModal.hidden = true;
        }

        restaurarScrollSeModaisFechados();
    }


    /* =====================================================
       COMPROVANTE
    ===================================================== */

    function openReceiptModal(transaction) {
        if (!transaction || !elements.receiptModal) {
            return;
        }

        const credito = transaction.natureza === "CREDITO";

        if (elements.receiptTitle) {
            elements.receiptTitle.textContent =
                transaction.descricao;
        }

        if (elements.receiptBody) {
            elements.receiptBody.replaceChildren();

            const valor = document.createElement("div");
            valor.className = "receipt-main-value";
            valor.textContent = formatSignedMoney(transaction);
            valor.classList.add(credito ? "positive" : "negative");

            const descricao = document.createElement("p");
            descricao.className = "receipt-description";
            descricao.textContent = transaction.descricao;

            const divider = document.createElement("div");
            divider.className = "receipt-divider";

            elements.receiptBody.append(valor, descricao, divider);

            const detalhes = [
                ["Data", `${formatDate(transaction.data)} às ${transaction.hora}`],
                ["Tipo", transaction.tipo],
                ["Natureza", credito ? "Crédito" : "Débito"],
                ["Origem", transaction.origem],
                ["ID da transação", transaction.id],
                ["Agência", state.conta.agencia],
                ["Conta", state.conta.numero],
                ["Saldo após transação", formatMoney(transaction.saldoApos)]
            ];

            detalhes.forEach(([label, value]) => {
                const row = document.createElement("div");
                row.className = "receipt-row";

                const span = document.createElement("span");
                span.textContent = label;

                const strong = document.createElement("strong");
                strong.textContent = value;

                row.append(span, strong);
                elements.receiptBody.appendChild(row);
            });
        }

        elements.receiptModal.hidden = false;
        document.body.style.overflow = "hidden";

        elements.closeReceiptModal?.focus();
    }


    function closeReceiptModal() {
        if (elements.receiptModal) {
            elements.receiptModal.hidden = true;
        }

        restaurarScrollSeModaisFechados();
    }


    function restaurarScrollSeModaisFechados() {
        const transacaoAberta =
            elements.transactionModal &&
            !elements.transactionModal.hidden;

        const comprovanteAberto =
            elements.receiptModal &&
            !elements.receiptModal.hidden;

        document.body.style.overflow =
            transacaoAberta || comprovanteAberto
                ? "hidden"
                : "";
    }


    /* =====================================================
       IMPRESSÃO DO COMPROVANTE
    ===================================================== */

    function printReceipt() {
        const transaction = state.transacaoAtual;

        if (!transaction || !state.conta) {
            alert(
                "Selecione uma transação antes de imprimir."
            );
            return;
        }

        const janela = window.open(
            "",
            "_blank",
            "width=700,height=800"
        );

        if (!janela) {
            alert(
                "Permita pop-ups para imprimir o comprovante."
            );
            return;
        }

        const credito = transaction.natureza === "CREDITO";

        const titulo = escapeHtml(transaction.descricao);
        const id = escapeHtml(transaction.id);
        const tipo = escapeHtml(transaction.tipo);
        const origem = escapeHtml(transaction.origem);
        const data = escapeHtml(formatDate(transaction.data));
        const hora = escapeHtml(transaction.hora);

        const conta = escapeHtml(
            `${state.conta.agencia} · ${state.conta.numero}`
        );

        const saldo = escapeHtml(formatMoney(transaction.saldoApos));
        const valor = escapeHtml(formatSignedMoney(transaction));

        janela.document.open();

        janela.document.write(`
            <!DOCTYPE html>
            <html lang="pt-BR">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Comprovante ${id}</title>

                <style>
                    * { box-sizing: border-box; }

                    body {
                        margin: 0;
                        padding: 30px;
                        font-family: Arial, sans-serif;
                        color: #17212b;
                        background: #f5f7fa;
                    }

                    .receipt {
                        max-width: 650px;
                        margin: 0 auto;
                        padding: 30px;
                        background: #fff;
                        border: 1px solid #ddd;
                        border-radius: 12px;
                    }

                    h1 {
                        color: #062b5c;
                        margin-top: 0;
                    }

                    .value {
                        margin: 25px 0;
                        font-size: 30px;
                        font-weight: bold;
                        color: ${credito ? "#16834b" : "#c0392b"};
                    }

                    .row {
                        display: flex;
                        justify-content: space-between;
                        gap: 20px;
                        padding: 12px 0;
                        border-bottom: 1px solid #eee;
                    }

                    .row span { color: #666; }

                    .row strong {
                        text-align: right;
                        overflow-wrap: anywhere;
                    }

                    button {
                        margin-top: 25px;
                        padding: 12px 20px;
                        border: 0;
                        border-radius: 8px;
                        background: #0866c2;
                        color: white;
                        cursor: pointer;
                    }

                    @media print {
                        body { padding: 0; background: #fff; }
                        .receipt { border: 0; }
                        button { display: none; }
                    }
                </style>
            </head>

            <body>
                <main class="receipt">
                    <h1>Comprovante bancário</h1>

                    <div class="value">${valor}</div>

                    <div class="row">
                        <span>Descrição</span>
                        <strong>${titulo}</strong>
                    </div>

                    <div class="row">
                        <span>Identificação</span>
                        <strong>${id}</strong>
                    </div>

                    <div class="row">
                        <span>Data</span>
                        <strong>${data}</strong>
                    </div>

                    <div class="row">
                        <span>Horário</span>
                        <strong>${hora}</strong>
                    </div>

                    <div class="row">
                        <span>Tipo</span>
                        <strong>${tipo}</strong>
                    </div>

                    <div class="row">
                        <span>Origem</span>
                        <strong>${origem}</strong>
                    </div>

                    <div class="row">
                        <span>Conta</span>
                        <strong>${conta}</strong>
                    </div>

                    <div class="row">
                        <span>Saldo após</span>
                        <strong>${saldo}</strong>
                    </div>

                    <button type="button" onclick="window.print()">
                        Imprimir comprovante
                    </button>
                </main>
            </body>
            </html>
        `);

        janela.document.close();
    }


    /* =====================================================
       EVENTOS DOS FILTROS
    ===================================================== */

    function bindFiltros() {
        elements.filtroForm?.addEventListener(
            "submit",
            event => {
                event.preventDefault();
                filtrarTransacoes();
            }
        );

        elements.limparFiltros?.addEventListener(
            "click",
            () => {
                if (elements.dataInicio) {
                    elements.dataInicio.value = "";
                }

                if (elements.dataFim) {
                    elements.dataFim.value = "";
                }

                if (elements.tipoMovimentacao) {
                    elements.tipoMovimentacao.value = "TODOS";
                }

                state.paginaAtual = 1;
                state.transacoesFiltradas = [...state.transacoes];

                renderExtrato();
            }
        );
    }


    /* =====================================================
       EVENTOS DOS MODAIS
    ===================================================== */

    function bindModais() {
        elements.closeTransactionModal?.addEventListener(
            "click",
            closeTransactionModal
        );

        elements.closeTransaction?.addEventListener(
            "click",
            closeTransactionModal
        );

        elements.receiptButton?.addEventListener(
            "click",
            () => {
                if (!state.transacaoAtual) {
                    return;
                }

                closeTransactionModal();
                openReceiptModal(state.transacaoAtual);
            }
        );

        elements.closeReceiptModal?.addEventListener(
            "click",
            closeReceiptModal
        );

        elements.closeReceipt?.addEventListener(
            "click",
            closeReceiptModal
        );

        elements.printReceipt?.addEventListener(
            "click",
            printReceipt
        );

        [
            elements.transactionModal,
            elements.receiptModal
        ].forEach(modal => {
            if (!modal) {
                return;
            }

            modal.addEventListener("click", event => {
                if (event.target !== modal) {
                    return;
                }

                if (modal === elements.transactionModal) {
                    closeTransactionModal();
                }

                if (modal === elements.receiptModal) {
                    closeReceiptModal();
                }
            });
        });

        document.addEventListener("keydown", event => {
            if (event.key !== "Escape") {
                return;
            }

            if (
                elements.receiptModal &&
                !elements.receiptModal.hidden
            ) {
                closeReceiptModal();
                return;
            }

            if (
                elements.transactionModal &&
                !elements.transactionModal.hidden
            ) {
                closeTransactionModal();
            }
        });
    }


    /* =====================================================
       NAVEGAÇÃO
    ===================================================== */

    function bindNotificacoes() {
        elements.notificationButton?.addEventListener(
            "click",
            () => {
                window.location.href =
                    CONFIG.rotas.notificacoes;
            }
        );
    }


    function bindPerfil() {
        elements.profileButton?.addEventListener(
            "click",
            () => {
                window.location.href =
                    CONFIG.rotas.perfil;
            }
        );
    }


    /* =====================================================
       VALIDAÇÃO DO HTML
    ===================================================== */

    function verificarElementos() {
        const obrigatorios = [
            ["Saldo disponível", elements.saldoDisponivel],
            ["Saldo bloqueado", elements.saldoBloqueado],
            ["Saldo total", elements.saldoTotal],
            ["Formulário de filtros", elements.filtroForm],
            ["Lista do extrato", elements.statementCard],
            ["Rodapé do extrato", elements.statementFooter]
        ];

        const ausentes = obrigatorios
            .filter(([, element]) => !element)
            .map(([nome]) => nome);

        if (ausentes.length > 0) {
            console.error(
                "Elementos não encontrados no HTML:",
                ausentes.join(", ")
            );
        }
    }


    /* =====================================================
       ERRO DE CARREGAMENTO
    ===================================================== */

    function mostrarErroCarregamento(mensagem) {
        if (!elements.statementCard) {
            return;
        }

        garantirCabecalhoExtrato();

        elements.statementCard
            .querySelectorAll(
                ".statement-row, .statement-empty"
            )
            .forEach(element => element.remove());

        const aviso = document.createElement("div");

        aviso.className = "statement-empty";
        aviso.setAttribute("role", "alert");
        aviso.style.padding = "30px";
        aviso.style.textAlign = "center";

        aviso.textContent = mensagem;

        elements.statementCard.appendChild(aviso);
    }


    /* =====================================================
       INICIALIZAÇÃO
    ===================================================== */

    async function inicializar() {
        verificarElementos();

        bindFiltros();
        bindModais();
        bindTransactionButtons();
        bindNotificacoes();
        bindPerfil();

        state.carregando = true;

        document.body.classList.add("dashboard-loading");

        try {
            const [conta, transacoes] = await Promise.all([
                carregarConta(),
                carregarExtrato()
            ]);

            state.conta = conta;
            state.transacoes = transacoes;

            atualizarDadosConta(conta);

            state.transacoesFiltradas = [...transacoes];

            renderExtrato();

            console.info("Página da conta carregada.", {
                quantidadeTransacoes: transacoes.length
            });

        } catch (error) {
            console.error(
                "Erro ao carregar os dados da conta:",
                error
            );

            mostrarErroCarregamento(
                "Não foi possível carregar os dados da conta ou o extrato. Tente novamente mais tarde."
            );

        } finally {
            state.carregando = false;

            document.body.classList.remove(
                "dashboard-loading"
            );
        }
    }


    /* =====================================================
       EXECUÇÃO
    ===================================================== */

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            inicializar,
            { once: true }
        );
    } else {
        inicializar();
    }

})();

"use strict";

/* =========================================================
   PERFIL E SEGURANÇA — BACKEND REAL
========================================================= */

const CONFIG = {
    apiBaseUrl: "/api",
    endpoints: {
        perfil: "/perfil",
        alterarSenha: "/perfil/senha"
    },
    credentials: "include"
};

let estado = {
    perfil: null,
    seguranca: null,
    dispositivos: [],
    historico: []
};

let mfaModalPromise = null;

/* =========================================================
   INICIALIZAÇÃO
========================================================= */

function inicializarPerfil() {
    carregarDados()
        .then(() => {
            renderizarPagina();
            configurarEventos();
        })
        .catch((erro) => {
            console.error("Erro ao inicializar o perfil:", erro);
            mostrarErroInicializacao();
        });
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializarPerfil);
} else {
    inicializarPerfil();
}

/* =========================================================
   CLIENTE HTTP
========================================================= */

async function lerResposta(resposta) {
    const tipo = resposta.headers.get("content-type") || "";

    if (tipo.includes("application/json")) {
        return resposta.json();
    }

    const texto = await resposta.text();

    return texto ? { mensagem: texto } : {};
}

function criarErro(resposta, dados) {
    const erro = new Error(
        dados?.mensagem ||
        dados?.message ||
        `Erro na requisição (${resposta.status}).`
    );

    erro.status = resposta.status;
    erro.dados = dados;

    return erro;
}

function respostaExigeMFA(resposta, dados) {
    return (
        dados?.mfaRequired === true ||
        dados?.mfa_required === true ||
        dados?.code === "MFA_REQUIRED" ||
        dados?.error === "MFA_REQUIRED" ||
        resposta.status === 428
    );
}

async function requisicaoAPI(
    caminho,
    opcoes = {},
    permitirMFA = true
) {
    const url = `${CONFIG.apiBaseUrl}${caminho}`;

    const executar = async (cabecalhosExtras = {}) => {
        const cabecalhos = {
            Accept: "application/json",
            ...opcoes.headers,
            ...cabecalhosExtras
        };

        return fetch(url, {
            ...opcoes,
            credentials: CONFIG.credentials,
            headers: cabecalhos
        });
    };

    let resposta = await executar();
    let dados = await lerResposta(resposta);

    if (respostaExigeMFA(resposta, dados)) {
        if (!permitirMFA) {
            throw criarErro(resposta, dados);
        }

        const challengeId =
            dados.mfaChallengeId ||
            dados.mfa_challenge_id ||
            dados.challengeId;

        if (!challengeId) {
            throw new Error(
                "O backend exigiu MFA, mas não retornou o identificador do desafio."
            );
        }

        const codigo = await solicitarCodigoMFA();

        if (!codigo) {
            throw new Error("Verificação MFA cancelada.");
        }

        resposta = await executar({
            "X-MFA-Code": codigo,
            "X-MFA-Challenge-Id": challengeId
        });

        dados = await lerResposta(resposta);

        if (respostaExigeMFA(resposta, dados)) {
            throw new Error(
                dados.mensagem ||
                "O código MFA é inválido ou expirou. Tente novamente."
            );
        }
    }

    if (!resposta.ok) {
        throw criarErro(resposta, dados);
    }

    return dados;
}

/* =========================================================
   MODAL MFA
========================================================= */

function obterModalMFA() {
    let modal = document.getElementById("mfaModal");

    if (modal) {
        return modal;
    }

    modal = document.createElement("section");
    modal.id = "mfaModal";
    modal.className = "modal";
    modal.hidden = true;
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-labelledby", "mfaTitle");

    modal.innerHTML = `
        <div class="modal-content">
            <button
                type="button"
                id="closeMfaModal"
                aria-label="Fechar"
            >×</button>

            <h2 id="mfaTitle">Verificação de segurança</h2>

            <p>
                Informe o código de autenticação multifator
                para continuar.
            </p>

            <form id="mfaForm">
                <label for="mfaCode">Código de verificação</label>

                <input
                    type="text"
                    id="mfaCode"
                    name="mfaCode"
                    inputmode="numeric"
                    autocomplete="one-time-code"
                    maxlength="12"
                    required
                >

                <div
                    id="mfaMessage"
                    class="form-message"
                    role="alert"
                    aria-live="polite"
                ></div>

                <div class="modal-actions">
                    <button type="button" id="cancelMfaButton">
                        Cancelar
                    </button>

                    <button type="submit" id="verifyMfaButton">
                        Verificar código
                    </button>
                </div>
            </form>
        </div>
    `;

    document.body.appendChild(modal);

    return modal;
}

function solicitarCodigoMFA() {
    if (mfaModalPromise) {
        return mfaModalPromise;
    }

    mfaModalPromise = new Promise((resolve) => {
        const modal = obterModalMFA();
        const formulario = modal.querySelector("#mfaForm");
        const campo = modal.querySelector("#mfaCode");
        const mensagem = modal.querySelector("#mfaMessage");
        const botaoVerificar =
            modal.querySelector("#verifyMfaButton");

        let finalizado = false;

        function limparEventos() {
            formulario.removeEventListener("submit", enviar);
            modal.removeEventListener("click", clicarFora);
            modal.removeEventListener("keydown", tecla);

            modal.querySelector("#cancelMfaButton")
                ?.removeEventListener("click", cancelar);

            modal.querySelector("#closeMfaModal")
                ?.removeEventListener("click", cancelar);
        }

        function finalizar(valor) {
            if (finalizado) {
                return;
            }

            finalizado = true;

            limparEventos();
            modal.hidden = true;
            formulario.reset();

            mensagem.textContent = "";
            mensagem.className = "form-message";

            botaoVerificar.disabled = false;
            mfaModalPromise = null;

            resolve(valor);
        }

        function cancelar() {
            finalizar(null);
        }

        function clicarFora(evento) {
            if (evento.target === modal) {
                cancelar();
            }
        }

        function tecla(evento) {
            if (evento.key === "Escape") {
                cancelar();
            }
        }

        function enviar(evento) {
            evento.preventDefault();

            const codigo = campo.value.trim();

            if (!codigo) {
                mensagem.textContent =
                    "Informe o código de verificação.";

                mensagem.className = "form-message error";
                campo.focus();

                return;
            }

            finalizar(codigo);
        }

        formulario.addEventListener("submit", enviar);
        modal.addEventListener("click", clicarFora);
        modal.addEventListener("keydown", tecla);

        modal.querySelector("#cancelMfaButton")
            ?.addEventListener("click", cancelar);

        modal.querySelector("#closeMfaModal")
            ?.addEventListener("click", cancelar);

        modal.hidden = false;
        campo.focus();
    });

    return mfaModalPromise;
}

/* =========================================================
   CARREGAR DADOS DO BACKEND
========================================================= */

async function carregarDados() {
    const dados = await requisicaoAPI(
        CONFIG.endpoints.perfil,
        {
            method: "GET"
        }
    );

    if (!dados || typeof dados !== "object") {
        throw new Error("O backend retornou dados inválidos.");
    }

    estado = {
        perfil: dados.perfil ?? null,
        seguranca: dados.seguranca ?? null,

        dispositivos: Array.isArray(dados.dispositivos)
            ? dados.dispositivos
            : [],

        historico: Array.isArray(dados.historico)
            ? dados.historico
            : []
    };

    if (!estado.perfil) {
        throw new Error(
            "O backend não retornou os dados do perfil."
        );
    }
}

/* =========================================================
   RENDERIZAR PÁGINA
========================================================= */

function renderizarPagina() {
    renderizarPerfil();
    renderizarSeguranca();
    renderizarDispositivos();
    renderizarHistorico();
}

/* =========================================================
   DADOS PESSOAIS
========================================================= */

function renderizarPerfil() {
    const perfil = estado.perfil;

    if (!perfil) {
        return;
    }

    const iniciais = gerarIniciais(perfil.nome);

    atualizarTexto("profileAvatar", iniciais);
    atualizarTexto("topProfileName", perfil.nome);
    atualizarTexto("largeProfileAvatar", iniciais);
    atualizarTexto("profileName", perfil.nome);
    atualizarTexto("profileEmail", perfil.email);
    atualizarTexto("fieldName", perfil.nome);
    atualizarTexto("fieldCpf", perfil.cpf);
    atualizarTexto("fieldEmail", perfil.email);
    atualizarTexto("fieldPhone", perfil.telefone);
}

/* =========================================================
   SEGURANÇA E STATUS DO MFA
========================================================= */

function renderizarSeguranca() {
    const elemento = document.getElementById("mfaStatus");

    if (!elemento || !estado.seguranca) {
        return;
    }

    elemento.classList.remove("active", "inactive");

    if (estado.seguranca.mfaAtivo === true) {
        elemento.textContent = "Ativo";
        elemento.classList.add("active");
    } else if (estado.seguranca.mfaAtivo === false) {
        elemento.textContent = "Inativo";
        elemento.classList.add("inactive");
    } else {
        elemento.textContent = "Indisponível";
    }
}

/* =========================================================
   DISPOSITIVOS
========================================================= */

function renderizarDispositivos() {
    const lista = document.getElementById("devicesList");

    if (!lista) {
        return;
    }

    lista.replaceChildren();

    if (!estado.dispositivos.length) {
        const mensagem = document.createElement("div");
        mensagem.className = "device-item";

        const texto = document.createElement("strong");
        texto.textContent = "Nenhum dispositivo encontrado";

        mensagem.appendChild(texto);
        lista.appendChild(mensagem);

        return;
    }

    estado.dispositivos.forEach((dispositivo) => {
        const item = document.createElement("div");
        item.className = "device-item";

        const informacoes = document.createElement("div");
        informacoes.className = "device-info";

        const nome = document.createElement("strong");
        nome.textContent = dispositivo.nome ?? "Dispositivo";

        const acesso = document.createElement("span");

        acesso.textContent = dispositivo.ultimoAcesso
            ? `Último acesso: ${dispositivo.ultimoAcesso}`
            : "Último acesso indisponível";

        informacoes.append(nome, acesso);
        item.appendChild(informacoes);

        if (dispositivo.atual === true) {
            const atual = document.createElement("span");
            atual.className = "device-current";
            atual.textContent = "Atual";

            item.appendChild(atual);
        }

        lista.appendChild(item);
    });
}

/* =========================================================
   HISTÓRICO DE ACESSO
========================================================= */

function renderizarHistorico() {
    const lista = document.querySelector(".access-list");

    if (!lista) {
        return;
    }

    lista.replaceChildren();

    if (!estado.historico.length) {
        const item = document.createElement("div");
        item.className = "access-item";

        const texto = document.createElement("strong");
        texto.textContent = "Nenhum acesso registrado";

        item.appendChild(texto);
        lista.appendChild(item);

        return;
    }

    estado.historico.forEach((acesso) => {
        const item = document.createElement("div");
        item.className = "access-item";

        const icone = document.createElement("div");
        icone.className = "access-icon success";
        icone.textContent = "✓";

        const informacoes = document.createElement("div");
        informacoes.className = "access-info";

        const titulo = document.createElement("strong");
        titulo.textContent = acesso.titulo ?? "Acesso";

        const dispositivo = document.createElement("span");

        dispositivo.textContent = acesso.origem
            ? `${acesso.dispositivo ?? ""} · ${acesso.origem}`
            : acesso.dispositivo ?? "";

        informacoes.append(titulo, dispositivo);

        const data = document.createElement("div");
        data.className = "access-date";

        const dataTexto = document.createElement("strong");
        dataTexto.textContent = acesso.data ?? "";

        const horaTexto = document.createElement("span");
        horaTexto.textContent = acesso.hora ?? "";

        data.append(dataTexto, horaTexto);
        item.append(icone, informacoes, data);

        lista.appendChild(item);
    });
}

/* =========================================================
   CONFIGURAR EVENTOS
========================================================= */

function configurarEventos() {
    configurarModalSenha();
    configurarPreferenciasSeguranca();
    configurarPerfil();
}

/* =========================================================
   MODAL DE ALTERAÇÃO DE SENHA
========================================================= */

function configurarModalSenha() {
    const abrir = document.getElementById("changePasswordButton");
    const fechar = document.getElementById("closePasswordModal");
    const cancelar = document.getElementById("cancelPasswordButton");
    const modal = document.getElementById("passwordModal");
    const formulario = document.getElementById("passwordForm");

    if (!abrir || !modal || !formulario) {
        return;
    }

    abrir.addEventListener("click", () => {
        limparFormularioSenha();
        modal.hidden = false;

        document.getElementById("currentPassword")?.focus();
    });

    fechar?.addEventListener("click", fecharModalSenha);
    cancelar?.addEventListener("click", fecharModalSenha);

    modal.addEventListener("click", (evento) => {
        if (evento.target === modal) {
            fecharModalSenha();
        }
    });

    modal.addEventListener("keydown", (evento) => {
        if (evento.key === "Escape") {
            fecharModalSenha();
        }
    });

    formulario.addEventListener("submit", alterarSenha);
}

function fecharModalSenha() {
    const modal = document.getElementById("passwordModal");

    if (!modal) {
        return;
    }

    modal.hidden = true;
    limparFormularioSenha();
}

function limparFormularioSenha() {
    document.getElementById("passwordForm")?.reset();

    const mensagem = document.getElementById("passwordMessage");

    if (mensagem) {
        mensagem.textContent = "";
        mensagem.className = "form-message";
    }
}

/* =========================================================
   ALTERAR SENHA
========================================================= */

async function alterarSenha(evento) {
    evento.preventDefault();

    const formulario = evento.currentTarget;

    const campoAtual = document.getElementById("currentPassword");
    const campoNova = document.getElementById("newPassword");
    const campoConfirmacao = document.getElementById("confirmPassword");

    const senhaAtual = campoAtual.value;
    const novaSenha = campoNova.value;
    const confirmacao = campoConfirmacao.value;

    if (!senhaAtual) {
        mostrarMensagemSenha("Informe sua senha atual.", "error");
        campoAtual.focus();
        return;
    }

    if (novaSenha.length < 8) {
        mostrarMensagemSenha(
            "A nova senha deve possuir pelo menos 8 caracteres.",
            "error"
        );

        campoNova.focus();
        return;
    }

    if (novaSenha === senhaAtual) {
        mostrarMensagemSenha(
            "A nova senha deve ser diferente da atual.",
            "error"
        );

        campoNova.focus();
        return;
    }

    if (novaSenha !== confirmacao) {
        mostrarMensagemSenha(
            "A confirmação da nova senha não corresponde.",
            "error"
        );

        campoConfirmacao.focus();
        return;
    }

    const botao = formulario.querySelector('button[type="submit"]');
    const textoOriginal = botao?.textContent || "Alterar senha";

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Processando...";
    }

    try {
        await requisicaoAPI(
            CONFIG.endpoints.alterarSenha,
            {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    senhaAtual,
                    novaSenha
                })
            }
        );

        mostrarMensagemSenha(
            "Senha alterada com sucesso.",
            "success"
        );

        window.setTimeout(fecharModalSenha, 1200);
    } catch (erro) {
        console.error("Erro ao alterar senha:", erro);

        mostrarMensagemSenha(
            erro.message || "Não foi possível alterar a senha.",
            "error"
        );
    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent = textoOriginal;
        }
    }
}

function mostrarMensagemSenha(mensagem, tipo) {
    const elemento = document.getElementById("passwordMessage");

    if (!elemento) {
        return;
    }

    elemento.textContent = mensagem;
    elemento.className = `form-message ${tipo}`;
}

/* =========================================================
   PREFERÊNCIAS DE SEGURANÇA
========================================================= */

function configurarPreferenciasSeguranca() {
    const botao = document.getElementById(
        "securityPreferencesButton"
    );

    if (!botao) {
        return;
    }

    botao.addEventListener("click", () => {
        const ativo = estado.seguranca?.mfaAtivo;

        if (ativo === true) {
            mostrarNotificacaoLocal(
                "A autenticação multifator está ativa."
            );
        } else if (ativo === false) {
            mostrarNotificacaoLocal(
                "A autenticação multifator está inativa."
            );
        } else {
            mostrarNotificacaoLocal(
                "Não foi possível consultar o status da autenticação multifator."
            );
        }
    });
}

/* =========================================================
   BOTÃO DE PERFIL
========================================================= */

function configurarPerfil() {
    const botao = document.querySelector(".profile-button");

    if (!botao) {
        return;
    }

    botao.addEventListener("click", () => {
        if (!estado.perfil) {
            return;
        }

        mostrarNotificacaoLocal(`Perfil: ${estado.perfil.nome}`);
    });
}

/* =========================================================
   UTILITÁRIOS
========================================================= */

function mostrarNotificacaoLocal(mensagem) {
    window.alert(mensagem);
}

function gerarIniciais(nome) {
    if (!nome) {
        return "";
    }

    const palavras = nome
        .trim()
        .split(/\s+/)
        .filter(Boolean);

    if (palavras.length === 1) {
        return palavras[0].substring(0, 2).toUpperCase();
    }

    return (
        palavras[0][0] +
        palavras[palavras.length - 1][0]
    ).toUpperCase();
}

function atualizarTexto(id, valor) {
    const elemento = document.getElementById(id);

    if (elemento) {
        elemento.textContent = valor ?? "";
    }
}

/* =========================================================
   ERRO DE INICIALIZAÇÃO
========================================================= */

function mostrarErroInicializacao() {
    const conteudo = document.querySelector(".profile-content");

    if (!conteudo) {
        return;
    }

    conteudo.querySelector(".profile-load-error")?.remove();

    const aviso = document.createElement("section");
    aviso.className = "security-notice profile-load-error";

    const icone = document.createElement("div");
    icone.className = "security-notice-icon";
    icone.textContent = "!";

    const informacoes = document.createElement("div");

    const titulo = document.createElement("strong");
    titulo.textContent = "Não foi possível carregar os dados";

    const descricao = document.createElement("p");
    descricao.textContent =
        "Ocorreu um erro ao carregar as informações do perfil. " +
        "Verifique sua conexão e tente atualizar a página.";

    informacoes.append(titulo, descricao);
    aviso.append(icone, informacoes);

    conteudo.prepend(aviso);
}

'use strict';


/* =========================================================
   CONFIGURAÇÃO
========================================================= */

const CONFIG = {
    apiBaseUrl: '/api',

    rotas: {
        perfil: 'perfil.html',
        conta: 'conta.html'
    }
};


/* =========================================================
   ELEMENTOS DO DOM
========================================================= */

const elementos = {};


/* =========================================================
   INICIALIZAÇÃO
========================================================= */

document.addEventListener(
    'DOMContentLoaded',
    iniciarDashboard
);

async function iniciarDashboard() {

    mapearElementos();

    configurarEventos();

    mostrarEstadoInicial();

    try {

        const dados = await consultarBackend();

        const dadosNormalizados =
            normalizarDadosDashboard(dados);

        renderizarDashboard(dadosNormalizados);

        removerErroCarregamento();

    } catch (erro) {

        console.error(
            'Erro ao carregar o Dashboard:',
            erro
        );

        mostrarErroCarregamento();

    } finally {

        removerEstadoCarregamento();
    }
}


/* =========================================================
   MAPEAMENTO DOS ELEMENTOS
========================================================= */

function mapearElementos() {

    elementos.nomeUsuario =
        document.querySelector('.page-title h1');

    elementos.nomePerfil =
        document.querySelector('.profile-name');

    elementos.avatar =
        document.querySelector('.profile-avatar');

    elementos.saldo =
        document.querySelector('.balance-value strong');

    elementos.moeda =
        document.querySelector('.balance-value span');

    const camposConta = document.querySelectorAll(
        '.account-details .account-number strong'
    );

    elementos.agencia = camposConta[0] || null;
    elementos.conta = camposConta[1] || null;

    elementos.tipoConta =
        document.querySelector('.account-selector span');

    elementos.listaTransacoes =
        document.querySelector('.transactions-list');

    elementos.contadorAlertas =
        document.querySelector('.alert-count');

    elementos.painelAlertas =
        document.querySelector('.alerts-panel');

    elementos.listaAlertas = null;

    elementos.listaNotificacoes =
        document.querySelector('.notifications-grid');

    elementos.contadorNotificacoes =
        document.querySelector('.notification-badge');

    elementos.conteudo =
        document.querySelector('.dashboard-content');
}


/* =========================================================
   CONSULTA AO BACKEND REAL
========================================================= */

async function consultarBackend() {
    const token = sessionStorage.getItem('bankToken');
    if (!token) {
        window.location.replace('/login.html');
        throw new Error('Sua sessão expirou. Entre novamente.');
    }

    async function getJson(url) {
        const response = await fetch(url, {
            method: 'GET',
            headers: { Accept: 'application/json', Authorization: 'Bearer ' + token },
            cache: 'no-store'
        });
        const data = await response.json().catch(() => ({}));
        if (response.status === 401) {
            sessionStorage.removeItem('bankToken');
            sessionStorage.removeItem('bankCustomerName');
            window.location.replace('/login.html');
            throw new Error('Sua sessão expirou. Entre novamente.');
        }
        if (!response.ok) throw new Error(data.error || data.detail || data.message || ('Erro HTTP ' + response.status));
        return data;
    }

    const values = await Promise.all([
        getJson('/api/accounts/me'),
        getJson('/api/accounts/transactions?limit=10')
    ]);
    const profile = values[0];
    const statement = values[1];
    if (!profile || !profile.account) throw new Error('O backend não retornou os dados da conta.');

    return {
        usuario: { nome: profile.fullName || sessionStorage.getItem('bankCustomerName') || 'Cliente Aurora' },
        conta: {
            tipo: 'Conta corrente',
            agencia: '001',
            numero: String(profile.account.accountNumber || ''),
            saldo: Number(profile.account.balanceCents || 0) / 100
        },
        transacoes: (statement.items || []).map(function (item) {
            const isIn = item.direction === 'in';
            const kind = item.kind === 'payment' ? 'Pagamento' : 'Transferência';
            const date = item.createdAt ? new Date(item.createdAt).toLocaleString('pt-BR') : '';
            return {
                tipo: isIn ? 'entrada' : 'saida',
                titulo: kind,
                descricao: item.counterparty || (item.status === 'failed' ? 'Operação não concluída' : 'Movimentação registrada'),
                data: date,
                valor: Number(item.amountCents || 0) / 100
            };
        }),
        alertas: [],
        notificacoes: []
    };
}


function normalizarDadosDashboard(dados) {

    if (
        !dados ||
        typeof dados !== 'object' ||
        Array.isArray(dados)
    ) {
        throw new Error(
            'A resposta do dashboard é inválida.'
        );
    }


    if (
        !dados.usuario ||
        typeof dados.usuario !== 'object' ||
        Array.isArray(dados.usuario)
    ) {
        throw new Error(
            'Dados do usuário ausentes.'
        );
    }


    if (
        !dados.conta ||
        typeof dados.conta !== 'object' ||
        Array.isArray(dados.conta)
    ) {
        throw new Error(
            'Dados da conta ausentes.'
        );
    }


    const nome = validarTexto(
        dados.usuario.nome,
        'Nome do usuário'
    );


    const saldo = Number(dados.conta.saldo);

    if (
        dados.conta.saldo === null ||
        dados.conta.saldo === undefined ||
        dados.conta.saldo === '' ||
        !Number.isFinite(saldo)
    ) {
        throw new Error(
            'O saldo da conta está ausente ou é inválido.'
        );
    }


    if (
        !Array.isArray(dados.transacoes) ||
        !Array.isArray(dados.alertas) ||
        !Array.isArray(dados.notificacoes)
    ) {
        throw new Error(
            'A resposta contém listas ausentes ou inválidas.'
        );
    }


    const iniciais =
        typeof dados.usuario.iniciais === 'string' &&
        dados.usuario.iniciais.trim()
            ? dados.usuario.iniciais.trim()
            : gerarIniciais(nome);


    return {

        usuario: {
            nome,
            iniciais
        },

        conta: {
            tipo: validarTexto(
                dados.conta.tipo,
                'Tipo da conta'
            ),

            agencia: validarTexto(
                dados.conta.agencia,
                'Agência'
            ),

            numero: validarTexto(
                dados.conta.numero,
                'Número da conta'
            ),

            saldo
        },

        transacoes: dados.transacoes.map(
            validarTransacao
        ),

        alertas: dados.alertas.map(
            validarAlerta
        ),

        notificacoes: dados.notificacoes.map(
            validarNotificacao
        )
    };
}


function validarTexto(valor, campo) {

    if (
        typeof valor !== 'string' ||
        !valor.trim()
    ) {
        throw new Error(
            `${campo} ausente ou inválido.`
        );
    }

    return valor.trim();
}


function validarTransacao(transacao) {

    if (
        !transacao ||
        typeof transacao !== 'object' ||
        Array.isArray(transacao)
    ) {
        throw new Error(
            'Foi recebida uma transação inválida.'
        );
    }


    if (
        transacao.tipo !== 'entrada' &&
        transacao.tipo !== 'saida'
    ) {
        throw new Error(
            'Tipo de transação inválido.'
        );
    }


    const valor = Number(transacao.valor);

    if (
        transacao.valor === null ||
        transacao.valor === undefined ||
        transacao.valor === '' ||
        !Number.isFinite(valor) ||
        valor < 0
    ) {
        throw new Error(
            'Valor de transação ausente ou inválido.'
        );
    }


    return {

        tipo: transacao.tipo,

        titulo: validarTexto(
            transacao.titulo,
            'Título da transação'
        ),

        descricao:
            typeof transacao.descricao === 'string'
                ? transacao.descricao
                : '',

        data:
            typeof transacao.data === 'string'
                ? transacao.data
                : '',

        valor
    };
}


function validarAlerta(alerta) {

    if (
        !alerta ||
        typeof alerta !== 'object' ||
        Array.isArray(alerta)
    ) {
        throw new Error(
            'Foi recebido um alerta inválido.'
        );
    }


    return {

        tipo:
            typeof alerta.tipo === 'string'
                ? alerta.tipo
                : 'seguranca',

        titulo: validarTexto(
            alerta.titulo,
            'Título do alerta'
        ),

        mensagem:
            typeof alerta.mensagem === 'string'
                ? alerta.mensagem
                : '',

        data:
            typeof alerta.data === 'string'
                ? alerta.data
                : ''
    };
}


function validarNotificacao(notificacao) {

    if (
        !notificacao ||
        typeof notificacao !== 'object' ||
        Array.isArray(notificacao)
    ) {
        throw new Error(
            'Foi recebida uma notificação inválida.'
        );
    }


    return {

        tipo:
            typeof notificacao.tipo === 'string'
                ? notificacao.tipo
                : 'informacao',

        titulo: validarTexto(
            notificacao.titulo,
            'Título da notificação'
        ),

        mensagem:
            typeof notificacao.mensagem === 'string'
                ? notificacao.mensagem
                : '',

        data:
            typeof notificacao.data === 'string'
                ? notificacao.data
                : ''
    };
}


/* =========================================================
   RENDERIZAÇÃO DO DASHBOARD
========================================================= */

function renderizarDashboard(dados) {

    renderizarUsuario(dados.usuario);

    renderizarConta(dados.conta);

    renderizarTransacoes(dados.transacoes);

    renderizarAlertas(dados.alertas);

    renderizarNotificacoes(dados.notificacoes);
}


/* =========================================================
   USUÁRIO
========================================================= */

function renderizarUsuario(usuario) {

    if (elementos.nomeUsuario) {
        elementos.nomeUsuario.textContent =
            usuario.nome;
    }

    if (elementos.nomePerfil) {
        elementos.nomePerfil.textContent =
            usuario.nome;
    }

    if (elementos.avatar) {
        elementos.avatar.textContent =
            usuario.iniciais;
    }
}


function gerarIniciais(nome) {

    return nome
        .trim()
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map(
            palavra =>
                palavra.charAt(0).toUpperCase()
        )
        .join('');
}


/* =========================================================
   CONTA
========================================================= */

function renderizarConta(conta) {

    if (elementos.tipoConta) {
        elementos.tipoConta.textContent =
            conta.tipo;
    }

    if (elementos.agencia) {
        elementos.agencia.textContent =
            conta.agencia;
    }

    if (elementos.conta) {
        elementos.conta.textContent =
            conta.numero;
    }

    if (elementos.saldo) {
        elementos.saldo.textContent =
            formatarMoeda(conta.saldo);
    }

    if (elementos.moeda) {
        elementos.moeda.textContent = '';
    }
}


/* =========================================================
   TRANSAÇÕES
========================================================= */

function renderizarTransacoes(transacoes) {

    const lista = elementos.listaTransacoes;

    if (!lista) return;

    lista.replaceChildren();


    if (transacoes.length === 0) {

        lista.appendChild(
            criarEstadoVazio(
                'Nenhuma movimentação encontrada.'
            )
        );

        return;
    }


    transacoes.forEach(transacao => {

        lista.appendChild(
            criarTransacao(transacao)
        );
    });
}


function criarTransacao(transacao) {

    const entrada =
        transacao.tipo === 'entrada';


    const article =
        document.createElement('article');

    article.className = 'transaction';


    const icone =
        document.createElement('div');

    icone.className =
        `transaction-icon ${entrada ? 'received' : 'payment'}`;

    icone.textContent = entrada ? '↓' : '↑';


    const info =
        document.createElement('div');

    info.className = 'transaction-info';


    const titulo =
        document.createElement('strong');

    titulo.textContent = transacao.titulo;


    const descricao =
        document.createElement('span');

    descricao.textContent = [
        transacao.descricao,
        transacao.data
    ].filter(Boolean).join(' · ');


    info.append(titulo, descricao);


    const valor =
        document.createElement('div');

    valor.className =
        `transaction-value ${entrada ? 'positive' : 'negative'}`;

    valor.textContent =
        `${entrada ? '+' : '-'} ${formatarMoeda(transacao.valor)}`;


    article.append(icone, info, valor);

    return article;
}


/* =========================================================
   ALERTAS
========================================================= */

function renderizarAlertas(alertas) {

    const painel = elementos.painelAlertas;

    if (!painel) return;


    if (elementos.contadorAlertas) {
        elementos.contadorAlertas.textContent =
            String(alertas.length);
    }


    let lista = painel.querySelector(
        '.dashboard-alerts-list'
    );


    if (!lista) {

        lista = document.createElement('div');

        lista.className = 'dashboard-alerts-list';


        const link = painel.querySelector('.security-link');

        if (link) {
            painel.insertBefore(lista, link);
        } else {
            painel.appendChild(lista);
        }
    }


    lista.replaceChildren();


    if (alertas.length === 0) {

        lista.appendChild(
            criarEstadoVazio(
                'Nenhum alerta de segurança.'
            )
        );

        return;
    }


    alertas.forEach(alerta => {

        lista.appendChild(
            criarAlerta(alerta)
        );
    });
}


function criarAlerta(alerta) {

    const card =
        document.createElement('div');

    card.className = 'alert-card security-alert';


    const icone =
        document.createElement('div');

    icone.className = 'alert-icon';

    icone.textContent = '!';


    const conteudo =
        document.createElement('div');

    conteudo.className = 'alert-content';


    const titulo =
        document.createElement('strong');

    titulo.textContent = alerta.titulo;


    const mensagem =
        document.createElement('p');

    mensagem.textContent = alerta.mensagem;


    const data =
        document.createElement('span');

    data.textContent = alerta.data;


    conteudo.append(titulo, mensagem, data);

    card.append(icone, conteudo);

    return card;
}


/* =========================================================
   NOTIFICAÇÕES
========================================================= */

function renderizarNotificacoes(notificacoes) {

    const lista = elementos.listaNotificacoes;

    if (!lista) return;


    if (elementos.contadorNotificacoes) {
        elementos.contadorNotificacoes.textContent =
            String(notificacoes.length);
    }


    lista.replaceChildren();


    if (notificacoes.length === 0) {

        lista.appendChild(
            criarEstadoVazio(
                'Nenhuma notificação nova.'
            )
        );

        return;
    }


    notificacoes.forEach(notificacao => {

        lista.appendChild(
            criarNotificacao(notificacao)
        );
    });
}


function criarNotificacao(notificacao) {

    const article =
        document.createElement('article');

    article.className = 'notification-card';


    const icone =
        document.createElement('div');

    icone.className = 'notification-icon';

    icone.textContent =
        notificacao.tipo === 'sucesso'
            ? '✓'
            : 'ℹ';


    const conteudo =
        document.createElement('div');


    const titulo =
        document.createElement('strong');

    titulo.textContent = notificacao.titulo;


    const mensagem =
        document.createElement('p');

    mensagem.textContent = notificacao.mensagem;


    const data =
        document.createElement('span');

    data.textContent = notificacao.data;


    conteudo.append(titulo, mensagem, data);

    article.append(icone, conteudo);

    return article;
}


/* =========================================================
   ESTADO VAZIO
========================================================= */

function criarEstadoVazio(mensagem) {

    const elemento =
        document.createElement('div');

    elemento.className = 'dashboard-empty-state';

    elemento.textContent = mensagem;

    return elemento;
}


/* =========================================================
   FORMATAÇÃO
========================================================= */

function formatarMoeda(valor) {

    return new Intl.NumberFormat(
        'pt-BR',
        {
            style: 'currency',
            currency: 'BRL'
        }
    ).format(valor);
}


/* =========================================================
   EVENTOS
========================================================= */

function configurarEventos() {

    configurarBotaoNotificacoes();

    configurarBotaoPerfil();

    configurarSeletorConta();

    configurarDetalhesConta();

    configurarLinksSemDestino();
}


/* =========================================================
   BOTÃO DE NOTIFICAÇÕES
========================================================= */

function configurarBotaoNotificacoes() {

    const botao =
        document.querySelector('.notification-button');

    if (!botao) return;


    botao.addEventListener('click', () => {

        const secao =
            document.querySelector('.notifications-section');

        if (secao) {

            secao.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
}


/* =========================================================
   PERFIL
========================================================= */

function configurarBotaoPerfil() {

    const botao =
        document.querySelector('.profile-button');

    if (!botao) return;


    botao.addEventListener('click', () => {

        window.location.href = CONFIG.rotas.perfil;
    });
}


/* =========================================================
   SELETOR DE CONTA
========================================================= */

function configurarSeletorConta() {

    const botao =
        document.querySelector('.account-selector');

    if (!botao) return;


    botao.addEventListener('click', () => {

        console.info(
            'Seletor de conta: funcionalidade ainda não implementada.'
        );
    });
}


/* =========================================================
   DETALHES DA CONTA
========================================================= */

function configurarDetalhesConta() {

    const botao =
        document.querySelector('.balance-link');

    if (!botao) return;


    botao.addEventListener('click', () => {

        window.location.href = CONFIG.rotas.conta;
    });
}


/* =========================================================
   LINKS SEM DESTINO
========================================================= */

function configurarLinksSemDestino() {

    const links =
        document.querySelectorAll('a[href="#"]');


    links.forEach(link => {

        link.addEventListener('click', event => {

            event.preventDefault();

            console.info(
                'Este link ainda não possui uma rota definida.'
            );
        });
    });
}


/* =========================================================
   ESTADO DE CARREGAMENTO
========================================================= */

function mostrarEstadoInicial() {

    document.body.classList.add(
        'dashboard-loading'
    );
}


function removerEstadoCarregamento() {

    document.body.classList.remove(
        'dashboard-loading'
    );
}


/* =========================================================
   ESTADO DE ERRO
========================================================= */

function mostrarErroCarregamento() {

    removerErroCarregamento();


    const conteudo = elementos.conteudo;

    if (!conteudo) return;


    const aviso =
        document.createElement('div');

    aviso.className = 'dashboard-load-error';

    aviso.setAttribute('role', 'alert');

    aviso.textContent =
        'Não foi possível carregar os dados da conta. ' +
        'Tente novamente mais tarde.';


    conteudo.prepend(aviso);
}


function removerErroCarregamento() {

    const aviso = document.querySelector(
        '.dashboard-load-error'
    );

    if (aviso) {
        aviso.remove();
    }
}


/* =========================================================
   FINALIZAÇÃO
========================================================= */

function finalizarDashboard() {

    removerEstadoCarregamento();
}


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

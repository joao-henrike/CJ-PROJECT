'use strict';

(() => {
  const $ = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));
  const tokenKey = 'bankToken';
  const pageSize = 4;
  const state = { account: null, profile: null, transactions: [], filtered: [], page: 1, current: null };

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
    try {
      response = await fetch('/api' + path, Object.assign({}, opts, { headers: headers, cache: 'no-store' }));
    } catch {
      throw new Error('Não foi possível conectar ao servidor.');
    }
    const data = response.status === 204 ? {} : await response.json().catch(() => ({}));
    if (response.status === 401) {
      sessionStorage.removeItem(tokenKey);
      sessionStorage.removeItem('bankCustomerName');
      window.location.replace('/login.html');
      throw new Error('Sua sessão expirou. Entre novamente.');
    }
    if (!response.ok) throw new Error(data.error || data.detail || data.message || ('Erro HTTP ' + response.status));
    return data;
  }

  const money = (cents) => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(cents || 0) / 100);
  const dateOnly = (iso) => iso ? new Date(iso).toLocaleDateString('pt-BR') : '—';
  const dateTime = (iso) => iso ? new Date(iso).toLocaleString('pt-BR') : '—';
  const normalize = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  function text(selector, value, root) {
    const node = $(selector, root);
    if (node) node.textContent = value == null || value === '' ? '—' : String(value);
    return node;
  }

  function message(message) {
    let notice = $('.account-runtime-message');
    if (!notice) {
      notice = document.createElement('p');
      notice.className = 'account-runtime-message';
      notice.setAttribute('role', 'status');
      const target = $('.account-content') || document.body;
      target.prepend(notice);
    }
    notice.textContent = message;
  }

  function renderAccount() {
    const available = $('.balance-card.available .balance-value');
    const blocked = $('.balance-card.blocked .balance-value');
    const total = $('.balance-card.total .balance-value');
    if (available) available.textContent = money(state.account.availableBalanceCents ?? state.account.balanceCents);
    if (blocked) blocked.textContent = 'Não informado';
    if (total) total.textContent = 'Não disponível';
    text('.account-data-item:nth-child(1) strong', 'Cliente #' + state.profile.customerId);
    text('.account-data-item:nth-child(2) strong', 'Não informada');
    text('.account-data-item:nth-child(3) strong', state.account.accountNumber);
    text('.account-data-item:nth-child(4) strong', 'Conta corrente');
    text('.account-page .profile-name', state.profile.fullName);
  }

  function normalizedTransaction(item) {
    return {
      id: String(item.id),
      createdAt: item.createdAt,
      date: item.createdAt ? String(item.createdAt).slice(0, 10) : '',
      description: item.kind === 'payment' ? (item.counterparty || 'Pagamento de conta') :
        (item.direction === 'out' ? 'Transferência enviada' : 'Movimentação recebida'),
      counterparty: item.counterparty || '',
      kind: item.kind,
      status: item.status,
      nature: item.direction === 'in' ? 'CREDITO' : 'DEBITO',
      amountCents: Number(item.amountCents || 0),
      failureReason: item.failureReason || ''
    };
  }

  function addCell(parent, className, value) {
    const node = document.createElement('div');
    if (className) node.className = className;
    node.textContent = value;
    parent.appendChild(node);
    return node;
  }

  function renderRows() {
    const card = $('.statement-card');
    if (!card) return;
    $$('.statement-row, .statement-empty', card).forEach((node) => node.remove());

    const totalPages = Math.max(1, Math.ceil(state.filtered.length / pageSize));
    state.page = Math.min(Math.max(1, state.page), totalPages);
    const from = (state.page - 1) * pageSize;
    const pageItems = state.filtered.slice(from, from + pageSize);

    if (!pageItems.length) {
      const empty = document.createElement('div');
      empty.className = 'statement-empty';
      empty.textContent = 'Nenhuma movimentação encontrada para os filtros selecionados.';
      card.appendChild(empty);
    } else {
      pageItems.forEach((tx) => {
        const row = document.createElement('article');
        row.className = 'statement-row';
        row.appendChild((() => {
          const d = document.createElement('div');
          d.className = 'statement-date';
          const strong = document.createElement('strong');
          strong.textContent = tx.date ? tx.date.slice(8, 10) : '—';
          const month = document.createElement('span');
          month.textContent = tx.date ? new Date(tx.date + 'T00:00:00').toLocaleDateString('pt-BR', { month: 'short' }).replace('.', '').toUpperCase() : '';
          d.append(strong, month);
          return d;
        })());
        const desc = document.createElement('div');
        desc.className = 'transaction-description';
        const title = document.createElement('strong');
        title.textContent = tx.description;
        const sub = document.createElement('span');
        sub.textContent = [tx.counterparty, 'ID ' + tx.id, tx.status === 'failed' ? 'Não concluída' : ''].filter(Boolean).join(' · ');
        desc.append(title, sub);
        row.appendChild(desc);
        const type = document.createElement('div');
        const chip = document.createElement('span');
        chip.className = 'transaction-type ' + (tx.kind === 'payment' ? 'payment' : tx.kind === 'pix' ? 'pix' : 'transfer');
        chip.textContent = tx.kind === 'payment' ? 'Pagamento' : tx.kind === 'pix' ? 'Pix' : 'Transferência';
        const nature = document.createElement('span');
        nature.className = 'transaction-nature';
        nature.textContent = tx.nature === 'CREDITO' ? 'Entrada' : 'Saída';
        type.append(chip, nature);
        row.appendChild(type);
        const amount = document.createElement('div');
        amount.className = 'transaction-amount ' + (tx.status === 'failed' ? 'negative' : tx.nature === 'CREDITO' ? 'positive' : 'negative');
        amount.textContent = (tx.nature === 'CREDITO' ? '+ ' : '− ') + money(tx.amountCents);
        row.appendChild(amount);
        addCell(row, 'after-balance', 'Não informado');
        const action = document.createElement('button');
        action.type = 'button';
        action.className = 'transaction-action';
        action.textContent = 'Detalhes';
        action.addEventListener('click', () => openTransaction(tx));
        row.appendChild(action);
        card.appendChild(row);
      });
    }

    const summaryValues = $$('.statement-summary-item strong');
    const credits = state.filtered.filter((tx) => tx.nature === 'CREDITO').reduce((sum, tx) => sum + tx.amountCents, 0);
    const debits = state.filtered.filter((tx) => tx.nature === 'DEBITO').reduce((sum, tx) => sum + tx.amountCents, 0);
    if (summaryValues[0]) summaryValues[0].textContent = '+ ' + money(credits);
    if (summaryValues[1]) summaryValues[1].textContent = '− ' + money(debits);
    if (summaryValues[2]) summaryValues[2].textContent =
      (($('#dataInicio') && $('#dataInicio').value) || '—') + ' — ' + (($('#dataFim') && $('#dataFim').value) || '—');

    const footer = $('.statement-footer');
    const countText = $(':scope > span', footer);
    if (countText) countText.textContent = state.filtered.length
      ? 'Exibindo ' + (from + 1) + '–' + Math.min(from + pageSize, state.filtered.length) + ' de ' + state.filtered.length + ' movimentações'
      : 'Nenhuma movimentação encontrada';
    const pagination = $('.pagination', footer);
    if (pagination) {
      pagination.replaceChildren();
      const prev = document.createElement('button');
      prev.type = 'button';
      prev.className = 'pagination-next';
      prev.textContent = '← Anterior';
      prev.disabled = state.page <= 1;
      prev.addEventListener('click', () => { state.page--; renderRows(); });
      pagination.appendChild(prev);
      const pageLabel = document.createElement('span');
      pageLabel.className = 'pagination-current';
      pageLabel.textContent = 'Página ' + state.page + ' de ' + totalPages;
      pagination.appendChild(pageLabel);
      const next = document.createElement('button');
      next.type = 'button';
      next.className = 'pagination-next';
      next.textContent = 'Próxima →';
      next.disabled = state.page >= totalPages;
      next.addEventListener('click', () => { state.page++; renderRows(); });
      pagination.appendChild(next);
    }
  }

  function applyFilters() {
    const start = $('#dataInicio')?.value || '';
    const end = $('#dataFim')?.value || '';
    const kind = $('#tipoMovimentacao')?.value || 'TODOS';
    if (start && end && start > end) {
      message('A data inicial não pode ser posterior à data final.');
      return;
    }
    state.filtered = state.transactions.filter((tx) => {
      if (start && tx.date && tx.date < start) return false;
      if (end && tx.date && tx.date > end) return false;
      if (kind !== 'TODOS' && tx.nature !== kind) return false;
      return true;
    });
    state.page = 1;
    renderRows();
  }

  function openTransaction(tx) {
    state.current = tx;
    const modal = $('#transactionModal');
    if (!modal) return;
    text('#transactionModalTitle', tx.description, modal);
    const value = $('.transaction-detail-value', modal);
    if (value) {
      value.textContent = (tx.nature === 'CREDITO' ? '+ ' : '− ') + money(tx.amountCents);
      value.classList.toggle('positive', tx.nature === 'CREDITO');
      value.classList.toggle('negative', tx.nature !== 'CREDITO');
    }
    const values = $$('.transaction-details .detail-row strong', modal);
    const detailValues = [
      'ID ' + tx.id,
      dateTime(tx.createdAt),
      tx.kind === 'payment' ? 'Pagamento' : 'Transferência',
      tx.nature === 'CREDITO' ? 'Entrada' : 'Saída',
      'Não informado pelo backend'
    ];
    values.forEach((node, i) => { if (detailValues[i] !== undefined) node.textContent = detailValues[i]; });
    modal.hidden = false;
  }

  async function openReceipt() {
    const tx = state.current;
    const modal = $('#receiptModal');
    if (!tx || !modal) return;
    const button = $('#receiptButton');
    if (button) button.disabled = true;
    try {
      const receipt = await api('/accounts/transactions/' + encodeURIComponent(tx.id));
      text('#receiptTitle', receipt.status === 'failed' ? 'Transação não concluída' : 'Comprovante da transação', modal);
      text('.receipt-main-value', (receipt.direction === 'in' ? '+ ' : '− ') + money(receipt.amountCents), modal);
      text('.receipt-description', receipt.kind === 'payment' ? (receipt.billerName || 'Pagamento de conta') : (receipt.direction === 'in' ? 'Movimentação recebida' : 'Transferência enviada'), modal);
      const rows = $$('.receipt-row', modal);
      rows.forEach((row) => {
        const label = $('span', row);
        const value = $('strong', row);
        if (!label || !value) return;
        const caption = label.textContent.trim().toLowerCase();
        if (caption === 'data') value.textContent = dateTime(receipt.createdAt);
        else if (caption === 'tipo') value.textContent = receipt.kind === 'payment' ? 'Pagamento' : receipt.kind === 'pix' ? 'Pix' : 'Transferência';
        else if (caption.includes('id da transação')) value.textContent = 'ID ' + receipt.id;
        else if (caption === 'conta') {
          const party = receipt.direction === 'in' ? receipt.from : receipt.to;
          value.textContent = party && party.accountNumber ? party.accountNumber : state.account.accountNumber;
        }
      });
      modal.hidden = false;
      $('#transactionModal').hidden = true;
    } catch (error) {
      message(error.message || 'Não foi possível obter os detalhes do comprovante.');
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function init() {
    try {
      const values = await Promise.all([
        api('/accounts/me'),
        api('/accounts/transactions?limit=100')
      ]);
      state.profile = values[0];
      state.account = state.profile.account;
      state.transactions = (values[1].items || []).map(normalizedTransaction);
      state.filtered = state.transactions.slice();
      renderAccount();
      renderRows();
    } catch (error) {
      message(error.message || 'Não foi possível carregar os dados da conta.');
    }
  }

  $('#statementFilterForm')?.addEventListener('submit', (event) => { event.preventDefault(); applyFilters(); });
  $('#clearFilters')?.addEventListener('click', () => {
    if ($('#dataInicio')) $('#dataInicio').value = '';
    if ($('#dataFim')) $('#dataFim').value = '';
    if ($('#tipoMovimentacao')) $('#tipoMovimentacao').value = 'TODOS';
    state.filtered = state.transactions.slice();
    state.page = 1;
    renderRows();
  });
  $('#closeTransactionModal')?.addEventListener('click', () => { $('#transactionModal').hidden = true; });
  $('#closeTransaction')?.addEventListener('click', () => { $('#transactionModal').hidden = true; });
  $('#receiptButton')?.addEventListener('click', openReceipt);
  $('#closeReceiptModal')?.addEventListener('click', () => { $('#receiptModal').hidden = true; });
  $('#closeReceipt')?.addEventListener('click', () => { $('#receiptModal').hidden = true; });
  $('#printReceipt')?.addEventListener('click', () => window.print());
  $('.profile-button')?.addEventListener('click', () => window.location.assign('/perfil.html'));
  $('.notification-button')?.addEventListener('click', () => window.location.assign('/dashboard.html'));
  $$('.modal-overlay').forEach((modal) => modal.addEventListener('click', (event) => {
    if (event.target === modal) modal.hidden = true;
  }));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') $$('.modal-overlay').forEach((modal) => { modal.hidden = true; });
  });

  init();
})();


/* Ação única de logout para as páginas originais, sem modificar o HTML. */
document.querySelectorAll('a.logout, .nav-item.logout').forEach((link) => {
  link.addEventListener('click', () => {
    sessionStorage.removeItem('bankToken');
    sessionStorage.removeItem('bankCustomerName');
    sessionStorage.removeItem('bankAuthMessage');
  });
});

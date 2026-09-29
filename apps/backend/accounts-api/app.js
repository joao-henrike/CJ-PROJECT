'use strict';

const express = require('express');
const { Pool } = require('pg');
const jwt = require('jsonwebtoken');
const client = require('prom-client');

const SERVICE_NAME = 'accounts-api';
const JWT_SECRET = process.env.JWT_SECRET;
const BILLERS_ACCOUNT_NUMBER = process.env.BILLERS_ACCOUNT_NUMBER || 'BILLERS-0';

if (!JWT_SECRET) {
  console.error(JSON.stringify({ level: 'fatal', service: SERVICE_NAME, event: 'startup_error', reason: 'JWT_SECRET nao definido' }));
  process.exit(1);
}

function kindFor(destAccountNumber) {
  return destAccountNumber === BILLERS_ACCOUNT_NUMBER ? 'payment' : 'transfer';
}

function log(event, fields = {}) {
  console.log(JSON.stringify({
    level: fields.level || 'info',
    service: SERVICE_NAME,
    event,
    timestamp: new Date().toISOString(),
    ...fields,
  }));
}

// ---------------------------------------------------------------------------
// Metricas Prometheus
// ---------------------------------------------------------------------------
const register = new client.Registry();
client.collectDefaultMetrics({ register, prefix: 'bank_process_' });

const httpRequestDuration = new client.Histogram({
  name: 'bank_http_request_duration_seconds',
  help: 'Duracao das requisicoes HTTP em segundos',
  labelNames: ['servico', 'rota', 'metodo', 'status'],
  buckets: [0.01, 0.05, 0.1, 0.3, 0.5, 1, 2, 5],
  registers: [register],
});

const httpRequestsTotal = new client.Counter({
  name: 'bank_http_requests_total',
  help: 'Total de requisicoes HTTP recebidas',
  labelNames: ['servico', 'rota', 'metodo', 'status'],
  registers: [register],
});

const transfersTotal = new client.Counter({
  name: 'bank_transfers_total',
  help: 'Total de transferencias processadas, por status',
  labelNames: ['status'],
  registers: [register],
});

function metricsMiddleware(req, res, next) {
  const start = process.hrtime.bigint();
  res.on('finish', () => {
    const durationSec = Number(process.hrtime.bigint() - start) / 1e9;
    const rota = req.route ? req.route.path : req.path;
    const labels = { servico: SERVICE_NAME, rota, metodo: req.method, status: String(res.statusCode) };
    httpRequestDuration.observe(labels, durationSec);
    httpRequestsTotal.inc(labels);
  });
  next();
}

// ---------------------------------------------------------------------------
// Banco de dados
// ---------------------------------------------------------------------------
const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER,
  password: process.env.DB_PASSWORD,
  database: process.env.DB_NAME,
  max: 10,
});

async function waitForDb(retries = 20, delayMs = 2000) {
  for (let attempt = 1; attempt <= retries; attempt++) {
    try {
      await pool.query('SELECT 1');
      log('db_connected', { attempt });
      return;
    } catch (err) {
      log('db_connect_retry', { attempt, error: err.message, level: 'warn' });
      await new Promise((r) => setTimeout(r, delayMs));
    }
  }
  throw new Error('Nao foi possivel conectar ao banco apos varias tentativas');
}

// ---------------------------------------------------------------------------
// Autenticacao
// ---------------------------------------------------------------------------
function requireAuth(req, res, next) {
  const header = req.headers.authorization || '';
  const [, token] = header.split(' ');
  if (!token) return res.status(401).json({ error: 'token ausente' });
  try {
    req.user = jwt.verify(token, JWT_SECRET);
    next();
  } catch (err) {
    return res.status(401).json({ error: 'token invalido ou expirado' });
  }
}

// ---------------------------------------------------------------------------
// Identidade de contas (numero de conta OU chave Pix apontam pra mesma conta)
// ---------------------------------------------------------------------------

// Mascara o nome do titular: mostra o suficiente pra reconhecer quem vai
// receber, sem virar ferramenta de enumeracao da base de clientes.
// Ex.: "Cliente Teste Um" -> "Cliente T**** U*"
function maskName(fullName) {
  const parts = String(fullName).trim().split(/\s+/);
  return parts
    .map((w, i) => (i === 0 ? w : w[0] + '*'.repeat(Math.max(w.length - 1, 1))))
    .join(' ');
}

function displayHolder(accountNumber, fullName) {
  if (accountNumber === BILLERS_ACCOUNT_NUMBER) return 'Pagamento de contas';
  return maskName(fullName || 'Conta de sistema');
}

// Resolve um identificador (numero de conta OU chave Pix) para o id da
// conta correspondente. Usado tanto no lookup (preview) quanto no /transfers
// (onde o resultado ainda passa por um SELECT ... FOR UPDATE, ja que aqui
// so fazemos leitura simples).
async function resolveAccountId(queryable, identifier) {
  const direct = await queryable.query('SELECT id FROM accounts WHERE account_number = $1', [identifier]);
  if (direct.rows[0]) return direct.rows[0].id;
  const viaKey = await queryable.query('SELECT account_id AS id FROM pix_keys WHERE key_value = $1', [identifier]);
  return viaKey.rows[0] ? viaKey.rows[0].id : null;
}

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------
const app = express();
app.use(express.json());
app.use(metricsMiddleware);

app.get('/health', async (req, res) => {
  try {
    await pool.query('SELECT 1');
    res.json({ status: 'ok', service: SERVICE_NAME });
  } catch (err) {
    res.status(503).json({ status: 'unhealthy', service: SERVICE_NAME, error: err.message });
  }
});

app.get('/metrics', async (req, res) => {
  res.set('Content-Type', register.contentType);
  res.end(await register.metrics());
});

// A conta consultada e sempre a do proprio titular do JWT (evita IDOR).
app.get('/balance/me', requireAuth, async (req, res) => {
  try {
    const { rows } = await pool.query(
      'SELECT id, account_number, balance_cents, status FROM accounts WHERE customer_id = $1',
      [req.user.customerId]
    );
    const account = rows[0];
    if (!account) return res.status(404).json({ error: 'conta nao encontrada' });
    res.json({
      id: account.id,
      accountNumber: account.account_number,
      balanceCents: Number(account.balance_cents),
      status: account.status,
    });
  } catch (err) {
    log('balance_query_error', { error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Perfil do titular autenticado, incluindo as chaves Pix cadastradas.
app.get('/me', requireAuth, async (req, res) => {
  try {
    const { rows } = await pool.query(
      `SELECT c.id AS customer_id, c.full_name, c.document_id, c.created_at AS customer_since,
              a.id AS account_id, a.account_number, a.balance_cents, a.status
         FROM customers c
         JOIN accounts a ON a.customer_id = c.id
        WHERE c.id = $1`,
      [req.user.customerId]
    );
    const row = rows[0];
    if (!row) return res.status(404).json({ error: 'titular nao encontrado' });

    const keysRes = await pool.query(
      'SELECT key_type, key_value FROM pix_keys WHERE account_id = $1 ORDER BY key_type',
      [row.account_id]
    );

    res.json({
      customerId: row.customer_id,
      fullName: row.full_name,
      documentId: row.document_id,
      customerSince: row.customer_since,
      account: {
        id: row.account_id,
        accountNumber: row.account_number,
        balanceCents: Number(row.balance_cents),
        status: row.status,
      },
      pixKeys: keysRes.rows.map((k) => ({ type: k.key_type, value: k.key_value })),
    });
  } catch (err) {
    log('profile_query_error', { error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Extrato: sempre restrito as transacoes da conta do titular autenticado.
app.get('/transactions', requireAuth, async (req, res) => {
  const limit = Math.min(Math.max(Number(req.query.limit) || 25, 1), 100);
  const offset = Math.max(Number(req.query.offset) || 0, 0);
  const kind = ['transfer', 'payment'].includes(req.query.kind) ? req.query.kind : null;

  try {
    const accRes = await pool.query('SELECT id FROM accounts WHERE customer_id = $1', [req.user.customerId]);
    const account = accRes.rows[0];
    if (!account) return res.status(404).json({ error: 'conta nao encontrada' });

    const params = [account.id, limit, offset];
    let kindFilter = '';
    if (kind) {
      params.push(kind);
      kindFilter = ` AND t.kind = $${params.length}`;
    }

    const { rows } = await pool.query(
      `SELECT t.id, t.amount_cents, t.kind, t.status, t.failure_reason, t.created_at,
              t.source_account_id, t.dest_account_id,
              src.account_number AS source_number,
              dst.account_number AS dest_number
         FROM transactions t
         LEFT JOIN accounts src ON src.id = t.source_account_id
         LEFT JOIN accounts dst ON dst.id = t.dest_account_id
        WHERE (t.source_account_id = $1 OR t.dest_account_id = $1)${kindFilter}
        ORDER BY t.created_at DESC
        LIMIT $2 OFFSET $3`,
      params
    );

    const countParams = kind ? [account.id, kind] : [account.id];
    const countRes = await pool.query(
      `SELECT COUNT(*)::int AS total
         FROM transactions t
        WHERE (t.source_account_id = $1 OR t.dest_account_id = $1)${kind ? ' AND t.kind = $2' : ''}`,
      countParams
    );

    res.json({
      total: countRes.rows[0].total,
      limit,
      offset,
      items: rows.map((r) => {
        const outgoing = r.source_account_id === account.id;
        return {
          id: r.id,
          direction: outgoing ? 'out' : 'in',
          kind: r.kind,
          status: r.status,
          failureReason: r.failure_reason,
          amountCents: Number(r.amount_cents),
          counterparty: outgoing ? r.dest_number : r.source_number,
          createdAt: r.created_at,
        };
      }),
    });
  } catch (err) {
    log('transactions_query_error', { error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Confirmacao de destinatario antes de transferir. Aceita numero de conta OU
// chave Pix (cpf/e-mail/aleatoria) no mesmo parametro.
app.get('/lookup/:identifier', requireAuth, async (req, res) => {
  try {
    const { rows } = await pool.query(
      `SELECT a.account_number, a.status, c.full_name
         FROM accounts a
         LEFT JOIN customers c ON c.id = a.customer_id
        WHERE a.account_number = $1
        UNION
       SELECT a.account_number, a.status, c.full_name
         FROM pix_keys k
         JOIN accounts a ON a.id = k.account_id
         LEFT JOIN customers c ON c.id = a.customer_id
        WHERE k.key_value = $1
        LIMIT 1`,
      [req.params.identifier]
    );
    const account = rows[0];
    if (!account) return res.status(404).json({ error: 'conta nao encontrada' });
    res.json({
      accountNumber: account.account_number,
      holderName: displayHolder(account.account_number, account.full_name),
      status: account.status,
    });
  } catch (err) {
    log('lookup_error', { error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Comprovante: detalhe de uma transacao, sempre restrito a conta do titular.
app.get('/transactions/:id', requireAuth, async (req, res) => {
  const txId = Number(req.params.id);
  if (!Number.isInteger(txId) || txId <= 0) {
    return res.status(400).json({ error: 'identificador invalido' });
  }
  try {
    const accRes = await pool.query('SELECT id FROM accounts WHERE customer_id = $1', [req.user.customerId]);
    const account = accRes.rows[0];
    if (!account) return res.status(404).json({ error: 'conta nao encontrada' });

    const { rows } = await pool.query(
      `SELECT t.id, t.amount_cents, t.kind, t.status, t.failure_reason, t.created_at,
              t.source_account_id, t.dest_account_id,
              src.account_number AS source_number, srcc.full_name AS source_name,
              dst.account_number AS dest_number,  dstc.full_name AS dest_name
         FROM transactions t
         LEFT JOIN accounts src  ON src.id  = t.source_account_id
         LEFT JOIN accounts dst  ON dst.id  = t.dest_account_id
         LEFT JOIN customers srcc ON srcc.id = src.customer_id
         LEFT JOIN customers dstc ON dstc.id = dst.customer_id
        WHERE t.id = $1 AND (t.source_account_id = $2 OR t.dest_account_id = $2)`,
      [txId, account.id]
    );

    const r = rows[0];
    // 404 (e nao 403) de proposito: nao revela que a transacao existe e
    // pertence a outra pessoa.
    if (!r) return res.status(404).json({ error: 'transacao nao encontrada' });

    const outgoing = r.source_account_id === account.id;
    res.json({
      id: r.id,
      direction: outgoing ? 'out' : 'in',
      kind: r.kind,
      status: r.status,
      failureReason: r.failure_reason,
      amountCents: Number(r.amount_cents),
      createdAt: r.created_at,
      from: { accountNumber: r.source_number, holderName: displayHolder(r.source_number, r.source_name) },
      to: { accountNumber: r.dest_number, holderName: displayHolder(r.dest_number, r.dest_name) },
    });
  } catch (err) {
    log('transaction_detail_error', { error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  }
});

// Transferencia: a conta de origem e sempre derivada do JWT autenticado.
// O destino aceita numero de conta OU chave Pix (destIdentifier).
app.post('/transfers', requireAuth, async (req, res) => {
  const { destIdentifier, amountCents } = req.body || {};
  const customerId = req.user.customerId;

  if (!destIdentifier || !Number.isInteger(amountCents) || amountCents <= 0) {
    transfersTotal.inc({ status: 'failed' });
    log('transfer_attempt', { customerId, result: 'failed', reason: 'payload_invalido' });
    return res.status(400).json({ error: 'destIdentifier e amountCents (inteiro positivo, em centavos) sao obrigatorios' });
  }

  const dbClient = await pool.connect();
  try {
    await dbClient.query('BEGIN');

    const sourceRes = await dbClient.query(
      'SELECT id, balance_cents FROM accounts WHERE customer_id = $1 FOR UPDATE',
      [customerId]
    );
    const source = sourceRes.rows[0];

    const destAccountId = await resolveAccountId(dbClient, destIdentifier);
    let dest = null;
    if (destAccountId) {
      const destRes = await dbClient.query(
        'SELECT id, account_number FROM accounts WHERE id = $1 FOR UPDATE',
        [destAccountId]
      );
      dest = destRes.rows[0];
    }

    if (!source || !dest) {
      await dbClient.query('ROLLBACK');
      transfersTotal.inc({ status: 'failed' });
      log('transfer_attempt', { customerId, destIdentifier, amountCents, result: 'failed', reason: 'conta_nao_encontrada' });
      return res.status(404).json({ error: 'conta de origem ou destino nao encontrada' });
    }

    if (source.id === dest.id) {
      await dbClient.query('ROLLBACK');
      transfersTotal.inc({ status: 'failed' });
      return res.status(400).json({ error: 'conta de origem e destino nao podem ser iguais' });
    }

    // O tipo e derivado do NUMERO DE CONTA resolvido (nunca do identifier
    // bruto que o cliente mandou), entao funciona igual seja o destino
    // informado por numero de conta ou por chave Pix.
    const kind = kindFor(dest.account_number);

    if (Number(source.balance_cents) < amountCents) {
      await dbClient.query(
        `INSERT INTO transactions (source_account_id, dest_account_id, amount_cents, kind, status, failure_reason)
         VALUES ($1, $2, $3, $4, 'failed', 'saldo_insuficiente')`,
        [source.id, dest.id, amountCents, kind]
      );
      await dbClient.query('COMMIT');
      transfersTotal.inc({ status: 'failed' });
      log('transfer_attempt', {
        customerId, sourceAccountId: source.id, destIdentifier, amountCents,
        result: 'failed', reason: 'saldo_insuficiente', level: 'warn',
      });
      return res.status(422).json({ error: 'saldo insuficiente' });
    }

    await dbClient.query('UPDATE accounts SET balance_cents = balance_cents - $1 WHERE id = $2', [amountCents, source.id]);
    await dbClient.query('UPDATE accounts SET balance_cents = balance_cents + $1 WHERE id = $2', [amountCents, dest.id]);
    const txRes = await dbClient.query(
      `INSERT INTO transactions (source_account_id, dest_account_id, amount_cents, kind, status)
       VALUES ($1, $2, $3, $4, 'success') RETURNING id, created_at`,
      [source.id, dest.id, amountCents, kind]
    );

    await dbClient.query('COMMIT');
    transfersTotal.inc({ status: 'success' });
    log('transfer_attempt', {
      customerId, sourceAccountId: source.id, destAccountId: dest.id, amountCents,
      result: 'success', transactionId: txRes.rows[0].id,
    });

    res.status(201).json({
      transactionId: txRes.rows[0].id,
      status: 'success',
      amountCents,
      createdAt: txRes.rows[0].created_at,
    });
  } catch (err) {
    await dbClient.query('ROLLBACK');
    transfersTotal.inc({ status: 'failed' });
    log('transfer_error', { customerId, error: err.message, level: 'error' });
    res.status(500).json({ error: 'erro interno' });
  } finally {
    dbClient.release();
  }
});

app.use((req, res) => {
  res.status(404).json({ error: 'rota nao encontrada' });
});

module.exports = { app, pool, waitForDb, SERVICE_NAME };

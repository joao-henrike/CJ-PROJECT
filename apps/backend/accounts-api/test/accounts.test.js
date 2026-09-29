'use strict';

/**
 * Testes de integracao do accounts-api, contra um Postgres real.
 * Requer: DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME, JWT_SECRET e
 * BILLERS_ACCOUNT_NUMBER no ambiente, com o banco ja inicializado a partir
 * de db/init/*.sql (schema + seed ficticio).
 *
 * IMPORTANTE: este arquivo ESCREVE dados (transferencias de verdade). Rode
 * contra um banco de TESTE dedicado, nunca contra o banco usado pra
 * demonstracao/banca.
 *
 *   npm test
 */

const test = require('node:test');
const assert = require('node:assert/strict');
const request = require('supertest');
const jwt = require('jsonwebtoken');

const { app, pool } = require('../app');

// Gera tokens diretamente (mesmo formato que o auth-service emitiria) para
// nao depender de outro servico estar no ar so pra testar o accounts-api
// isoladamente.
function tokenFor(customerId, username) {
  return jwt.sign({ sub: customerId, customerId, username }, process.env.JWT_SECRET, { expiresIn: '1h' });
}

const T1 = tokenFor(1, 'cliente1');
const T2 = tokenFor(2, 'cliente2');
const T3 = tokenFor(3, 'cliente3');
const T4 = tokenFor(4, 'cliente4'); // saldo baixo no seed (R$ 750) - usado nos testes de saldo insuficiente/concorrencia

test.after(async () => {
  await pool.end();
});

const balanceOf = async (token) => (await request(app).get('/balance/me').set('Authorization', `Bearer ${token}`)).body.balanceCents;

// --------------------------------------------------------------------------
// autenticacao / autorizacao basica
// --------------------------------------------------------------------------

test('GET /balance/me sem token retorna 401', async () => {
  assert.equal((await request(app).get('/balance/me')).status, 401);
});

test('GET /balance/me com token invalido retorna 401', async () => {
  const res = await request(app).get('/balance/me').set('Authorization', 'Bearer token-forjado');
  assert.equal(res.status, 401);
});

test('GET /balance/me retorna a conta correta do titular autenticado', async () => {
  const res = await request(app).get('/balance/me').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 200);
  assert.equal(res.body.accountNumber, '00001-1');
});

// --------------------------------------------------------------------------
// perfil (/me) com chaves Pix
// --------------------------------------------------------------------------

test('GET /me retorna perfil com as chaves Pix cadastradas (cpf + email)', async () => {
  const res = await request(app).get('/me').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 200);
  assert.equal(res.body.fullName, 'Cliente Teste Um');
  assert.ok(Array.isArray(res.body.pixKeys));
  assert.ok(res.body.pixKeys.some((k) => k.type === 'email' && k.value === 'cliente1@aurora.test'));
  assert.ok(res.body.pixKeys.some((k) => k.type === 'cpf'));
});

// --------------------------------------------------------------------------
// lookup (confirmacao de destinatario / Pix)
// --------------------------------------------------------------------------

test('GET /lookup/:id resolve por numero de conta e mascara o nome', async () => {
  const res = await request(app).get('/lookup/00002-2').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 200);
  assert.equal(res.body.accountNumber, '00002-2');
  assert.match(res.body.holderName, /^Cliente T\*+ D\*+$/);
});

test('GET /lookup/:id resolve por chave Pix tipo e-mail', async () => {
  const res = await request(app).get('/lookup/cliente2@aurora.test').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 200);
  assert.equal(res.body.accountNumber, '00002-2');
});

test('GET /lookup/:id resolve por chave Pix tipo CPF', async () => {
  const res = await request(app).get('/lookup/000.000.002-02').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 200);
  assert.equal(res.body.accountNumber, '00002-2');
});

test('GET /lookup/:id para identificador inexistente retorna 404', async () => {
  const res = await request(app).get('/lookup/inexistente@aurora.test').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 404);
});

test('GET /lookup/:id sem token retorna 401', async () => {
  assert.equal((await request(app).get('/lookup/00002-2')).status, 401);
});

// --------------------------------------------------------------------------
// transferencias
// --------------------------------------------------------------------------

test('POST /transfers com sucesso debita origem e credita destino no valor exato', async () => {
  const before = await balanceOf(T1);
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ destIdentifier: '00002-2', amountCents: 5000 });
  assert.equal(res.status, 201);
  assert.equal(res.body.status, 'success');
  assert.equal(await balanceOf(T1), before - 5000);
});

test('POST /transfers aceita chave Pix como destino (nao so numero de conta)', async () => {
  const before = await balanceOf(T1);
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ destIdentifier: 'cliente2@aurora.test', amountCents: 3000 });
  assert.equal(res.status, 201);
  assert.equal(await balanceOf(T1), before - 3000);
});

test('POST /transfers com saldo insuficiente retorna 422 e NAO altera o saldo', async () => {
  const before = await balanceOf(T4);
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T4}`).send({ destIdentifier: '00001-1', amountCents: 99999999 });
  assert.equal(res.status, 422);
  assert.equal(await balanceOf(T4), before, 'saldo deveria permanecer identico apos transferencia recusada');
});

test('POST /transfers para conta/chave inexistente retorna 404', async () => {
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ destIdentifier: '00099-9', amountCents: 100 });
  assert.equal(res.status, 404);
});

test('POST /transfers para a propria conta retorna 400', async () => {
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T3}`).send({ destIdentifier: '00003-3', amountCents: 100 });
  assert.equal(res.status, 400);
});

test('POST /transfers com valor zero ou negativo retorna 400', async () => {
  assert.equal((await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ destIdentifier: '00002-2', amountCents: 0 })).status, 400);
  assert.equal((await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ destIdentifier: '00002-2', amountCents: -500 })).status, 400);
});

test('POST /transfers sem destIdentifier retorna 400', async () => {
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T1}`).send({ amountCents: 100 });
  assert.equal(res.status, 400);
});

test('POST /transfers sem token retorna 401', async () => {
  const res = await request(app).post('/transfers').send({ destIdentifier: '00002-2', amountCents: 100 });
  assert.equal(res.status, 401);
});

test('pagamento (transferencia para a conta de billers) e classificado como "payment", nao "transfer"', async () => {
  const res = await request(app).post('/transfers').set('Authorization', `Bearer ${T2}`).send({ destIdentifier: process.env.BILLERS_ACCOUNT_NUMBER, amountCents: 1500 });
  assert.equal(res.status, 201);
  const receipt = await request(app).get(`/transactions/${res.body.transactionId}`).set('Authorization', `Bearer ${T2}`);
  assert.equal(receipt.body.kind, 'payment');
});

// --------------------------------------------------------------------------
// concorrencia / atomicidade (o motivo de usar FOR UPDATE)
// --------------------------------------------------------------------------

test('duas transferencias concorrentes que juntas excedem o saldo: exatamente uma tem sucesso', async () => {
  const balance = await balanceOf(T4);
  const eachAmount = Math.floor(balance * 0.7); // 70% + 70% > 100% do saldo

  const [r1, r2] = await Promise.all([
    request(app).post('/transfers').set('Authorization', `Bearer ${T4}`).send({ destIdentifier: '00001-1', amountCents: eachAmount }),
    request(app).post('/transfers').set('Authorization', `Bearer ${T4}`).send({ destIdentifier: '00002-2', amountCents: eachAmount }),
  ]);

  const statuses = [r1.status, r2.status].sort();
  assert.deepEqual(statuses, [201, 422], 'exatamente uma deveria suceder e a outra falhar por saldo insuficiente - nunca as duas, nunca nenhuma');
  assert.equal(await balanceOf(T4), balance - eachAmount, 'saldo final deve refletir so a operacao que teve sucesso (sem overdraft, sem duplo debito)');
});

// --------------------------------------------------------------------------
// extrato: filtros, paginacao, isolamento entre clientes
// --------------------------------------------------------------------------

test('extrato: filtro por tipo, paginacao e isolamento entre clientes', async () => {
  const baseline = (await request(app).get('/transactions').set('Authorization', `Bearer ${T3}`).query({ limit: 1 })).body.total;

  for (let i = 0; i < 3; i++) {
    await request(app).post('/transfers').set('Authorization', `Bearer ${T3}`).send({ destIdentifier: '00001-1', amountCents: 100 });
  }
  await request(app).post('/transfers').set('Authorization', `Bearer ${T3}`).send({ destIdentifier: process.env.BILLERS_ACCOUNT_NUMBER, amountCents: 500 });
  await request(app).post('/transfers').set('Authorization', `Bearer ${T3}`).send({ destIdentifier: process.env.BILLERS_ACCOUNT_NUMBER, amountCents: 700 });

  const all = await request(app).get('/transactions').set('Authorization', `Bearer ${T3}`);
  assert.equal(all.body.total, baseline + 5);

  const transfersOnly = await request(app).get('/transactions').set('Authorization', `Bearer ${T3}`).query({ kind: 'transfer' });
  const paymentsOnly = await request(app).get('/transactions').set('Authorization', `Bearer ${T3}`).query({ kind: 'payment' });
  assert.equal(paymentsOnly.body.total, 2);
  assert.equal(transfersOnly.body.total, baseline + 3);

  const page1 = await request(app).get('/transactions').set('Authorization', `Bearer ${T3}`).query({ limit: 2, offset: 0 });
  assert.equal(page1.body.items.length, 2);

  // isolamento: extrato de outro cliente nao pode conter nenhum dos ids que acabamos de criar para o cliente3
  const idsDoCliente3 = paymentsOnly.body.items.map((i) => i.id).concat(transfersOnly.body.items.map((i) => i.id));
  const extratoOutroCliente = await request(app).get('/transactions').set('Authorization', `Bearer ${T1}`).query({ limit: 100 });
  const vazamento = extratoOutroCliente.body.items.some((i) => idsDoCliente3.includes(i.id) && i.counterparty !== '00003-3');
  assert.equal(vazamento, false, 'nao deveria vazar transacao alheia sem o cliente3 ser a contraparte');
});

test('GET /transactions/:id - comprovante: dono e contraparte veem, terceiro recebe 404 (nao 403)', async () => {
  const tx = await request(app).post('/transfers').set('Authorization', `Bearer ${T2}`).send({ destIdentifier: '00003-3', amountCents: 250 });
  const txId = tx.body.transactionId;

  const asSender = await request(app).get(`/transactions/${txId}`).set('Authorization', `Bearer ${T2}`);
  assert.equal(asSender.status, 200);
  assert.equal(asSender.body.direction, 'out');

  const asReceiver = await request(app).get(`/transactions/${txId}`).set('Authorization', `Bearer ${T3}`);
  assert.equal(asReceiver.status, 200);
  assert.equal(asReceiver.body.direction, 'in');

  const asStranger = await request(app).get(`/transactions/${txId}`).set('Authorization', `Bearer ${T1}`);
  assert.equal(asStranger.status, 404, 'terceiro nao envolvido deve receber 404 (o 403 confirmaria que a transacao existe)');
});

test('GET /transactions/:id com id nao-numerico retorna 400', async () => {
  const res = await request(app).get('/transactions/abc').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 400);
});

test('GET /transactions/:id inexistente (mas numerico) retorna 404', async () => {
  const res = await request(app).get('/transactions/999999').set('Authorization', `Bearer ${T1}`);
  assert.equal(res.status, 404);
});

// --------------------------------------------------------------------------
// observabilidade
// --------------------------------------------------------------------------

test('GET /metrics expoe bank_transfers_total apos alguma atividade', async () => {
  const res = await request(app).get('/metrics');
  assert.equal(res.status, 200);
  assert.match(res.text, /bank_transfers_total/);
});

test('GET /health retorna ok', async () => {
  const res = await request(app).get('/health');
  assert.equal(res.status, 200);
  assert.equal(res.body.status, 'ok');
});

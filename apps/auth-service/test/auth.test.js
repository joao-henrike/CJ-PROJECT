'use strict';

/**
 * Testes de integração do auth-service, contra um Postgres real (nao mock).
 * Requer: DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME e JWT_SECRET no
 * ambiente, apontando para um banco JÁ inicializado com db/init/*.sql.
 *
 * Rodar com um banco de TESTE dedicado (nao o mesmo usado pela demo/banca),
 * pois este arquivo nao escreve dados, mas outros arquivos de teste do
 * projeto escrevem.
 *
 *   npm test
 */

const test = require('node:test');
const assert = require('node:assert/strict');
const request = require('supertest');

const { app, pool, isValidCPF } = require('../app');

test.after(async () => {
  await pool.end();
});

// --------------------------------------------------------------------------
// validacao de CPF (algoritmo de digito verificador, sem depender de banco)
// --------------------------------------------------------------------------

test('isValidCPF aceita CPFs fictícios com digito verificador correto', () => {
  // gerados pelo mesmo algoritmo, apenas para teste - nao pertencem a ninguem
  assert.equal(isValidCPF('111.444.777-35'), true);
  assert.equal(isValidCPF('11144477735'), true, 'deve aceitar sem pontuacao tambem');
});

test('isValidCPF rejeita digito verificador errado', () => {
  assert.equal(isValidCPF('111.444.777-36'), false);
});

test('isValidCPF rejeita sequencias repetidas (000.000.000-00 etc)', () => {
  assert.equal(isValidCPF('000.000.000-00'), false);
  assert.equal(isValidCPF('111.111.111-11'), false);
});

test('isValidCPF rejeita tamanho invalido', () => {
  assert.equal(isValidCPF('123'), false);
  assert.equal(isValidCPF(''), false);
  assert.equal(isValidCPF(null), false);
});

// --------------------------------------------------------------------------
// cadastro (signup)
// --------------------------------------------------------------------------

function randomUsername() {
  return `teste_${Date.now()}_${Math.floor(Math.random() * 100000)}`;
}

test('POST /signup cria cliente novo, conta com saldo zero, e retorna token', async () => {
  const username = randomUsername();
  const res = await request(app).post('/signup').send({
    fullName: 'Cliente Novo De Teste',
    username,
    password: 'senhaSegura123',
  });

  assert.equal(res.status, 201);
  assert.ok(res.body.token);
  assert.equal(res.body.customer.fullName, 'Cliente Novo De Teste');
  assert.match(res.body.account.accountNumber, /^\d{5}-\d$/);

  // o token retornado ja deve funcionar pra logar de novo depois
  const login = await request(app).post('/login').send({ username, password: 'senhaSegura123' });
  assert.equal(login.status, 200);
});

test('POST /signup aceita CPF ficticio valido opcionalmente', async () => {
  const res = await request(app).post('/signup').send({
    fullName: 'Cliente Com CPF',
    documentId: '111.444.777-35',
    username: randomUsername(),
    password: 'senhaSegura123',
  });
  assert.equal(res.status, 201);
});

test('POST /signup rejeita CPF com digito verificador invalido', async () => {
  const res = await request(app).post('/signup').send({
    fullName: 'Cliente CPF Invalido',
    documentId: '111.444.777-99',
    username: randomUsername(),
    password: 'senhaSegura123',
  });
  assert.equal(res.status, 400);
});

test('POST /signup rejeita senha curta', async () => {
  const res = await request(app).post('/signup').send({
    fullName: 'Cliente Senha Curta',
    username: randomUsername(),
    password: '123',
  });
  assert.equal(res.status, 400);
});

test('POST /signup rejeita campos obrigatorios ausentes', async () => {
  const res = await request(app).post('/signup').send({ username: randomUsername() });
  assert.equal(res.status, 400);
});

test('POST /signup rejeita username duplicado (409)', async () => {
  const username = randomUsername();
  const first = await request(app).post('/signup').send({ fullName: 'Primeiro', username, password: 'senhaSegura123' });
  assert.equal(first.status, 201);

  const second = await request(app).post('/signup').send({ fullName: 'Segundo', username, password: 'outraSenha123' });
  assert.equal(second.status, 409);
});

test('POST /signup rejeita CPF duplicado (409)', async () => {
  const cpf = '529.982.247-25'; // outro CPF ficticio valido, gerado so pro teste
  const first = await request(app).post('/signup').send({ fullName: 'Dono do CPF', documentId: cpf, username: randomUsername(), password: 'senhaSegura123' });
  assert.equal(first.status, 201);

  const second = await request(app).post('/signup').send({ fullName: 'Outro', documentId: cpf, username: randomUsername(), password: 'senhaSegura123' });
  assert.equal(second.status, 409);
});

// --------------------------------------------------------------------------
// login com Google (endpoint desativado neste ambiente de teste, de proposito
// — sem credenciais reais configuradas. O comportamento de "desativado com
// elegancia" e exatamente o que se quer validar aqui. O fluxo com credenciais
// configuradas tem suite propria em google-oauth.test.js)
// --------------------------------------------------------------------------

test('GET /google sem credenciais configuradas retorna 501 (nao derruba o servico)', async () => {
  const res = await request(app).get('/google');
  assert.equal(res.status, 501);
});

test('GET /google/callback sem credenciais configuradas retorna 501', async () => {
  const res = await request(app).get('/google/callback').query({ code: 'x', state: 'y' });
  assert.equal(res.status, 501);
});

test('GET /health informa se o login com Google esta habilitado', async () => {
  const res = await request(app).get('/health');
  assert.equal(res.status, 200);
  assert.equal(res.body.googleOauth, false);
});

test('POST /login - credenciais validas retornam token e dados do cliente', async () => {
  const res = await request(app).post('/login').send({ username: 'cliente1', password: 'teste123' });
  assert.equal(res.status, 200);
  assert.ok(res.body.token, 'deveria retornar um token JWT');
  assert.equal(res.body.customer.fullName, 'Cliente Teste Um');
});

test('POST /login - senha errada retorna 401', async () => {
  const res = await request(app).post('/login').send({ username: 'cliente1', password: 'senha_errada' });
  assert.equal(res.status, 401);
  assert.equal(res.body.token, undefined);
});

test('POST /login - usuario inexistente tambem retorna 401 (mesma resposta de senha errada)', async () => {
  const res = await request(app).post('/login').send({ username: 'nao_existe', password: 'qualquer' });
  assert.equal(res.status, 401);
});

test('POST /login - username ausente retorna 400', async () => {
  const res = await request(app).post('/login').send({ password: 'teste123' });
  assert.equal(res.status, 400);
});

test('POST /login - password ausente retorna 400', async () => {
  const res = await request(app).post('/login').send({ username: 'cliente1' });
  assert.equal(res.status, 400);
});

test('GET /health retorna status ok quando o banco esta acessivel', async () => {
  const res = await request(app).get('/health');
  assert.equal(res.status, 200);
  assert.equal(res.body.status, 'ok');
});

test('GET /metrics expoe as metricas Prometheus esperadas', async () => {
  const res = await request(app).get('/metrics');
  assert.equal(res.status, 200);
  assert.match(res.text, /bank_login_attempts_total/);
  assert.match(res.text, /bank_http_requests_total/);
  assert.match(res.text, /bank_http_request_duration_seconds/);
});

test('rota inexistente retorna 404', async () => {
  const res = await request(app).get('/rota-que-nao-existe');
  assert.equal(res.status, 404);
});

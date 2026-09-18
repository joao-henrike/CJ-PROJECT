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

const { app, pool } = require('../app');

test.after(async () => {
  await pool.end();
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

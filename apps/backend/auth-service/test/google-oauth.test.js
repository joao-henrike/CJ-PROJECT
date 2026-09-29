'use strict';

/**
 * Testes do fluxo de login com Google COM credenciais configuradas.
 * Em arquivo separado de auth.test.js de proposito: precisa definir as
 * variaveis de ambiente do Google ANTES de "require('../app')", e o
 * `node --test` roda cada arquivo em um processo isolado — o que deixa
 * fazer isso aqui sem afetar os testes de auth.test.js (que rodam sem
 * essas variaveis, validando o caminho "desativado com elegancia").
 *
 * Nao testamos o handshake completo com o Google de verdade (isso exigiria
 * um humano aprovando na tela de consentimento) — testamos que a URL de
 * autorizacao e montada corretamente e que o callback rejeita "state"
 * ausente/invalido/forjado, que e a parte que da pra automatizar e que
 * mais importa do ponto de vista de seguranca (protecao contra CSRF).
 */

process.env.GOOGLE_CLIENT_ID = 'teste-client-id.apps.googleusercontent.com';
process.env.GOOGLE_CLIENT_SECRET = 'teste-client-secret-fake';
process.env.GOOGLE_CALLBACK_URL = 'http://localhost:8080/api/auth/google/callback';
process.env.PORTAL_BASE_URL = 'http://localhost:8080';

const test = require('node:test');
const assert = require('node:assert/strict');
const request = require('supertest');

const { app, pool } = require('../app');

test.after(async () => {
  await pool.end();
});

test('GET /health reflete que o Google OAuth esta habilitado quando configurado', async () => {
  const res = await request(app).get('/health');
  assert.equal(res.body.googleOauth, true);
});

test('GET /google redireciona para o Google com os parametros corretos', async () => {
  const res = await request(app).get('/google');
  assert.equal(res.status, 302);
  const location = new URL(res.headers.location);
  assert.equal(location.hostname, 'accounts.google.com');
  assert.equal(location.searchParams.get('client_id'), 'teste-client-id.apps.googleusercontent.com');
  assert.equal(location.searchParams.get('redirect_uri'), 'http://localhost:8080/api/auth/google/callback');
  assert.match(location.searchParams.get('scope') || '', /email/);
  assert.ok(location.searchParams.get('state'), 'deve incluir um state para protecao CSRF');
});

test('cada chamada a GET /google gera um state diferente (nao reutilizavel)', async () => {
  const r1 = await request(app).get('/google');
  const r2 = await request(app).get('/google');
  const s1 = new URL(r1.headers.location).searchParams.get('state');
  const s2 = new URL(r2.headers.location).searchParams.get('state');
  assert.notEqual(s1, s2);
});

test('GET /google/callback sem state retorna redirect de erro (nunca 500)', async () => {
  const res = await request(app).get('/google/callback').query({ code: 'qualquer' });
  assert.equal(res.status, 302);
  assert.match(res.headers.location, /oauth_error=/);
});

test('GET /google/callback com state forjado/invalido retorna redirect de erro', async () => {
  const res = await request(app).get('/google/callback').query({ code: 'qualquer', state: 'valor-forjado-que-nao-e-um-jwt-valido' });
  assert.equal(res.status, 302);
  assert.match(res.headers.location, /oauth_error=state_invalido/);
});

test('GET /google/callback com state expirado/de outro segredo retorna redirect de erro', async () => {
  const jwt = require('jsonwebtoken');
  const stateAssinadoComOutroSegredo = jwt.sign({ purpose: 'oauth_state' }, 'segredo-errado', { expiresIn: '5m' });
  const res = await request(app).get('/google/callback').query({ code: 'qualquer', state: stateAssinadoComOutroSegredo });
  assert.equal(res.status, 302);
  assert.match(res.headers.location, /oauth_error=state_invalido/);
});

test('GET /google/callback repassa erro que o proprio Google retornou (usuario cancelou consentimento, etc)', async () => {
  const res = await request(app).get('/google/callback').query({ error: 'access_denied' });
  assert.equal(res.status, 302);
  assert.match(res.headers.location, /oauth_error=access_denied/);
});

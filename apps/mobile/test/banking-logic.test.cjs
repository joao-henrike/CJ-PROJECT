"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { centsOf, keyForRequest, parsePaymentTag, nfcPaymentFingerprint, buildPaymentTag, createIdempotencyKeyStore, shouldKeepIdempotencyKey } = require("../banking-logic.js");

const validTag = {
  type: "CJ_BANK_PAY_V1",
  destination: "BILLERS-0",
  amountCents: 1250,
  merchant: "Loja demonstrativa",
  requestId: "pedido-123",
};

test("converte valores brasileiros para centavos", () => {
  assert.equal(centsOf("12,50"), 1250);
  assert.equal(centsOf("R$ 1.234,56"), 123456);
  assert.equal(centsOf("12.50"), 1250);
  assert.equal(centsOf("1,005"), 101);
  assert.equal(centsOf("12,999"), 1300);
  assert.equal(centsOf("1,004"), 100);
});

test("recusa valores inválidos ou que excedam inteiro seguro", () => {
  for (const value of ["", "0", "0,00", "-1,00", "abc", "1,2,3", "999999999999999999999999"]) {
    assert.equal(centsOf(value), null, `value ${JSON.stringify(value)} should be rejected`);
  }
});

test("gera chave de requisição compatível com o contrato", () => {
  assert.match(keyForRequest(), /^[A-Za-z0-9._~-]{1,128}$/);
});

test("grava e lê etiqueta CJ Bank sem alterar a referência de idempotência", () => {
  const raw = buildPaymentTag({ amountCents: 1250, merchant: "  Loja demonstrativa  ", requestId: "pedido-123" });
  assert.deepEqual(parsePaymentTag(raw), { ...validTag, merchant: "Loja demonstrativa", requestIdFromTag: true });
});

test("mantém compatibilidade de leitura com etiquetas antigas da versão Aurora", () => {
  const oldTag = JSON.stringify({ ...validTag, type: "CJ_AURORA_PAY_V1" });
  assert.deepEqual(parsePaymentTag(oldTag), { ...validTag, requestIdFromTag: true });
});

test("gera requestId para etiquetas antigas sem referência", () => {
  const oldTag = JSON.stringify({ type: "CJ_AURORA_PAY_V1", destination: "BILLERS-0", amountCents: 100, merchant: "Loja" });
  const payment = parsePaymentTag(oldTag);
  assert.match(payment.requestId, /^[A-Za-z0-9._~-]{1,128}$/);
  assert.equal(payment.requestIdFromTag, false);
});

test("reutiliza a idempotência ao reler etiqueta antiga sem requestId", () => {
  const raw = JSON.stringify({
    type: "CJ_AURORA_PAY_V1",
    destination: "BILLERS-0",
    amountCents: 100,
    merchant: "Loja",
  });
  const first = parsePaymentTag(raw);
  const second = parsePaymentTag(raw);
  assert.notEqual(first.requestId, second.requestId);
  assert.equal(first.requestIdFromTag, false);
  assert.equal(nfcPaymentFingerprint(first), nfcPaymentFingerprint(second));

  const store = createIdempotencyKeyStore();
  const fingerprint = nfcPaymentFingerprint(first);
  const firstKey = store.get(fingerprint);
  assert.equal(store.get(nfcPaymentFingerprint(second)), firstKey);
  store.clear(fingerprint);
  assert.notEqual(store.get(fingerprint), firstKey);
});

test("gera um requestId quando a etiqueta não o recebe explicitamente", () => {
  const payload = JSON.parse(buildPaymentTag({ amountCents: 250, merchant: "Loja" }));
  assert.match(payload.requestId, /^[A-Za-z0-9._~-]{1,128}$/);
  assert.equal(payload.type, "CJ_BANK_PAY_V1");
  assert.equal(payload.destination, "BILLERS-0");
});

test("recusa etiquetas inválidas por tipo, destino, valor, lojista e requestId", () => {
  assert.throws(() => parsePaymentTag("not-json"), /pagamento CJ Bank válido/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, type: "CJ_CJ BANK_PAY_V1" })), /Formato de etiqueta/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, destination: "OTHER" })), /Destino não autorizado/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, amountCents: 0 })), /Valor da etiqueta inválido/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, merchant: "  " })), /Nome de lojista inválido/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, merchant: "M".repeat(121) })), /Nome de lojista inválido/);
  assert.throws(() => parsePaymentTag(JSON.stringify({ ...validTag, requestId: "bad id with spaces" })), /Referência NFC inválida/);
});

test("não permite construir etiqueta com valor ou referência inválidos", () => {
  assert.throws(() => buildPaymentTag({ amountCents: 0, merchant: "Loja", requestId: "id" }), /Valor da etiqueta/);
  assert.throws(() => buildPaymentTag({ amountCents: 100, merchant: "Loja", requestId: "bad id" }), /Referência NFC/);
});

test("reutiliza a chave para a mesma operação e permite limpar após sucesso", () => {
  const store = createIdempotencyKeyStore();
  const fingerprint = JSON.stringify(["transfer", "pix", "chave-demo", 1250]);
  const first = store.get(fingerprint);
  assert.equal(store.get(fingerprint), first);
  assert.notEqual(store.get(JSON.stringify(["transfer", "pix", "outra-chave", 1250])), first);
  store.clear(fingerprint);
  assert.notEqual(store.get(fingerprint), first);
});

test("exige uma referência para armazenar uma chave de idempotência", () => {
  const store = createIdempotencyKeyStore();
  assert.throws(() => store.get(""), /referência da operação/);
});

test("só conserva a chave em erros de resultado incerto", () => {
  assert.equal(shouldKeepIdempotencyKey(new Error("conexão interrompida")), true);
  assert.equal(shouldKeepIdempotencyKey({ status: 500 }), true);
  assert.equal(shouldKeepIdempotencyKey({ status: 502 }), true);
  assert.equal(shouldKeepIdempotencyKey({ status: 408 }), true);
  assert.equal(shouldKeepIdempotencyKey({ status: 429 }), true);
  assert.equal(shouldKeepIdempotencyKey({ status: 400 }), false);
  assert.equal(shouldKeepIdempotencyKey({ status: 422 }), false);
});

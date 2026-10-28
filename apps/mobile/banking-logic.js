"use strict";

const NFC_PAYMENT_TYPE = "CJ_BANK_PAY_V1";
const LEGACY_NFC_PAYMENT_TYPE = "CJ_AURORA_PAY_V1";
const BILLER_DESTINATION = "BILLERS-0";
const REQUEST_ID_PATTERN = /^[A-Za-z0-9._~-]{1,128}$/;

function centsOf(value) {
  let raw = String(value || "").trim().replace(/R\$|\s/g, "");
  if (raw.includes(",")) raw = raw.replace(/\./g, "").replace(",", ".");
  const amount = Number(raw);
  if (!Number.isFinite(amount) || amount <= 0) return null;
  const cents = Math.round(amount * 100);
  return Number.isSafeInteger(cents) && cents > 0 ? cents : null;
}

function keyForRequest() {
  return Date.now().toString(36) + "-" + Math.random().toString(36).slice(2) + "-" + Math.random().toString(36).slice(2);
}

function parsePaymentTag(raw) {
  let value;
  try {
    value = JSON.parse(raw);
  } catch (_) {
    throw new Error("A etiqueta NFC não contém um pagamento CJ Bank válido.");
  }
  if (!value || (value.type !== NFC_PAYMENT_TYPE && value.type !== LEGACY_NFC_PAYMENT_TYPE)) {
    throw new Error("Formato de etiqueta NFC não reconhecido.");
  }
  if (value.destination !== BILLER_DESTINATION) throw new Error("Destino não autorizado para pagamento demonstrativo.");
  if (!Number.isSafeInteger(value.amountCents) || value.amountCents <= 0) throw new Error("Valor da etiqueta inválido.");
  if (typeof value.merchant !== "string" || !value.merchant.trim() || value.merchant.length > 120) {
    throw new Error("Nome de lojista inválido.");
  }
  const requestId = value.requestId == null ? null : value.requestId;
  if (requestId !== null && (typeof requestId !== "string" || !REQUEST_ID_PATTERN.test(requestId))) {
    throw new Error("Referência NFC inválida.");
  }
  return {
    type: NFC_PAYMENT_TYPE,
    destination: BILLER_DESTINATION,
    amountCents: value.amountCents,
    merchant: value.merchant.trim(),
    requestId,
  };
}

function buildPaymentTag({ amountCents, merchant, requestId }) {
  const id = requestId == null ? keyForRequest() : requestId;
  if (!Number.isSafeInteger(amountCents) || amountCents <= 0) throw new Error("Valor da etiqueta inválido.");
  if (typeof merchant !== "string" || !merchant.trim() || merchant.trim().length > 120) {
    throw new Error("Nome de lojista inválido.");
  }
  if (typeof id !== "string" || !REQUEST_ID_PATTERN.test(id)) throw new Error("Referência NFC inválida.");
  return JSON.stringify({
    type: NFC_PAYMENT_TYPE,
    destination: BILLER_DESTINATION,
    amountCents,
    merchant: merchant.trim(),
    requestId: id,
  });
}

module.exports = { centsOf, keyForRequest, parsePaymentTag, buildPaymentTag };

"use strict";

const NFC_PAYMENT_TYPE = "CJ_BANK_PAY_V1";
const LEGACY_NFC_PAYMENT_TYPE = "CJ_AURORA_PAY_V1";
const BILLER_DESTINATION = "BILLERS-0";
const REQUEST_ID_PATTERN = /^[A-Za-z0-9._~-]{1,128}$/;

function centsOf(value) {
  let raw = String(value || "").trim().replace(/R\$|\s/g, "");
  if (raw.includes(",")) raw = raw.replace(/\./g, "").replace(",", ".");
  const match = raw.match(/^(\d+)(?:\.(\d*))?$/);
  if (!match) return null;

  const whole = Number(match[1]);
  if (!Number.isSafeInteger(whole) || whole > Math.floor((Number.MAX_SAFE_INTEGER - 100) / 100)) return null;
  const fraction = match[2] || "";
  let cents = whole * 100 + Number((fraction + "00").slice(0, 2));
  if (fraction.length > 2 && Number(fraction[2]) >= 5) cents += 1;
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
  const requestIdFromTag = value.requestId != null;
  const requestId = requestIdFromTag ? value.requestId : keyForRequest();
  if (requestId !== null && (typeof requestId !== "string" || !REQUEST_ID_PATTERN.test(requestId))) {
    throw new Error("Referência NFC inválida.");
  }
  return {
    type: NFC_PAYMENT_TYPE,
    destination: BILLER_DESTINATION,
    amountCents: value.amountCents,
    merchant: value.merchant.trim(),
    requestId,
    requestIdFromTag,
  };
}

function nfcPaymentFingerprint(payment) {
  return JSON.stringify([
    "nfc-payment",
    payment.destination,
    payment.amountCents,
    String(payment.merchant || "").trim(),
  ]);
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



function shouldKeepIdempotencyKey(error) {
  if (!error || !Number.isInteger(error.status)) return true;
  return error.status >= 500 || error.status === 408 || error.status === 429;
}

function createIdempotencyKeyStore() {
  const keys = new Map();
  return {
    get(fingerprint) {
      if (typeof fingerprint !== "string" || fingerprint.length === 0) {
        throw new Error("A referência da operação é obrigatória.");
      }
      if (!keys.has(fingerprint)) keys.set(fingerprint, keyForRequest());
      return keys.get(fingerprint);
    },
    clear(fingerprint) {
      keys.delete(fingerprint);
    },
  };
}

module.exports = { centsOf, keyForRequest, parsePaymentTag, nfcPaymentFingerprint, buildPaymentTag, createIdempotencyKeyStore, shouldKeepIdempotencyKey };

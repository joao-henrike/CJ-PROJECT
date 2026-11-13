"use strict";
/** Falha fechada: nenhuma credencial ou operação pode trafegar em HTTP aberto. */
function resolveApiBaseUrl(value) {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error("Defina EXPO_PUBLIC_API_URL com https://HOST:PORTA.");
  }
  const normalized = value.trim().replace(/\/+$/, "");
  let url;
  try { url = new URL(normalized); }
  catch (_) { throw new Error("EXPO_PUBLIC_API_URL é inválida."); }
  if (url.protocol !== "https:" || !url.hostname || url.username || url.password ||
      url.pathname !== "/" || url.search || url.hash) {
    throw new Error("EXPO_PUBLIC_API_URL exige HTTPS e apenas origem, sem credenciais ou caminhos.");
  }
  return normalized;
}
module.exports = { resolveApiBaseUrl };

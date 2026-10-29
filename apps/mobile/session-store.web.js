// Apenas para desenvolvimento Web. Não use sessionStorage para sessões bancárias reais.
const fallback = new Map();

function browserStorage() {
  try {
    if (typeof window !== "undefined" && window.sessionStorage) return window.sessionStorage;
  } catch (_) {
    // Navegadores em modo restrito podem bloquear o acesso ao armazenamento.
  }
  return null;
}

export async function getItemAsync(key) {
  const storage = browserStorage();
  if (storage) {
    try { return storage.getItem(key); } catch (_) { /* usa fallback da aba */ }
  }
  return fallback.has(key) ? fallback.get(key) : null;
}

export async function setItemAsync(key, value) {
  const storage = browserStorage();
  if (storage) {
    try { storage.setItem(key, String(value)); return; } catch (_) { /* usa fallback da aba */ }
  }
  fallback.set(key, String(value));
}

export async function deleteItemAsync(key) {
  const storage = browserStorage();
  if (storage) {
    try { storage.removeItem(key); } catch (_) { /* limpa fallback da aba */ }
  }
  fallback.delete(key);
}

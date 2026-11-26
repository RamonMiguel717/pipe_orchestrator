/**
 * Guarda do token de acesso (localStorage "pipeorc.token") com assinatura para o React.
 * Fluxo: `pipeorc ui` abre a interface em /#token=…; o token é salvo e o hash removido da URL.
 */

export const TOKEN_STORAGE_KEY = "pipeorc.token";

type Listener = () => void;

const listeners = new Set<Listener>();
let cachedToken: string | null | undefined;
let lastAuthError = false;

function readStorage(): string | null {
  try {
    const value = window.localStorage.getItem(TOKEN_STORAGE_KEY);
    return value && value.trim() ? value.trim() : null;
  } catch {
    return null;
  }
}

function notify(): void {
  for (const listener of listeners) listener();
}

export function getToken(): string | null {
  if (cachedToken === undefined) cachedToken = readStorage();
  return cachedToken;
}

export function setToken(token: string): void {
  const value = token.trim();
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, value);
  } catch {
    // modo privado ou armazenamento bloqueado: segue só em memória
  }
  cachedToken = value || null;
  lastAuthError = false;
  notify();
}

/** Remove o token; `becauseUnauthorized` marca que a remoção veio de um 401. */
export function clearToken(becauseUnauthorized = false): void {
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // ignora
  }
  const changed = cachedToken !== null;
  cachedToken = null;
  lastAuthError = becauseUnauthorized;
  if (changed || becauseUnauthorized) notify();
}

export function hadAuthError(): boolean {
  return lastAuthError;
}

export function subscribe(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Extrai `token` de um hash tipo "#token=XYZ" ou "#/x?token=XYZ&a=b". */
export function tokenFromHash(hash: string): string | null {
  if (!hash) return null;
  const raw = hash.startsWith("#") ? hash.slice(1) : hash;
  const query = raw.includes("?") ? raw.slice(raw.indexOf("?") + 1) : raw;
  const params = new URLSearchParams(query);
  const token = params.get("token");
  return token && token.trim() ? token.trim() : null;
}

/**
 * Deve rodar uma vez, antes de renderizar: se a URL trouxer #token=…, salva e limpa o hash.
 * Devolve true quando um token foi consumido do hash.
 */
export function consumeTokenFromLocation(): boolean {
  const token = tokenFromHash(window.location.hash);
  if (!token) return false;
  setToken(token);
  const clean = window.location.pathname + window.location.search;
  try {
    window.history.replaceState(window.history.state, "", clean);
  } catch {
    window.location.hash = "";
  }
  return true;
}

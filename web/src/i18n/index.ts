import { pluginType } from "../graph/pluginTypes";
import { ptBR, type MessageKey } from "./pt-BR";

export type { MessageKey };

type Params = Record<string, string | number | boolean | null | undefined>;

const catalog: Record<string, string> = ptBR;

/** Resolve uma chave do catálogo pt-BR, substituindo placeholders {nome}. */
export function t(key: MessageKey, params?: Params): string {
  let text = catalog[key] ?? key;
  if (params) {
    for (const [name, value] of Object.entries(params)) {
      text = text.split(`{${name}}`).join(value == null ? "" : String(value));
    }
  }
  return text;
}

/** Verifica se uma chave existe no catálogo (útil para chaves montadas dinamicamente). */
export function hasKey(key: string): key is MessageKey {
  return Object.prototype.hasOwnProperty.call(catalog, key);
}

/** Texto de um estado de run/tarefa, com fallback para estados desconhecidos. */
export function stateLabel(state: string): string {
  const key = `state.${state}`;
  return hasKey(key) ? t(key) : t("state.unknown");
}

/** Texto de um tipo de passo da IR. */
export function typeLabel(type: string): string {
  const key = `type.${type}`;
  return hasKey(key) ? t(key) : (pluginType(type)?.label ?? type);
}

/** Texto de um gatilho de run. */
export function triggerLabel(trigger: string): string {
  const key = `trigger.${trigger}`;
  return hasKey(key) ? t(key) : trigger;
}

/** Texto de status de executor (/info). */
export function executorStatusLabel(status: string): string {
  const key = `executor.status.${status}`;
  return hasKey(key) ? t(key) : status;
}

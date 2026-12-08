/**
 * Tipos de ação de plugin conhecidos pela interface (DoR-8): chegam por `GET /action-types` e ficam
 * aqui para rótulo, cor, ícone e modelo de código. Módulo sem dependências de i18n (evita ciclo).
 */
import type { ActionTypeOut } from "../api/types";

const registry = new Map<string, ActionTypeOut>();

export function registerPluginTypes(types: readonly ActionTypeOut[]): void {
  for (const type of types) {
    if (type.plugin) registry.set(type.name, type);
  }
}

export function pluginType(name: string): ActionTypeOut | undefined {
  return registry.get(name);
}

export function pluginTypes(): ActionTypeOut[] {
  return [...registry.values()].sort((a, b) => a.name.localeCompare(b.name));
}

/** Tipo de plugin: o nome tem prefixo ("exemplo.sql"). */
export function isPluginTypeName(name: string): boolean {
  return name.includes(".");
}

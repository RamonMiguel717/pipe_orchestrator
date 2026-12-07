/** Lógica da página Operação que dá para testar sem navegador. */
import type { PipelineOut, SystemAction } from "../api/types";

/**
 * O "Copiar como caminho" do Windows põe o caminho entre aspas; o servidor também as ignora, mas tirar aqui
 * deixa o campo e a lista de arquivos conhecidos comparáveis.
 */
export function cleanPath(text: string): string {
  let value = text.trim();
  while (value.length >= 2 && /^["']/.test(value) && value.at(-1) === value[0]) {
    value = value.slice(1, -1).trim();
  }
  return value;
}

export interface SourceFile {
  path: string;
  pipelines: string[];
}

/** Arquivos de onde as pipelines registradas vieram, um por arquivo, com as pipelines de cada um. */
export function sourceFiles(pipelines: PipelineOut[]): SourceFile[] {
  const byPath = new Map<string, string[]>();
  for (const pipeline of pipelines) {
    if (!pipeline.source_path) continue;
    const names = byPath.get(pipeline.source_path) ?? [];
    names.push(pipeline.name);
    byPath.set(pipeline.source_path, names);
  }
  return [...byPath.entries()]
    .map(([path, names]) => ({ path, pipelines: names.sort((a, b) => a.localeCompare(b)) }))
    .sort((a, b) => a.path.localeCompare(b.path));
}

/** Só o nome do arquivo, para rótulos curtos (aceita \ e /). */
export function fileName(path: string): string {
  return path.split(/[\\/]/).filter(Boolean).at(-1) ?? path;
}

/** Resposta de uma sondagem ao servidor enquanto ele para ou reinicia. */
export type Probe = { ok: true; bootId: string } | { ok: false };

export type WaitOutcome = "waiting" | "back" | "stopped";

/**
 * O que uma sondagem diz sobre a operação em andamento.
 * - respondeu com outro `boot_id`: é um servidor novo, a operação terminou ("back");
 * - não respondeu: se o pedido foi parar, pronto ("stopped"); senão ainda está voltando;
 * - respondeu com o mesmo `boot_id`: é o servidor antigo, ainda de saída.
 */
export function waitOutcome(action: SystemAction, oldBootId: string, probe: Probe): WaitOutcome {
  if (probe.ok) return probe.bootId !== oldBootId ? "back" : "waiting";
  return action === "stop" ? "stopped" : "waiting";
}

/** A partir de quando a espera deixa de ser normal e a tela passa a orientar (ms). */
export const SLOW_AFTER_MS: Record<SystemAction, number> = {
  stop: 20_000,
  restart: 60_000,
  update: 10 * 60_000,
};

export function isSlow(action: SystemAction, elapsedMs: number): boolean {
  return elapsedMs > SLOW_AFTER_MS[action];
}

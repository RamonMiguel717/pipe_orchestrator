// @vitest-environment node
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { executorStatusLabel, stateLabel, t, triggerLabel, typeLabel } from "../src/i18n";
import { ptBR } from "../src/i18n/pt-BR";

// vitest roda a partir de web/ (raiz do vite.config.ts)
const SRC_DIR = resolve(process.cwd(), "src");

function walk(dir: string, out: string[] = []): string[] {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) walk(full, out);
    else if (/\.(ts|tsx)$/.test(entry) && !entry.endsWith(".d.ts")) out.push(full);
  }
  return out;
}

/** Chaves literais usadas em t("...") em todo o código-fonte. */
function usedKeys(): Map<string, string[]> {
  const found = new Map<string, string[]>();
  const pattern = /\bt\(\s*(["'`])([^"'`]+)\1/g;
  for (const file of walk(SRC_DIR)) {
    const text = readFileSync(file, "utf8");
    for (const match of text.matchAll(pattern)) {
      const key = match[2]!;
      const files = found.get(key) ?? [];
      files.push(file);
      found.set(key, files);
    }
  }
  return found;
}

describe("catálogo pt-BR", () => {
  it("contém todas as chaves usadas via t() no código", () => {
    const used = usedKeys();
    expect(used.size).toBeGreaterThan(50);
    const missing = [...used.keys()].filter((key) => !(key in ptBR));
    expect(missing, `chaves ausentes no catálogo: ${missing.join(", ")}`).toEqual([]);
  });

  it("não tem textos vazios", () => {
    for (const [key, value] of Object.entries(ptBR)) {
      expect(value.trim(), `texto vazio em ${key}`).not.toBe("");
    }
  });

  it("cobre todos os estados, tipos de passo e status de executor conhecidos", () => {
    for (const state of ["PENDING", "QUEUED", "RUNNING", "RETRY_WAIT", "SUCCESS", "FAILED", "SKIPPED", "CANCELLED"]) {
      expect(`state.${state}` in ptBR, `state.${state}`).toBe(true);
    }
    for (const type of ["step", "test", "extract", "transform", "load", "notify", "container", "branch", "wait"]) {
      expect(`type.${type}` in ptBR, `type.${type}`).toBe(true);
    }
    for (const status of ["ready", "not_running", "not_installed", "unknown"]) {
      expect(`executor.status.${status}` in ptBR, `executor.status.${status}`).toBe(true);
    }
  });

  it("t() substitui placeholders e mantém o texto em pt-BR", () => {
    expect(t("pipelines.version", { number: 3 })).toBe("v3");
    expect(t("run.tasks.attempt", { current: 1, max: 3 })).toBe("1/3");
    expect(t("footer.version", { version: "0.1.0" })).toContain("0.1.0");
    expect(t("action.run")).toBe("Executar");
  });

  it("rótulos dinâmicos têm fallback seguro", () => {
    expect(stateLabel("SUCCESS")).toBe("Sucesso");
    expect(stateLabel("NOPE")).toBe(t("state.unknown"));
    expect(typeLabel("extract")).toBe("extração");
    expect(typeLabel("mystery")).toBe("mystery");
    expect(triggerLabel("api")).toBe("API");
    expect(executorStatusLabel("ready")).toBe("pronto");
  });
});

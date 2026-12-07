import { describe, expect, it } from "vitest";
import type { PipelineOut } from "../src/api/types";
import { cleanPath, fileName, isSlow, sourceFiles, waitOutcome } from "../src/utils/operations";

function pipeline(name: string, source_path: string | null): PipelineOut {
  return {
    id: name,
    name,
    description: "",
    source_kind: "tags",
    created_at: null,
    updated_at: null,
    latest_version: 1,
    schedule: null,
    params: {},
    max_parallel_runs: 1,
    schedules_enabled: 0,
    next_fire_at: null,
    source_path,
  };
}

describe("cleanPath", () => {
  it("tira espaços e as aspas do 'Copiar como caminho' do Windows", () => {
    expect(cleanPath('  "C:\\projetos\\vendas\\etl.py"  ')).toBe("C:\\projetos\\vendas\\etl.py");
    expect(cleanPath("'/home/ana/etl.py'")).toBe("/home/ana/etl.py");
    expect(cleanPath('"" C:\\a.py ""')).toBe("C:\\a.py");
  });

  it("não mexe em aspas que fazem parte do caminho", () => {
    expect(cleanPath('C:\\pasta "nova"\\etl.py')).toBe('C:\\pasta "nova"\\etl.py');
    expect(cleanPath('"C:\\a.py')).toBe('"C:\\a.py');
    expect(cleanPath("")).toBe("");
  });
});

describe("sourceFiles", () => {
  it("agrupa as pipelines pelo arquivo de origem, em ordem", () => {
    const files = sourceFiles([
      pipeline("previa", "C:\\p\\recorrencia.py"),
      pipeline("etl_vendas", "C:\\p\\etl.py"),
      pipeline("analise", "C:\\p\\recorrencia.py"),
      pipeline("montada_no_construtor", null),
    ]);
    expect(files).toEqual([
      { path: "C:\\p\\etl.py", pipelines: ["etl_vendas"] },
      { path: "C:\\p\\recorrencia.py", pipelines: ["analise", "previa"] },
    ]);
  });
});

describe("fileName", () => {
  it("aceita as duas barras", () => {
    expect(fileName("C:\\p\\recorrencia.py")).toBe("recorrencia.py");
    expect(fileName("/home/ana/etl.py")).toBe("etl.py");
    expect(fileName("etl.py")).toBe("etl.py");
  });
});

describe("waitOutcome", () => {
  it("reiniciar: só termina quando responde um servidor novo", () => {
    expect(waitOutcome("restart", "antigo", { ok: true, bootId: "antigo" })).toBe("waiting");
    expect(waitOutcome("restart", "antigo", { ok: false })).toBe("waiting");
    expect(waitOutcome("restart", "antigo", { ok: true, bootId: "novo" })).toBe("back");
    expect(waitOutcome("update", "antigo", { ok: false })).toBe("waiting");
  });

  it("parar: termina quando o servidor deixa de responder", () => {
    expect(waitOutcome("stop", "antigo", { ok: true, bootId: "antigo" })).toBe("waiting");
    expect(waitOutcome("stop", "antigo", { ok: false })).toBe("stopped");
    // alguém religou o servidor enquanto a tela esperava
    expect(waitOutcome("stop", "antigo", { ok: true, bootId: "novo" })).toBe("back");
  });
});

describe("isSlow", () => {
  it("a atualização tem muito mais folga que o reinício", () => {
    expect(isSlow("restart", 30_000)).toBe(false);
    expect(isSlow("restart", 61_000)).toBe(true);
    expect(isSlow("update", 5 * 60_000)).toBe(false);
    expect(isSlow("update", 11 * 60_000)).toBe(true);
  });
});

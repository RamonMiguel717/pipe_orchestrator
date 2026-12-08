/** S4-08, S4-09, S4-10, S4-06 — construtor: `wait` e `branch` com configuração própria e tipos de plugin na paleta. */
import { describe, expect, it } from "vitest";
import { registerPluginTypes } from "../src/graph/pluginTypes";
import { taskTypeStyle } from "../src/graph/taskTypes";
import { typeLabel } from "../src/i18n";
import {
  blockToTask,
  codeTemplate,
  directDependents,
  draftToIr,
  irToDraft,
  newBlock,
  removeBlock,
  renameBlock,
  uniqueName,
  type Block,
  type PipelineDraft,
} from "../src/builder/model";
import { validateDraft } from "../src/builder/validate";

function block(id: string, extra: Partial<Block> = {}): Block {
  return {
    id,
    type: "step",
    source: `def ${id}():\n    return 1\n`,
    inputs: {},
    after: [],
    retries: 0,
    timeoutS: null,
    executor: { kind: "local" },
    params: {},
    ...extra,
  };
}

function draft(blocks: Block[]): PipelineDraft {
  return { name: "p", description: "", schedule: "", blocks };
}

const decide = block("decidir", { type: "branch", source: "def decidir():\n    return True\n" });
const yes = block("sim", { after: ["decidir"] });
const no = block("nao", { after: ["decidir"] });

describe("wait e branch na IR", () => {
  it("só emite wait/branch quando configurados (mesma IR das tags sem opções)", () => {
    const plain = blockToTask([decide, yes, no], decide);
    expect("branch" in plain).toBe(false);
    const waiting = blockToTask([], block("esperar", { type: "wait" }));
    expect("wait" in waiting).toBe(false);
  });

  it("emite a configuração e volta igual ao reler a IR", () => {
    const configured = { ...decide, branch: { on_true: ["sim"], on_false: ["nao"] } };
    const waiter = block("esperar", { type: "wait", wait: { interval_s: 5, max_wait_s: 30 } });
    const d = draft([configured, yes, no, waiter]);
    const ir = draftToIr(d);
    expect(ir.tasks.find((t) => t.id === "decidir")?.branch).toEqual({ on_true: ["sim"], on_false: ["nao"] });
    expect(ir.tasks.find((t) => t.id === "esperar")?.wait).toEqual({ interval_s: 5, max_wait_s: 30 });
    const back = irToDraft(ir);
    expect(back.blocks.find((b) => b.id === "decidir")?.branch).toEqual(configured.branch);
    expect(back.blocks.find((b) => b.id === "esperar")?.wait).toEqual(waiter.wait);
  });

  it("wait/branch em bloco de outro tipo não vão para a IR", () => {
    const task = blockToTask([], block("x", { wait: { interval_s: 1, max_wait_s: 1 } }));
    expect("wait" in task).toBe(false);
  });

  it("renomear e remover blocos atualizam os ramos", () => {
    const configured = { ...decide, branch: { on_true: ["sim"], on_false: ["nao"] } };
    const renamed = renameBlock([configured, yes, no], "sim", "aprovado");
    expect(renamed.find((b) => b.id === "decidir")?.branch).toEqual({ on_true: ["aprovado"], on_false: ["nao"] });
    const removed = removeBlock(renamed, "nao");
    expect(removed.find((b) => b.id === "decidir")?.branch).toEqual({ on_true: ["aprovado"], on_false: [] });
  });

  it("dependentes diretos: dados ou ordem", () => {
    const data = block("dados", { inputs: { x: "decidir" } });
    expect(directDependents([decide, yes, data, block("solto")], "decidir").sort()).toEqual(["dados", "sim"]);
  });
});

describe("validação de wait e branch", () => {
  const messages = (d: PipelineDraft) => validateDraft(d).map((p) => p.message);

  it("espera máxima menor que o intervalo", () => {
    const w = block("esperar", { type: "wait", wait: { interval_s: 60, max_wait_s: 10 } });
    expect(messages(draft([w]))).toContain("O bloco esperar: a espera máxima não pode ser menor que o intervalo.");
  });

  it("ramo que não depende do branch e bloco nos dois ramos", () => {
    const configured = { ...decide, branch: { on_true: ["sim", "solto"], on_false: ["sim"] } };
    const msgs = messages(draft([configured, yes, block("solto")]));
    expect(msgs).toContain("O bloco decidir: o ramo solto não depende dele. Ligue solto depois de decidir.");
    expect(msgs).toContain("O bloco decidir: sim está nos dois ramos; escolha um.");
  });

  it("branch configurado certo não gera problema", () => {
    const configured = { ...decide, branch: { on_true: ["sim"], on_false: ["nao"] } };
    expect(validateDraft(draft([configured, yes, no]))).toEqual([]);
  });
});

describe("tipos de plugin", () => {
  registerPluginTypes([
    { name: "decidir", plugin: null, label: null, description: null, icon: null, color: null, code_template: null },
    {
      name: "exemplo.sql",
      plugin: "pipeorc-exemplo",
      label: "Consulta SQL",
      description: "Roda SQL num SQLite",
      icon: "database",
      color: "#0e7490",
      code_template: 'def {nome}():\n    return "select 1"\n',
    },
  ]);

  it("rótulo, cor e modelo de código vêm do servidor", () => {
    expect(typeLabel("exemplo.sql")).toBe("Consulta SQL");
    expect(taskTypeStyle("exemplo.sql").accent).toBe("#0e7490");
    expect(codeTemplate("exemplo.sql", "vendas")).toBe('def vendas():\n    return "select 1"\n');
    expect(uniqueName("exemplo.sql", ["sql"])).toBe("sql_2");
    const b = newBlock("exemplo.sql", []);
    expect(b.id).toBe("sql");
    expect(b.source.startsWith("def sql():")).toBe(true);
  });

  it("tipo de plugin desconhecido cai no visual do passo comum", () => {
    expect(typeLabel("outro.tipo")).toBe("outro.tipo");
    expect(taskTypeStyle("outro.tipo")).toEqual(taskTypeStyle("step"));
  });

  it("executor de plugin é preservado ao ir e voltar da IR", () => {
    const b = block("x", { executor: { kind: "exemplo.remoto", config: { fila: "a" } } });
    const ir = draftToIr(draft([b]));
    expect(ir.tasks[0]?.executor).toEqual({ kind: "exemplo.remoto", config: { fila: "a" } });
    expect(irToDraft(ir).blocks[0]?.executor).toEqual({ kind: "exemplo.remoto", config: { fila: "a" } });
  });
});

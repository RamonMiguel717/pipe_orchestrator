/**
 * Modelo do construtor de blocos (Sprint 3): a pipeline em edição e a conversão de/para a IR.
 *
 * DoR-2: o nome do bloco é o id da tarefa e o nome da função no código.
 * DoR-3: a posição dos blocos não vai para a IR (o desenho é automático).
 * DoR-5: um bloco adicionado depois de um `test` espera por ele (ligação de ordem, desligável).
 * Sprint 4: `wait` e `branch` ganham configuração própria (Emenda 2 do ADR-0005) e os tipos de
 * plugin entram na paleta com o modelo de código do servidor (DoR-8).
 */
import type { ActionType, BranchConfig, ExecutorSpec, IRTask, PipelineIR, WaitConfig } from "../api/types";
import { pluginType } from "../graph/pluginTypes";

/** Nome de bloco: letras, números e `_`, começando por letra ou `_` (o mesmo padrão da IR). */
export const BLOCK_NAME_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;
/** Nome de pipeline (o mesmo padrão da IR). */
export const PIPELINE_NAME_RE = /^[A-Za-z0-9_-]+$/;
/** DoR-6: limites, iguais aos do servidor (pipeorc/ir/inline.py). */
export const MAX_BLOCK_BYTES = 64 * 1024;
export const MAX_BLOCKS = 100;

/** Ordem da paleta: o caminho comum primeiro; `branch` e `wait` por último; depois os tipos de plugin. */
export const PALETTE_TYPES: ActionType[] = [
  "extract",
  "test",
  "transform",
  "load",
  "notify",
  "step",
  "container",
  "branch",
  "wait",
];
/** Padrões do passo `wait` quando o bloco não define (iguais aos do servidor, pipeorc/ir/models.py). */
export const WAIT_DEFAULT_INTERVAL_S = 60;
export const WAIT_DEFAULT_MAX_S = 3600;

export const CONTAINER_IMAGE = "alpine:3.20";
export const CONTAINER_COMMAND = 'echo "olá do contêiner"';

export interface Block {
  /** Nome do bloco = id da tarefa = nome da função. */
  id: string;
  type: ActionType;
  /** Código Python do bloco (vazio no `container`). */
  source: string;
  /** parâmetro → bloco de onde vem o valor (ligação de dados). */
  inputs: Record<string, string>;
  /** blocos que precisam terminar antes (ligação de ordem, tracejada). */
  after: string[];
  retries: number;
  timeoutS: number | null;
  executor: ExecutorSpec;
  /** valores literais dos parâmetros (e `command` do contêiner). */
  params: Record<string, unknown>;
  /** `wait`: intervalo e espera máxima; null = padrões do servidor. */
  wait?: WaitConfig | null;
  /** `branch`: ramos para True/False; null = a função devolve o nome do bloco que segue. */
  branch?: BranchConfig | null;
}

export interface PipelineDraft {
  name: string;
  description: string;
  /** Expressão cron; vazio = sem agendamento. */
  schedule: string;
  blocks: Block[];
}

export function emptyDraft(): PipelineDraft {
  return { name: "", description: "", schedule: "", blocks: [] };
}

/** Nome-base de cada tipo ao sair da paleta (vira `extrair`, `extrair_2`...). */
const BASE_NAMES: Record<string, string> = {
  extract: "extrair",
  test: "testar",
  transform: "transformar",
  load: "carregar",
  notify: "notificar",
  step: "passo",
  container: "conteiner",
  branch: "ramificar",
  wait: "esperar",
};

export function uniqueName(type: ActionType, taken: Iterable<string>): string {
  const used = new Set(taken);
  // tipo de plugin: o nome depois do prefixo ("exemplo.sql" → sql)
  const base = BASE_NAMES[type] ?? (type.includes(".") ? type.slice(type.indexOf(".") + 1) : "bloco");
  if (!used.has(base)) return base;
  for (let n = 2; ; n += 1) {
    const candidate = `${base}_${n}`;
    if (!used.has(candidate)) return candidate;
  }
}

/** Modelos de código por tipo (docs/03-criterios-aceite/sprint-3.md, "Modelos de código por tipo"). */
export function codeTemplate(type: ActionType, name: string): string {
  const plugin = pluginType(type);
  if (plugin?.code_template) return plugin.code_template.split("{nome}").join(name);
  switch (type) {
    case "extract":
      return [
        `def ${name}():`,
        `    """Lê os dados da origem (arquivo, banco, API) e devolve o que os próximos blocos usam.`,
        `    Use caminhos completos, como C:/dados/vendas.csv."""`,
        `    dados = []`,
        `    return dados`,
        ``,
      ].join("\n");
    case "test":
      return [
        `def ${name}(dados):`,
        `    """Portão: se uma verificação falhar, os blocos depois dele não rodam."""`,
        `    assert dados, "nenhum dado recebido"`,
        ``,
      ].join("\n");
    case "transform":
      return [
        `def ${name}(dados):`,
        `    """Transforma os dados recebidos e devolve o resultado."""`,
        `    resultado = dados`,
        `    return resultado`,
        ``,
      ].join("\n");
    case "load":
      return [
        `def ${name}(dados):`,
        `    """Grava os dados no destino (arquivo, banco, API).`,
        `    Devolva o que quiser ver no run, como o caminho gravado ou a quantidade de linhas."""`,
        `    return len(dados)`,
        ``,
      ].join("\n");
    case "notify":
      return [
        `def ${name}():`,
        `    """Avisa que a pipeline terminou. Ligue por ordem (tracejado) ao bloco que precisa terminar antes."""`,
        `    print("pipeline concluída")`,
        ``,
      ].join("\n");
    case "branch":
      return [
        `def ${name}(dados):`,
        `    """Escolhe o caminho: devolva o nome do bloco que segue (os outros ramos são pulados).`,
        `    Ou devolva True/False e escolha os blocos de cada caso nas propriedades."""`,
        `    return "nome_do_bloco"`,
        ``,
      ].join("\n");
    case "wait":
      return [
        `def ${name}():`,
        `    """Espera uma condição: roda de novo a cada intervalo até devolver True (ou estourar a espera máxima)."""`,
        `    import os`,
        `    return os.path.exists("C:/dados/pronto.txt")`,
        ``,
      ].join("\n");
    case "container":
      return "";
    case "step":
    default:
      return [
        `def ${name}(entrada):`,
        `    """Passo genérico: recebe o que veio do bloco ligado e devolve o resultado."""`,
        `    return entrada`,
        ``,
      ].join("\n");
  }
}

/** Todos os blocos de que `id` depende, direta ou indiretamente (dados e ordem). */
export function ancestorsOf(blocks: readonly Block[], id: string): Set<string> {
  const byId = new Map(blocks.map((b) => [b.id, b]));
  const seen = new Set<string>();
  const stack = [id];
  while (stack.length > 0) {
    const current = byId.get(stack.pop()!);
    if (!current) continue;
    for (const dep of [...Object.values(current.inputs), ...current.after]) {
      if (!seen.has(dep) && dep !== id) {
        seen.add(dep);
        stack.push(dep);
      }
    }
  }
  return seen;
}

/** Portões (blocos `test`) que um bloco novo deve esperar: os que não são ancestrais de outro portão. */
export function gatesFor(blocks: readonly Block[]): string[] {
  const gates = blocks.filter((b) => b.type === "test").map((b) => b.id);
  return gates.filter((g) => !gates.some((other) => other !== g && ancestorsOf(blocks, other).has(g)));
}

export function newBlock(type: ActionType, blocks: readonly Block[]): Block {
  const id = uniqueName(
    type,
    blocks.map((b) => b.id),
  );
  const container = type === "container";
  return {
    id,
    type,
    source: codeTemplate(type, id),
    inputs: {},
    after: gatesFor(blocks),
    retries: 0,
    timeoutS: null,
    executor: container ? { kind: "docker", image: CONTAINER_IMAGE, env: {} } : { kind: "local" },
    params: container ? { command: CONTAINER_COMMAND } : {},
  };
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Troca o nome da função do bloco na linha `def` do nível de cima (DoR-2). */
export function renameFunction(source: string, from: string, to: string): string {
  const re = new RegExp(`^((?:async[ \\t]+)?def[ \\t]+)${escapeRegExp(from)}(?=[ \\t]*\\()`, "m");
  return source.replace(re, `$1${to}`);
}

function mapBranch(
  branch: BranchConfig | null | undefined,
  fn: (ids: string[]) => string[],
): BranchConfig | null | undefined {
  return branch ? { on_true: fn(branch.on_true), on_false: fn(branch.on_false) } : branch;
}

/** Renomeia um bloco: código, ligações de dados e de ordem e os ramos dos `branch`. */
export function renameBlock(blocks: readonly Block[], from: string, to: string): Block[] {
  return blocks.map((b) => {
    const inputs = Object.fromEntries(Object.entries(b.inputs).map(([p, src]) => [p, src === from ? to : src]));
    const after = b.after.map((a) => (a === from ? to : a));
    const branch = mapBranch(b.branch, (ids) => ids.map((id) => (id === from ? to : id)));
    const renamed = b.branch === undefined ? { ...b, inputs, after } : { ...b, inputs, after, branch };
    if (b.id !== from) return renamed;
    return { ...renamed, id: to, source: renameFunction(b.source, from, to) };
  });
}

/** Blocos que dependem diretamente de `id` (dados ou ordem): os únicos que um `branch` pode escolher. */
export function directDependents(blocks: readonly Block[], id: string): string[] {
  return blocks.filter((b) => Object.values(b.inputs).includes(id) || b.after.includes(id)).map((b) => b.id);
}

/** Remove um bloco e as ligações que chegavam a ele. */
export function removeBlock(blocks: readonly Block[], id: string): Block[] {
  return blocks
    .filter((b) => b.id !== id)
    .map((b) => {
      const next = {
        ...b,
        inputs: Object.fromEntries(Object.entries(b.inputs).filter(([, src]) => src !== id)),
        after: b.after.filter((a) => a !== id),
      };
      return b.branch ? { ...next, branch: mapBranch(b.branch, (ids) => ids.filter((x) => x !== id)) } : next;
    });
}

/**
 * Ligações de ordem que os dados já garantem saem da IR, como nas tags (I6, redução transitiva):
 * assim a mesma pipeline gera a mesma IR pelos dois caminhos (S3-12).
 */
export function reducedAfter(blocks: readonly Block[], block: Block): string[] {
  const known = new Set(blocks.map((b) => b.id));
  const implied = new Set<string>();
  for (const upstream of Object.values(block.inputs)) {
    implied.add(upstream);
    for (const a of ancestorsOf(blocks, upstream)) implied.add(a);
  }
  const after = [...new Set(block.after)].filter((a) => known.has(a) && !implied.has(a) && a !== block.id);
  return after.filter((a) => !after.some((other) => other !== a && ancestorsOf(blocks, other).has(a)));
}

export function blockToTask(blocks: readonly Block[], block: Block): IRTask {
  const container = block.type === "container";
  const executor: ExecutorSpec =
    block.executor.kind === "docker"
      ? { kind: "docker", image: block.executor.image.trim(), env: { ...(block.executor.env ?? {}) } }
      : block.executor.kind === "local"
        ? { kind: "local" }
        : { ...block.executor }; // executor de plugin: o construtor não edita, mas preserva
  return {
    id: block.id,
    type: block.type,
    inputs: { ...block.inputs },
    after: reducedAfter(blocks, block),
    retries: block.retries,
    timeout_s: block.timeoutS,
    params: { ...block.params },
    executor,
    code: container ? null : { kind: "inline", language: "python", source: block.source, entrypoint: block.id },
    // só aparecem quando configurados: a IR (e o hash) fica igual à das tags sem opções
    ...(block.type === "wait" && block.wait ? { wait: { ...block.wait } } : {}),
    ...(block.type === "branch" && block.branch
      ? { branch: { on_true: [...block.branch.on_true], on_false: [...block.branch.on_false] } }
      : {}),
  };
}

/** Pipeline do construtor → IR com `source.kind = builder` e `code.kind = inline` (S3-08). */
export function draftToIr(draft: PipelineDraft): PipelineIR {
  const cron = draft.schedule.trim();
  return {
    ir_version: "0.1",
    pipeline: {
      name: draft.name.trim(),
      description: draft.description.trim(),
      version: null,
      schedule: cron ? { cron } : null,
      params: {},
      source: { kind: "builder" },
    },
    tasks: draft.blocks.map((b) => blockToTask(draft.blocks, b)),
  };
}

function inlineSource(code: unknown): string {
  if (code && typeof code === "object" && (code as { kind?: unknown }).kind === "inline") {
    const source = (code as { source?: unknown }).source;
    return typeof source === "string" ? source : "";
  }
  return "";
}

/** IR → pipeline do construtor (para editar uma pipeline do construtor ou mostrar uma de código). */
export function irToDraft(ir: PipelineIR): PipelineDraft {
  return {
    name: ir.pipeline.name,
    description: ir.pipeline.description ?? "",
    schedule: ir.pipeline.schedule?.cron ?? "",
    blocks: ir.tasks.map((task) => ({
      id: task.id,
      type: task.type,
      source: inlineSource(task.code),
      inputs: { ...(task.inputs ?? {}) },
      after: [...(task.after ?? [])],
      retries: task.retries ?? 0,
      timeoutS: task.timeout_s ?? null,
      executor:
        task.executor.kind === "docker"
          ? { kind: "docker", image: task.executor.image, env: { ...(task.executor.env ?? {}) } }
          : task.executor.kind === "local"
            ? { kind: "local" }
            : { ...task.executor },
      params: { ...(task.params ?? {}) },
      ...(task.wait ? { wait: { ...task.wait } } : {}),
      ...(task.branch ? { branch: { on_true: [...task.branch.on_true], on_false: [...task.branch.on_false] } } : {}),
    })),
  };
}

/** Texto estável da IR, para saber se há mudanças não salvas (independe da ordem das chaves). */
export function draftFingerprint(draft: PipelineDraft): string {
  return stableStringify(draftToIr(draft));
}

export function stableStringify(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stableStringify).join(",")}]`;
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== undefined)
      .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
    return `{${entries.map(([k, v]) => `${JSON.stringify(k)}:${stableStringify(v)}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

/** Tamanho em bytes (UTF-8) do código de um bloco. */
export function byteSize(text: string): number {
  return new TextEncoder().encode(text).length;
}

/**
 * Valor digitado nas propriedades → valor do parâmetro. JSON válido vira número, lista, objeto,
 * `true`/`false`/`null`; o resto fica como texto (ex.: `${secret:SENHA}` ou um caminho).
 */
export function parseParamValue(text: string): unknown {
  const trimmed = text.trim();
  if (trimmed === "") return "";
  try {
    return JSON.parse(trimmed) as unknown;
  } catch {
    return text;
  }
}

/** Valor do parâmetro → texto do campo (o inverso de parseParamValue). */
export function formatParamValue(value: unknown): string {
  if (typeof value === "string") {
    // um texto que pareceria JSON ganha aspas para continuar texto ao reler
    try {
      JSON.parse(value);
      return JSON.stringify(value);
    } catch {
      return value;
    }
  }
  return JSON.stringify(value);
}

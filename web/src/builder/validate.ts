/**
 * Validação no cliente antes de salvar (S3-06): ciclo, parâmetro sem ligação nem valor, nome
 * duplicado, Docker sem imagem e os limites da DoR-6. Cada problema aponta o bloco.
 * O servidor confere de novo (`POST /pipelines:validate`) e é quem decide.
 */
import { t } from "../i18n";
import {
  BLOCK_NAME_RE,
  byteSize,
  directDependents,
  MAX_BLOCK_BYTES,
  MAX_BLOCKS,
  PIPELINE_NAME_RE,
  type Block,
  type PipelineDraft,
} from "./model";
import { parseSignature, type PortInfo } from "./signature";

export interface Problem {
  /** Bloco apontado (null = a pipeline toda). */
  block: string | null;
  message: string;
  /** Linha do código do bloco, quando se sabe. */
  line?: number;
}

/** Portas de entrada do bloco pela leitura local da assinatura (vazio se não deu para ler). */
export function blockPorts(block: Block): PortInfo[] {
  if (block.type === "container") return [];
  const sig = parseSignature(block.source, block.id);
  return sig.ok ? sig.ports : [];
}

/** Blocos que formam ciclo (os que sobram na ordenação topológica), em ordem alfabética. */
export function cycleBlocks(blocks: readonly Block[]): string[] {
  const ids = new Set(blocks.map((b) => b.id));
  const pending = new Map<string, Set<string>>();
  for (const b of blocks) {
    pending.set(b.id, new Set([...Object.values(b.inputs), ...b.after].filter((d) => ids.has(d) && d !== b.id)));
  }
  let progress = true;
  while (progress) {
    progress = false;
    for (const [id, deps] of pending) {
      if ([...deps].every((d) => !pending.has(d))) {
        pending.delete(id);
        progress = true;
      }
    }
  }
  return [...pending.keys()].sort();
}

/** Ligar `source` → `target` criaria um ciclo (ou é o próprio bloco)? */
export function wouldCycle(blocks: readonly Block[], source: string, target: string): boolean {
  if (source === target) return true;
  const byId = new Map(blocks.map((b) => [b.id, b]));
  // há caminho de target até source seguindo as dependências de source?
  const stack = [source];
  const seen = new Set<string>();
  while (stack.length > 0) {
    const current = byId.get(stack.pop()!);
    if (!current) continue;
    for (const dep of [...Object.values(current.inputs), ...current.after]) {
      if (dep === target) return true;
      if (!seen.has(dep)) {
        seen.add(dep);
        stack.push(dep);
      }
    }
  }
  return false;
}

/** `wait` com espera máxima menor que o intervalo; `branch` apontando para quem não depende dele. */
function checkTypeConfig(blocks: readonly Block[], block: Block): string[] {
  const out: string[] = [];
  if (block.type === "wait" && block.wait) {
    const { interval_s: interval, max_wait_s: max } = block.wait;
    if (!Number.isInteger(interval) || interval < 1 || !Number.isInteger(max) || max < 1) {
      out.push(t("builder.problem.waitInvalid", { block: block.id }));
    } else if (max < interval) {
      out.push(t("builder.problem.waitMax", { block: block.id }));
    }
  }
  if (block.type === "branch" && block.branch) {
    const deps = new Set(directDependents(blocks, block.id));
    for (const id of [...block.branch.on_true, ...block.branch.on_false]) {
      if (!deps.has(id)) out.push(t("builder.problem.branchTarget", { block: block.id, other: id }));
    }
    const both = block.branch.on_true.filter((id) => block.branch!.on_false.includes(id));
    for (const id of both) out.push(t("builder.problem.branchBoth", { block: block.id, other: id }));
  }
  return out;
}

function checkBlock(block: Block, known: Set<string>): Problem[] {
  const problems: Problem[] = [];
  const at = (message: string, line?: number): Problem => ({ block: block.id, message, line });
  const name = block.id;

  if (!BLOCK_NAME_RE.test(name)) problems.push(at(t("builder.problem.badName", { block: name })));

  for (const dep of [...Object.values(block.inputs), ...block.after]) {
    if (!known.has(dep)) problems.push(at(t("builder.problem.missingBlock", { block: name, other: dep })));
  }

  if (block.executor.kind === "docker" && !block.executor.image.trim()) {
    problems.push(at(t("builder.problem.dockerImage", { block: name })));
  }
  if (block.retries < 0 || !Number.isInteger(block.retries)) {
    problems.push(at(t("builder.problem.retries", { block: name })));
  }
  if (block.timeoutS != null && (block.timeoutS < 1 || !Number.isInteger(block.timeoutS))) {
    problems.push(at(t("builder.problem.timeout", { block: name })));
  }

  if (block.type === "container") {
    const command = block.params.command;
    if (typeof command !== "string" || !command.trim()) {
      problems.push(at(t("builder.problem.containerCommand", { block: name })));
    }
    if (block.executor.kind !== "docker") problems.push(at(t("builder.problem.containerDocker", { block: name })));
    return problems;
  }

  const size = byteSize(block.source);
  if (size > MAX_BLOCK_BYTES) {
    problems.push(
      at(t("builder.problem.tooBig", { block: name, kb: Math.round(size / 1024), limit: MAX_BLOCK_BYTES / 1024 })),
    );
    return problems;
  }
  const sig = parseSignature(block.source, name);
  if (!sig.ok) {
    const key =
      sig.reason === "varargs"
        ? "builder.problem.varargs"
        : sig.reason === "unclosed"
          ? "builder.problem.unclosed"
          : "builder.problem.noFunction";
    problems.push(at(t(key, { block: name }), sig.line));
    return problems;
  }
  const ports = new Set(sig.ports.map((p) => p.name));
  for (const port of sig.ports) {
    if (!(port.name in block.inputs) && !(port.name in block.params) && !port.hasDefault) {
      problems.push(at(t("builder.problem.unbound", { block: name, param: port.name }), sig.line));
    }
  }
  for (const param of [...new Set([...Object.keys(block.inputs), ...Object.keys(block.params)])].sort()) {
    if (!ports.has(param)) problems.push(at(t("builder.problem.unknownPort", { block: name, param }), sig.line));
  }
  return problems;
}

export function validateDraft(draft: PipelineDraft): Problem[] {
  const problems: Problem[] = [];
  const name = draft.name.trim();
  if (!name) problems.push({ block: null, message: t("builder.problem.noName") });
  else if (!PIPELINE_NAME_RE.test(name)) problems.push({ block: null, message: t("builder.problem.badPipelineName") });

  if (draft.blocks.length === 0) problems.push({ block: null, message: t("builder.problem.noBlocks") });
  if (draft.blocks.length > MAX_BLOCKS) {
    problems.push({
      block: null,
      message: t("builder.problem.tooMany", { count: draft.blocks.length, limit: MAX_BLOCKS }),
    });
  }

  const counts = new Map<string, number>();
  for (const b of draft.blocks) counts.set(b.id, (counts.get(b.id) ?? 0) + 1);
  for (const [id, count] of counts) {
    if (count > 1) problems.push({ block: id, message: t("builder.problem.duplicate", { block: id }) });
  }

  const known = new Set(draft.blocks.map((b) => b.id));
  for (const block of draft.blocks) {
    problems.push(...checkBlock(block, known));
    for (const message of checkTypeConfig(draft.blocks, block)) problems.push({ block: block.id, message });
  }

  const cycle = cycleBlocks(draft.blocks);
  if (cycle.length > 0) {
    problems.push({ block: cycle[0]!, message: t("builder.problem.cycle", { blocks: cycle.join(", ") }) });
  }
  return problems;
}

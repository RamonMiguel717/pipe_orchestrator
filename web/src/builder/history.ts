/**
 * Edição da pipeline com desfazer/refazer (DoR-8: Ctrl+Z / Ctrl+Y, até 50 passos).
 * Digitação seguida no mesmo campo (código, nome, valor) vira um passo só.
 */
import type { ActionType, ExecutorSpec } from "../api/types";
import { newBlock, removeBlock, renameBlock, stableStringify, type Block, type PipelineDraft } from "./model";

export const HISTORY_LIMIT = 50;
/** Edições no mesmo campo com menos que isto entre elas viram um passo só. */
export const MERGE_WINDOW_MS = 1200;

export interface BuilderState {
  past: PipelineDraft[];
  present: PipelineDraft;
  future: PipelineDraft[];
  /** Campo da última edição e quando ela aconteceu (para juntar digitação). */
  lastKey: string | null;
  lastAt: number;
  /** Bloco criado pela última ação "add" (a tela o seleciona). */
  added: string | null;
}

export type BuilderAction =
  | { type: "meta"; patch: Partial<Pick<PipelineDraft, "name" | "description" | "schedule">>; at?: number }
  | { type: "add"; blockType: ActionType }
  | { type: "rename"; id: string; to: string }
  | { type: "remove"; id: string }
  | { type: "code"; id: string; source: string; at?: number }
  | { type: "connect"; source: string; target: string; param: string }
  | { type: "disconnect"; target: string; param: string }
  | { type: "addAfter"; target: string; source: string }
  | { type: "removeAfter"; target: string; source: string }
  | {
      type: "props";
      id: string;
      patch: Partial<Pick<Block, "retries" | "timeoutS" | "wait" | "branch">> & { executor?: ExecutorSpec };
    }
  | { type: "param"; id: string; name: string; value: unknown; at?: number }
  | { type: "unparam"; id: string; name: string }
  | { type: "undo" }
  | { type: "redo" }
  | { type: "reset"; draft: PipelineDraft };

export function initialState(draft: PipelineDraft): BuilderState {
  return { past: [], present: draft, future: [], lastKey: null, lastAt: 0, added: null };
}

/** Mesmo conteúdo campo a campo (texto comparado direto; listas e objetos pela forma canônica). */
function sameBlock(a: Block, b: Block): boolean {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]) as Set<keyof Block>;
  for (const key of keys) {
    const x = a[key];
    const y = b[key];
    if (x === y) continue;
    if (typeof x !== "object" || typeof y !== "object" || x === null || y === null) return false;
    if (stableStringify(x) !== stableStringify(y)) return false;
  }
  return true;
}

/** Aplica `fn` ao bloco; se nada mudou, devolve o mesmo rascunho (e o histórico não ganha um passo vazio). */
function mapBlock(draft: PipelineDraft, id: string, fn: (b: Block) => Block): PipelineDraft {
  let changed = false;
  const blocks = draft.blocks.map((b) => {
    if (b.id !== id) return b;
    const next = fn(b);
    if (next === b || sameBlock(b, next)) return b;
    changed = true;
    return next;
  });
  return changed ? { ...draft, blocks } : draft;
}

function without<T>(record: Record<string, T>, key: string): Record<string, T> {
  const copy = { ...record };
  delete copy[key];
  return copy;
}

/** A pipeline depois da ação (null = a ação não muda nada). */
function apply(draft: PipelineDraft, action: BuilderAction): PipelineDraft | null {
  switch (action.type) {
    case "meta":
      return { ...draft, ...action.patch };
    case "add":
      return { ...draft, blocks: [...draft.blocks, newBlock(action.blockType, draft.blocks)] };
    case "rename":
      if (action.id === action.to) return null;
      return { ...draft, blocks: renameBlock(draft.blocks, action.id, action.to) };
    case "remove":
      return { ...draft, blocks: removeBlock(draft.blocks, action.id) };
    case "code":
      return mapBlock(draft, action.id, (b) => (b.source === action.source ? b : { ...b, source: action.source }));
    case "connect":
      return mapBlock(draft, action.target, (b) => ({
        ...b,
        inputs: { ...b.inputs, [action.param]: action.source },
        // a ligação de dados já ordena; o valor literal do parâmetro deixa de valer
        params: without(b.params, action.param),
      }));
    case "disconnect":
      return mapBlock(draft, action.target, (b) => ({ ...b, inputs: without(b.inputs, action.param) }));
    case "addAfter":
      return mapBlock(draft, action.target, (b) =>
        b.after.includes(action.source) ? b : { ...b, after: [...b.after, action.source] },
      );
    case "removeAfter":
      return mapBlock(draft, action.target, (b) => ({ ...b, after: b.after.filter((a) => a !== action.source) }));
    case "props":
      return mapBlock(draft, action.id, (b) => ({ ...b, ...action.patch }));
    case "param":
      return mapBlock(draft, action.id, (b) => ({
        ...b,
        params: { ...b.params, [action.name]: action.value },
        inputs: without(b.inputs, action.name),
      }));
    case "unparam":
      return mapBlock(draft, action.id, (b) => ({ ...b, params: without(b.params, action.name) }));
    default:
      return null;
  }
}

function mergeKey(action: BuilderAction): string | null {
  switch (action.type) {
    case "meta":
      return `meta:${Object.keys(action.patch).sort().join(",")}`;
    case "code":
      return `code:${action.id}`;
    case "param":
      return `param:${action.id}:${action.name}`;
    default:
      return null;
  }
}

export function builderReducer(state: BuilderState, action: BuilderAction): BuilderState {
  if (action.type === "undo") {
    const previous = state.past[state.past.length - 1];
    if (!previous) return state;
    return {
      ...state,
      past: state.past.slice(0, -1),
      present: previous,
      future: [state.present, ...state.future],
      lastKey: null,
      added: null,
    };
  }
  if (action.type === "redo") {
    const next = state.future[0];
    if (!next) return state;
    return {
      ...state,
      past: [...state.past, state.present].slice(-HISTORY_LIMIT),
      present: next,
      future: state.future.slice(1),
      lastKey: null,
      added: null,
    };
  }
  if (action.type === "reset") return initialState(action.draft);

  const next = apply(state.present, action);
  if (next === null || next === state.present) return state;
  const key = mergeKey(action);
  const at = ("at" in action && action.at) || Date.now();
  const merge = key !== null && key === state.lastKey && at - state.lastAt < MERGE_WINDOW_MS;
  const added = action.type === "add" ? (next.blocks[next.blocks.length - 1]?.id ?? null) : null;
  return {
    past: merge ? state.past : [...state.past, state.present].slice(-HISTORY_LIMIT),
    present: next,
    future: [],
    lastKey: key,
    lastAt: at,
    added,
  };
}

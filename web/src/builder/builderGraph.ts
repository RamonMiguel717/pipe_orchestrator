/**
 * Pipeline do construtor → nós e arestas para o React Flow, sem DOM (testável).
 * Arestas de dados ligam a saída de um bloco a um parâmetro do outro; arestas de ordem (`after`)
 * são tracejadas, e as que esperam um `test` são marcadas como portão (DoR-5).
 */
import { layoutGraph } from "../graph/layout";
import { t } from "../i18n";
import { DATA_STROKE, ORDER_DASH, ORDER_STROKE } from "../graph/transform";
import { reducedAfter, type Block, type PipelineDraft } from "./model";
import { parseSignature, type PortInfo } from "./signature";

export const BLOCK_WIDTH = 200;
const HEAD_HEIGHT = 58;
export const PORT_ROW = 24;
const FOOT_HEIGHT = 30;
export const GATE_STROKE = "#b45309";

export const OUTPUT_HANDLE = "out";
export const ORDER_HANDLE = "order";
export const portHandle = (param: string) => `in:${param}`;
export const handlePort = (handle: string | null | undefined): string | null =>
  handle && handle.startsWith("in:") ? handle.slice(3) : null;

export interface BlockNodeData extends Record<string, unknown> {
  block: Block;
  /** Portas lidas da assinatura (mais as ligações de portas que sumiram do código). */
  ports: Array<PortInfo & { orphan?: boolean }>;
  /** A assinatura não pôde ser lida (código incompleto). */
  unread: boolean;
  problems: number;
  /** Blocos `test` que este bloco espera (portões). */
  gates: string[];
  readOnly: boolean;
  /** Estado no run aberto; `BRANCH_SKIPPED` = pulado porque o branch escolheu outro ramo. */
  runState: string | null;
}

export const BRANCH_SKIPPED = "SKIPPED_BRANCH";

export interface BuilderNode {
  id: string;
  type: "block";
  position: { x: number; y: number };
  width: number;
  height: number;
  data: BlockNodeData;
  selected?: boolean;
}

export interface BuilderEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle: string;
  targetHandle: string;
  className: string;
  label?: string;
  data: { kind: "data" | "order"; param?: string; gate?: boolean };
  style: { stroke: string; strokeWidth: number; strokeDasharray?: string };
}

export function blockPortsFor(block: Block): { ports: BlockNodeData["ports"]; unread: boolean } {
  if (block.type === "container") return { ports: [], unread: false };
  const sig = parseSignature(block.source, block.id);
  const ports: BlockNodeData["ports"] = sig.ok ? [...sig.ports] : [];
  const names = new Set(ports.map((p) => p.name));
  // uma ligação para um parâmetro que saiu do código continua visível, marcada, até ser removida
  for (const param of Object.keys(block.inputs)) {
    if (!names.has(param)) ports.push({ name: param, hasDefault: false, orphan: true });
  }
  return { ports, unread: !sig.ok };
}

export function blockHeight(portCount: number): number {
  return HEAD_HEIGHT + Math.max(1, portCount) * PORT_ROW + FOOT_HEIGHT;
}

export function draftToFlow(
  draft: PipelineDraft,
  options: { problems?: Map<string, number>; readOnly?: boolean; runStates?: Map<string, string> } = {},
): { nodes: BuilderNode[]; edges: BuilderEdge[] } {
  const byId = new Map(draft.blocks.map((b) => [b.id, b]));
  const nodes: BuilderNode[] = draft.blocks.map((block) => {
    const { ports, unread } = blockPortsFor(block);
    return {
      id: block.id,
      type: "block",
      position: { x: 0, y: 0 },
      width: BLOCK_WIDTH,
      height: blockHeight(ports.length),
      data: {
        block,
        ports,
        unread,
        problems: options.problems?.get(block.id) ?? 0,
        gates: reducedAfter(draft.blocks, block).filter((a) => byId.get(a)?.type === "test"),
        readOnly: options.readOnly ?? false,
        runState: options.runStates?.get(block.id) ?? null,
      },
    };
  });
  const edges: BuilderEdge[] = [];
  for (const block of draft.blocks) {
    for (const [param, source] of Object.entries(block.inputs)) {
      if (!byId.has(source)) continue;
      edges.push({
        id: `data:${source}->${block.id}:${param}`,
        source,
        target: block.id,
        sourceHandle: OUTPUT_HANDLE,
        targetHandle: portHandle(param),
        className: "edge-data",
        data: { kind: "data", param },
        style: { stroke: DATA_STROKE, strokeWidth: 1.8 },
      });
    }
    // só as ligações de ordem que valem na IR: as que os dados já garantem não são desenhadas
    for (const source of reducedAfter(draft.blocks, block)) {
      const gate = byId.get(source)!.type === "test";
      edges.push({
        id: `order:${source}->${block.id}`,
        source,
        target: block.id,
        sourceHandle: OUTPUT_HANDLE,
        targetHandle: ORDER_HANDLE,
        className: gate ? "edge-order edge-gate" : "edge-order",
        ...(gate ? { label: t("builder.node.gate") } : {}),
        data: { kind: "order", gate },
        style: { stroke: gate ? GATE_STROKE : ORDER_STROKE, strokeWidth: 1.6, strokeDasharray: ORDER_DASH },
      });
    }
  }
  const laid = layoutGraph({ nodes, edges }, { rankSep: 64, nodeSep: 28 });
  return { nodes: laid.nodes, edges: laid.edges };
}

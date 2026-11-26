/**
 * IR → grafo (nós e arestas) independente do React Flow, para ser testável sem DOM.
 * Arestas de DADOS vêm de `inputs` (sólidas, com o nome do parâmetro);
 * arestas de ORDEM vêm de `after` (tracejadas), conforme ADR-0003.
 */
import type { ActionType, IRTask, PipelineIR } from "../api/types";

export type EdgeKind = "data" | "order";

export interface GraphNodeData extends Record<string, unknown> {
  taskId: string;
  type: ActionType;
  executorKind: "local" | "docker";
  image: string | null;
  params: Record<string, unknown>;
  retries: number;
  timeoutS: number | null;
  inputs: Record<string, string>;
  after: string[];
}

export interface GraphNode {
  id: string;
  type: "task";
  position: { x: number; y: number };
  data: GraphNodeData;
  draggable: boolean;
  selectable: boolean;
  connectable: boolean;
  width: number;
  height: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  className: "edge-data" | "edge-order";
  data: { kind: EdgeKind; param?: string };
  style: { strokeDasharray?: string; strokeWidth: number; stroke: string };
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export const NODE_WIDTH = 240;
export const NODE_HEIGHT = 112;

export const DATA_STROKE = "#475569";
export const ORDER_STROKE = "#94a3b8";
export const ORDER_DASH = "7 5";

export function taskToNode(task: IRTask): GraphNode {
  return {
    id: task.id,
    type: "task",
    position: { x: 0, y: 0 },
    draggable: false,
    selectable: true,
    connectable: false,
    width: NODE_WIDTH,
    height: NODE_HEIGHT,
    data: {
      taskId: task.id,
      type: task.type,
      executorKind: task.executor.kind,
      image: task.executor.kind === "docker" ? task.executor.image : null,
      params: task.params ?? {},
      retries: task.retries ?? 0,
      timeoutS: task.timeout_s ?? null,
      inputs: task.inputs ?? {},
      after: task.after ?? [],
    },
  };
}

export function dataEdge(upstream: string, task: string, param: string): GraphEdge {
  return {
    id: `data:${upstream}->${task}:${param}`,
    source: upstream,
    target: task,
    label: param,
    className: "edge-data",
    data: { kind: "data", param },
    style: { strokeWidth: 1.8, stroke: DATA_STROKE },
  };
}

export function orderEdge(upstream: string, task: string): GraphEdge {
  return {
    id: `order:${upstream}->${task}`,
    source: upstream,
    target: task,
    className: "edge-order",
    data: { kind: "order" },
    style: { strokeDasharray: ORDER_DASH, strokeWidth: 1.6, stroke: ORDER_STROKE },
  };
}

/** Converte a IR em nós e arestas (sem posições; ver layout.ts). */
export function irToGraph(ir: Pick<PipelineIR, "tasks">): Graph {
  const nodes = ir.tasks.map(taskToNode);
  const known = new Set(nodes.map((n) => n.id));
  const edges: GraphEdge[] = [];
  for (const task of ir.tasks) {
    for (const [param, upstream] of Object.entries(task.inputs ?? {})) {
      if (known.has(upstream)) edges.push(dataEdge(upstream, task.id, param));
    }
    for (const upstream of task.after ?? []) {
      if (known.has(upstream)) edges.push(orderEdge(upstream, task.id));
    }
  }
  return { nodes, edges };
}

/** Ordem topológica estável (empate por nome), igual à usada pelo servidor; ciclos vão para o fim. */
export function topologicalOrder(ir: Pick<PipelineIR, "tasks">): string[] {
  const pending = new Map<string, Set<string>>();
  for (const task of ir.tasks) {
    pending.set(task.id, new Set([...Object.values(task.inputs ?? {}), ...(task.after ?? [])]));
  }
  const order: string[] = [];
  while (pending.size > 0) {
    const ready = [...pending.entries()]
      .filter(([, deps]) => [...deps].every((dep) => !pending.has(dep)))
      .map(([id]) => id)
      .sort();
    if (ready.length === 0) {
      order.push(...[...pending.keys()].sort());
      break;
    }
    order.push(...ready);
    for (const id of ready) pending.delete(id);
  }
  return order;
}

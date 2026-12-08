import dagre from "@dagrejs/dagre";
import { NODE_HEIGHT, NODE_WIDTH } from "./transform";

/** O que o layout usa de um nó e de uma aresta (serve ao grafo de leitura e ao construtor). */
export interface LayoutNode {
  id: string;
  position: { x: number; y: number };
  width?: number;
  height?: number;
}
export interface LayoutEdge {
  source: string;
  target: string;
}
export interface LayoutGraph<N extends LayoutNode = LayoutNode, E extends LayoutEdge = LayoutEdge> {
  nodes: N[];
  edges: E[];
}

export interface LayoutOptions {
  direction?: "LR" | "TB";
  nodeSep?: number;
  rankSep?: number;
}

const MARGIN = 16;
const START = "__pipeorc_start__";
export type Ranker = "network-simplex" | "tight-tree" | "longest-path";
const RANKERS: Ranker[] = ["network-simplex", "tight-tree", "longest-path"];

/** Altura do quadro do grafo (D-16): acompanha o desenho, entre um mínimo e um máximo. */
export const GRAPH_MIN_HEIGHT = 240;
export const GRAPH_MAX_HEIGHT = 640;
const GRAPH_PADDING = 96; // folga para os controles de zoom e a margem do fitView

/**
 * Posiciona os nós da esquerda para a direita com dagre.
 *
 * Um nó invisível de início é ligado a todas as origens (passos sem dependências) com peso alto: assim
 * todas as origens ficam na primeira coluna, juntas, e nenhuma parece depender de algo. Como o próprio
 * dagre faz o arranjo, ele reserva espaço para as arestas que pulam colunas e evita que passem por trás
 * de outros cartões.
 *
 * D-9: a ordem dos nós dentro de cada coluna sai de uma heurística do dagre, que depende da ordem de
 * entrada e do método de ranqueamento. Em grafos largos, algumas combinações cruzam menos arestas que
 * outras; o desenho escolhido é o de menos cruzamentos (empate: o primeiro, que é o arranjo de sempre).
 */
export function layoutGraph<N extends LayoutNode, E extends LayoutEdge>(
  graph: LayoutGraph<N, E>,
  options: LayoutOptions = {},
): LayoutGraph<N, E> {
  if (graph.nodes.length === 0) return graph;
  const orders = [graph.nodes, [...graph.nodes].reverse()];
  let best: { nodes: N[]; crossings: number } | null = null;
  for (const ranker of RANKERS) {
    for (const order of orders) {
      const nodes = runDagre(graph, order, ranker, options);
      const crossings = countCrossings({ nodes, edges: graph.edges });
      if (best === null || crossings < best.crossings) best = { nodes, crossings };
      if (best.crossings === 0) return { nodes: best.nodes, edges: graph.edges };
    }
  }
  return { nodes: best!.nodes, edges: graph.edges };
}

/** Um arranjo só (exportado para os testes compararem com o escolhido). */
export function runDagre<N extends LayoutNode>(
  graph: LayoutGraph<N>,
  order: N[],
  ranker: Ranker,
  options: LayoutOptions = {},
): N[] {
  const { direction = "LR", nodeSep = 36, rankSep = 90 } = options;
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: direction, nodesep: nodeSep, ranksep: rankSep, marginx: MARGIN, marginy: MARGIN, ranker });
  g.setDefaultEdgeLabel(() => ({}));
  for (const node of order) {
    g.setNode(node.id, { width: node.width ?? NODE_WIDTH, height: node.height ?? NODE_HEIGHT });
  }
  for (const edge of graph.edges) g.setEdge(edge.source, edge.target, { weight: 1, minlen: 1 });

  const targets = new Set(graph.edges.map((e) => e.target));
  const sources = order.filter((n) => !targets.has(n.id));
  if (sources.length > 1) {
    g.setNode(START, { width: 1, height: 1 });
    for (const s of sources) g.setEdge(START, s.id, { weight: 1000, minlen: 1 });
  }
  dagre.layout(g);

  type Placed = { x: number; y: number; width: number; height: number };
  const placed = new Map(graph.nodes.map((n) => [n.id, g.node(n.id) as Placed | undefined]));
  const lefts = [...placed.values()].filter((p): p is Placed => !!p).map((p) => p.x - p.width / 2);
  const tops = [...placed.values()].filter((p): p is Placed => !!p).map((p) => p.y - p.height / 2);
  // remove o espaço do nó invisível de início
  const dx = lefts.length ? Math.min(...lefts) - MARGIN : 0;
  const dy = tops.length ? Math.min(...tops) - MARGIN : 0;

  return graph.nodes.map((node) => {
    const p = placed.get(node.id);
    if (!p) return node;
    return { ...node, position: { x: p.x - p.width / 2 - dx, y: p.y - p.height / 2 - dy } };
  });
}

type Point = { x: number; y: number };

function segments(graph: LayoutGraph): Array<{ source: string; target: string; a: Point; b: Point }> {
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));
  const out: Array<{ source: string; target: string; a: Point; b: Point }> = [];
  for (const edge of graph.edges) {
    const s = byId.get(edge.source);
    const t = byId.get(edge.target);
    if (!s || !t) continue;
    const sw = s.width ?? NODE_WIDTH;
    const sh = s.height ?? NODE_HEIGHT;
    const th = t.height ?? NODE_HEIGHT;
    out.push({
      source: edge.source,
      target: edge.target,
      a: { x: s.position.x + sw, y: s.position.y + sh / 2 },
      b: { x: t.position.x, y: t.position.y + th / 2 },
    });
  }
  return out;
}

function orientation(p: Point, q: Point, r: Point): number {
  const v = (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y);
  return Math.abs(v) < 1e-9 ? 0 : v > 0 ? 1 : -1;
}

/**
 * Quantos pares de arestas se cruzam, tratando cada aresta como o segmento da saída (lado direito) de um
 * cartão até a entrada (lado esquerdo) do outro. Arestas que dividem um cartão não contam.
 */
export function countCrossings(graph: LayoutGraph): number {
  const segs = segments(graph);
  let total = 0;
  for (let i = 0; i < segs.length; i++) {
    for (let j = i + 1; j < segs.length; j++) {
      const e = segs[i]!;
      const f = segs[j]!;
      if (e.source === f.source || e.source === f.target || e.target === f.source || e.target === f.target) {
        continue;
      }
      const o1 = orientation(e.a, e.b, f.a);
      const o2 = orientation(e.a, e.b, f.b);
      const o3 = orientation(f.a, f.b, e.a);
      const o4 = orientation(f.a, f.b, e.b);
      if (o1 !== 0 && o2 !== 0 && o3 !== 0 && o4 !== 0 && o1 !== o2 && o3 !== o4) total += 1;
    }
  }
  return total;
}

/** Altura do quadro para um desenho já posicionado (D-16). */
export function graphHeight(graph: LayoutGraph): number {
  if (graph.nodes.length === 0) return GRAPH_MIN_HEIGHT;
  const bottom = Math.max(...graph.nodes.map((n) => n.position.y + (n.height ?? NODE_HEIGHT)));
  const top = Math.min(...graph.nodes.map((n) => n.position.y));
  return Math.round(Math.min(GRAPH_MAX_HEIGHT, Math.max(GRAPH_MIN_HEIGHT, bottom - top + GRAPH_PADDING)));
}

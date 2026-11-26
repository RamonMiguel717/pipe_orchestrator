import dagre from "@dagrejs/dagre";
import { NODE_HEIGHT, NODE_WIDTH, type Graph } from "./transform";

export interface LayoutOptions {
  direction?: "LR" | "TB";
  nodeSep?: number;
  rankSep?: number;
}

const MARGIN = 16;
const START = "__pipeorc_start__";

/**
 * Posiciona os nós da esquerda para a direita com dagre.
 *
 * Um nó invisível de início é ligado a todas as origens (passos sem dependências) com peso alto: assim
 * todas as origens ficam na primeira coluna, juntas, e nenhuma parece depender de algo. Como o próprio
 * dagre faz o arranjo, ele reserva espaço para as arestas que pulam colunas e evita que passem por trás
 * de outros cartões.
 */
export function layoutGraph(graph: Graph, options: LayoutOptions = {}): Graph {
  const { direction = "LR", nodeSep = 36, rankSep = 90 } = options;
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: direction, nodesep: nodeSep, ranksep: rankSep, marginx: MARGIN, marginy: MARGIN });
  g.setDefaultEdgeLabel(() => ({}));
  for (const node of graph.nodes) {
    g.setNode(node.id, { width: node.width ?? NODE_WIDTH, height: node.height ?? NODE_HEIGHT });
  }
  for (const edge of graph.edges) g.setEdge(edge.source, edge.target, { weight: 1, minlen: 1 });

  const targets = new Set(graph.edges.map((e) => e.target));
  const sources = graph.nodes.filter((n) => !targets.has(n.id));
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

  const nodes = graph.nodes.map((node) => {
    const p = placed.get(node.id);
    if (!p) return node;
    return { ...node, position: { x: p.x - p.width / 2 - dx, y: p.y - p.height / 2 - dy } };
  });
  return { nodes, edges: graph.edges };
}

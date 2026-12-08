import { describe, expect, it } from "vitest";
import type { PipelineIR } from "../src/api/types";
import {
  countCrossings,
  GRAPH_MAX_HEIGHT,
  GRAPH_MIN_HEIGHT,
  graphHeight,
  layoutGraph,
  runDagre,
} from "../src/graph/layout";
import { TASK_TYPES, TASK_TYPE_STYLES } from "../src/graph/taskTypes";
import { irToGraph, topologicalOrder } from "../src/graph/transform";

/** IR equivalente a exemplos/etl_vendas.py (sem `code`). */
const etl: PipelineIR = {
  ir_version: "0.1",
  pipeline: {
    name: "etl_vendas",
    description: "Extrai vendas e clientes, valida, transforma e carrega o resumo.",
    schedule: { cron: "0 6 * * *" },
    params: { tabela: "vendas_resumo_diario" },
    source: { kind: "tags", module: "etl_vendas", path: "exemplos/etl_vendas.py" },
  },
  tasks: [
    {
      id: "carregar",
      type: "load",
      inputs: { resumo: "transformar" },
      after: [],
      retries: 0,
      timeout_s: 300,
      params: { tabela: "${param:tabela}" },
      executor: { kind: "docker", image: "python:3.12-slim" },
    },
    {
      id: "extrair_clientes",
      type: "extract",
      inputs: {},
      after: [],
      retries: 0,
      timeout_s: null,
      params: {},
      executor: { kind: "local" },
    },
    {
      id: "extrair_vendas",
      type: "extract",
      inputs: {},
      after: [],
      retries: 2,
      timeout_s: null,
      params: {},
      executor: { kind: "local" },
    },
    {
      id: "notificar",
      type: "notify",
      inputs: {},
      after: ["carregar"],
      retries: 0,
      timeout_s: null,
      params: {},
      executor: { kind: "local" },
    },
    {
      id: "transformar",
      type: "step",
      inputs: { vendas: "extrair_vendas", clientes: "extrair_clientes" },
      after: ["validar"],
      retries: 0,
      timeout_s: null,
      params: {},
      executor: { kind: "local" },
    },
    {
      id: "validar",
      type: "test",
      inputs: { vendas: "extrair_vendas" },
      after: [],
      retries: 0,
      timeout_s: null,
      params: {},
      executor: { kind: "local" },
    },
  ],
};

describe("irToGraph", () => {
  const graph = irToGraph(etl);

  it("creates one node per task with the data the card needs", () => {
    expect(graph.nodes.map((n) => n.id).sort()).toEqual([
      "carregar",
      "extrair_clientes",
      "extrair_vendas",
      "notificar",
      "transformar",
      "validar",
    ]);
    const carregar = graph.nodes.find((n) => n.id === "carregar")!;
    expect(carregar.type).toBe("task");
    expect(carregar.draggable).toBe(false);
    expect(carregar.data).toMatchObject({
      taskId: "carregar",
      type: "load",
      executorKind: "docker",
      image: "python:3.12-slim",
      params: { tabela: "${param:tabela}" },
      timeoutS: 300,
    });
    const vendas = graph.nodes.find((n) => n.id === "extrair_vendas")!;
    expect(vendas.data).toMatchObject({ executorKind: "local", image: null, retries: 2 });
  });

  it("creates solid DATA edges from inputs, labeled with the parameter name", () => {
    const data = graph.edges.filter((e) => e.data.kind === "data");
    expect(data).toHaveLength(4);
    expect(data.map((e) => `${e.source}->${e.target}:${e.label}`).sort()).toEqual([
      "extrair_clientes->transformar:clientes",
      "extrair_vendas->transformar:vendas",
      "extrair_vendas->validar:vendas",
      "transformar->carregar:resumo",
    ]);
    for (const edge of data) {
      expect(edge.className).toBe("edge-data");
      expect(edge.style.strokeDasharray).toBeUndefined();
      expect(edge.label).toBe(edge.data.param);
    }
  });

  it("creates dashed ORDER edges from after, without label", () => {
    const order = graph.edges.filter((e) => e.data.kind === "order");
    expect(order.map((e) => `${e.source}->${e.target}`).sort()).toEqual([
      "carregar->notificar",
      "validar->transformar",
    ]);
    for (const edge of order) {
      expect(edge.className).toBe("edge-order");
      expect(edge.style.strokeDasharray).toBeTruthy();
      expect(edge.label).toBeUndefined();
    }
  });

  it("gives every edge a unique id", () => {
    const ids = graph.edges.map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("ignores references to tasks that do not exist", () => {
    const broken = irToGraph({
      tasks: [
        {
          id: "a",
          type: "step",
          inputs: { x: "ghost" },
          after: ["phantom"],
          retries: 0,
          timeout_s: null,
          params: {},
          executor: { kind: "local" },
        },
      ],
    });
    expect(broken.nodes).toHaveLength(1);
    expect(broken.edges).toHaveLength(0);
  });
});

describe("layoutGraph", () => {
  it("places upstream tasks to the left of their dependents (LR)", () => {
    const laid = layoutGraph(irToGraph(etl));
    const x = Object.fromEntries(laid.nodes.map((n) => [n.id, n.position.x]));
    expect(x["extrair_vendas"]!).toBeLessThan(x["validar"]!);
    expect(x["validar"]!).toBeLessThan(x["transformar"]!);
    expect(x["extrair_clientes"]!).toBeLessThan(x["transformar"]!);
    expect(x["transformar"]!).toBeLessThan(x["carregar"]!);
    expect(x["carregar"]!).toBeLessThan(x["notificar"]!);
    // nós distintos nunca se sobrepõem
    const boxes = laid.nodes.map((n) => ({ id: n.id, x: n.position.x, y: n.position.y, w: n.width, h: n.height }));
    for (const a of boxes) {
      for (const b of boxes) {
        if (a.id === b.id) continue;
        const overlap = a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
        expect(overlap, `${a.id} sobrepõe ${b.id}`).toBe(false);
      }
    }
  });

  it("puts every source task together in the first column", () => {
    const laid = layoutGraph(irToGraph(etl));
    const x = Object.fromEntries(laid.nodes.map((n) => [n.id, n.position.x]));
    expect(x["extrair_clientes"]).toBe(x["extrair_vendas"]);
    expect(Math.min(...Object.values(x))).toBe(x["extrair_vendas"]);
    // a coluna de validar fica entre as origens e transformar
    expect(x["validar"]!).toBeGreaterThan(x["extrair_clientes"]!);
    expect(laid.nodes.some((n) => n.id.startsWith("__"))).toBe(false);
  });

  it("starts the drawing at the margin (no blank space left by the hidden start node)", () => {
    const laid = layoutGraph(irToGraph(etl));
    expect(Math.min(...laid.nodes.map((n) => n.position.x))).toBe(16);
    expect(Math.min(...laid.nodes.map((n) => n.position.y))).toBe(16);
  });

  it("does not mutate edges and keeps all nodes", () => {
    const graph = irToGraph(etl);
    const laid = layoutGraph(graph);
    expect(laid.edges).toBe(graph.edges);
    expect(laid.nodes).toHaveLength(graph.nodes.length);
    expect(laid.nodes.every((n) => Number.isFinite(n.position.x) && Number.isFinite(n.position.y))).toBe(true);
  });
});

describe("topologicalOrder", () => {
  it("orders by dependencies, breaking ties by name", () => {
    expect(topologicalOrder(etl)).toEqual([
      "extrair_clientes",
      "extrair_vendas",
      "validar",
      "transformar",
      "carregar",
      "notificar",
    ]);
  });
});

describe("task type colors", () => {
  it("defines a distinct color for each IR action type", () => {
    expect(TASK_TYPES.sort()).toEqual(
      ["branch", "container", "extract", "load", "notify", "step", "test", "transform", "wait"].sort(),
    );
    const accents = TASK_TYPES.map((type) => TASK_TYPE_STYLES[type].accent);
    expect(new Set(accents).size).toBe(accents.length);
  });
});

describe("layout de grafos largos (D-9) e altura do quadro (D-16)", () => {
  function randomIr(seed: number, size: number): PipelineIR {
    let state = seed;
    const rand = () => {
      state = (state * 1103515245 + 12345) % 2147483648;
      return state / 2147483648;
    };
    const tasks: PipelineIR["tasks"] = [];
    for (let i = 0; i < size; i++) {
      const after: string[] = [];
      for (let j = 0; j < i; j++) if (rand() < 0.18) after.push(`t${j}`);
      tasks.push({
        id: `t${i}`,
        type: "step",
        inputs: {},
        after,
        retries: 0,
        timeout_s: null,
        params: {},
        executor: { kind: "local" },
      });
    }
    return { ...etl, tasks };
  }

  it("counts a crossing only between edges that do not share a card", () => {
    const graph = irToGraph({
      ...etl,
      tasks: ["a", "b", "c", "d"].map((id) => ({
        id,
        type: "step" as const,
        inputs: {},
        after: id === "c" ? ["b"] : id === "d" ? ["a"] : [],
        retries: 0,
        timeout_s: null,
        params: {},
        executor: { kind: "local" as const },
      })),
    });
    const place = (id: string, x: number, y: number) => {
      const n = graph.nodes.find((node) => node.id === id)!;
      n.position = { x, y };
    };
    // a(topo) → d(baixo) e b(baixo) → c(topo): um X
    place("a", 0, 0);
    place("b", 0, 200);
    place("c", 400, 0);
    place("d", 400, 200);
    expect(countCrossings(graph)).toBe(1);
    place("c", 400, 200);
    place("d", 400, 0);
    expect(countCrossings(graph)).toBe(0);
  });

  it("never draws more crossings than the default arrangement, and sometimes fewer", () => {
    let improved = 0;
    for (let seed = 1; seed <= 40; seed++) {
      const graph = irToGraph(randomIr(seed, 14));
      const chosen = countCrossings(layoutGraph(graph));
      const plain = countCrossings({ nodes: runDagre(graph, graph.nodes, "network-simplex"), edges: graph.edges });
      expect(chosen, `semente ${seed}`).toBeLessThanOrEqual(plain);
      if (chosen < plain) improved += 1;
    }
    expect(improved).toBeGreaterThan(0);
  }, 30_000); // 40 desenhos completos: ~2 s sozinho, bem mais com os outros arquivos rodando em paralelo

  it("sizes the canvas to the drawing, within limits", () => {
    expect(graphHeight(layoutGraph(irToGraph(etl)))).toBeLessThan(520);
    expect(graphHeight(layoutGraph(irToGraph(etl)))).toBeGreaterThanOrEqual(GRAPH_MIN_HEIGHT);
    const tall = layoutGraph(irToGraph(randomIr(7, 40)));
    expect(graphHeight(tall)).toBeLessThanOrEqual(GRAPH_MAX_HEIGHT);
    expect(graphHeight({ nodes: [], edges: [] })).toBe(GRAPH_MIN_HEIGHT);
  });
});

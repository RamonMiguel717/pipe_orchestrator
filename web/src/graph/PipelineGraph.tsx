import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useMemo } from "react";
import type { PipelineIR } from "../api/types";
import { edgeAriaLabel, flowAriaLabels } from "./flowAria";
import { GraphLegend } from "./GraphLegend";
import { graphHeight, layoutGraph } from "./layout";
import { TaskNode } from "./TaskNode";
import { irToGraph } from "./transform";

const ARIA = flowAriaLabels();
const nodeTypes = { task: TaskNode };

interface Props {
  ir: PipelineIR;
  /** Altura fixa; sem ela, o quadro acompanha o desenho (D-16). */
  height?: number;
}

/** Grafo somente leitura da IR (React Flow + dagre, esquerda → direita). */
export default function PipelineGraph({ ir, height }: Props) {
  const { nodes, edges, fitHeight } = useMemo(() => {
    const graph = layoutGraph(irToGraph(ir));
    const flowNodes: Node[] = graph.nodes.map((node) => ({ ...node }));
    const flowEdges: Edge[] = graph.edges.map((edge) => ({
      ...edge,
      type: "default",
      focusable: false,
      ariaLabel: edgeAriaLabel(edge.data.kind, edge.source, edge.target, edge.data.param),
      markerEnd: { type: MarkerType.ArrowClosed, color: edge.style.stroke, width: 18, height: 18 },
      labelStyle: { fontSize: 11, fill: "#334155", fontWeight: 500 },
      labelBgStyle: { fill: "#ffffff", fillOpacity: 0.95 },
      labelBgPadding: [6, 3] as [number, number],
      labelBgBorderRadius: 4,
    }));
    return { nodes: flowNodes, edges: flowEdges, fitHeight: graphHeight(graph) };
  }, [ir]);

  return (
    <div className="graph" data-testid="pipeline-graph">
      <div className="graph-canvas" style={{ height: height ?? fitHeight }} data-testid="graph-canvas">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.18, maxZoom: 1 }}
          nodesDraggable={false}
          nodesConnectable={false}
          edgesFocusable={false}
          elementsSelectable
          // a roda do mouse rola a página (o grafo ocupa quase a tela toda); mover = arrastar, zoom = botões
          panOnScroll={false}
          zoomOnScroll={false}
          preventScrolling={false}
          zoomOnDoubleClick={false}
          ariaLabelConfig={ARIA}
          minZoom={0.25}
          maxZoom={1.6}
          nodeOrigin={[0, 0]}
        >
          <Background gap={18} size={1} color="#e2e8f0" />
          <Controls showInteractive={false} fitViewOptions={{ padding: 0.18, maxZoom: 1 }} />
        </ReactFlow>
      </div>
      <GraphLegend />
    </div>
  );
}

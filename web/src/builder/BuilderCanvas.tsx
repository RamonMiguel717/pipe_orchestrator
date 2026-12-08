import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Connection,
  type Edge,
  type IsValidConnection,
  type Node,
  type NodeChange,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { t } from "../i18n";
import { edgeAriaLabel, flowAriaLabels } from "../graph/flowAria";
import { BlockNode } from "./BlockNode";
import { draftToFlow, handlePort } from "./builderGraph";
import type { PipelineDraft } from "./model";
import { wouldCycle } from "./validate";

const ARIA = flowAriaLabels();
const nodeTypes = { block: BlockNode };
/** Enquadrar tudo (botão do canto): pode encolher o quanto for preciso. */
const FIT = { padding: 0.08, maxZoom: 1 };
/** Abaixo disto o texto dos blocos fica ilegível; o enquadramento automático não desce daqui. */
export const READABLE_ZOOM = 0.7;
const EDGE_GAP = 24;

interface Props {
  draft: PipelineDraft;
  selected: string | null;
  onSelect: (id: string) => void;
  onConnect: (source: string, target: string, param: string) => void;
  onReject: (message: string) => void;
  readOnly: boolean;
  problems: Map<string, number>;
  runStates?: Map<string, string>;
  height?: number;
}

function Canvas({
  draft,
  selected,
  onSelect,
  onConnect,
  onReject,
  readOnly,
  problems,
  runStates,
  height = 440,
}: Props) {
  const flow = useReactFlow();
  const box = useRef<HTMLDivElement>(null);
  const [wide, setWide] = useState(false);
  const { nodes, edges } = useMemo(() => {
    const graph = draftToFlow(draft, { problems, readOnly, runStates });
    const flowNodes: Node[] = graph.nodes.map((node) => ({
      ...node,
      selected: node.id === selected,
      draggable: false,
      connectable: !readOnly,
      selectable: true,
      focusable: true,
      ariaLabel: t("builder.node.select", { block: node.id }),
    }));
    const flowEdges: Edge[] = graph.edges.map((edge) => ({
      ...edge,
      type: "default",
      focusable: false,
      ariaLabel: edgeAriaLabel(edge.data.kind, edge.source, edge.target, edge.data.param),
      selectable: false,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: edge.style.stroke,
        width: 18,
        height: 18,
      },
      labelStyle: { fontSize: 11, fill: "#92400e", fontWeight: 600 },
      labelBgStyle: { fill: "#fffbeb", fillOpacity: 0.95 },
      labelBgPadding: [5, 2] as [number, number],
      labelBgBorderRadius: 4,
    }));
    return { nodes: flowNodes, edges: flowEdges };
  }, [draft, problems, readOnly, runStates, selected]);

  // bloco fora da área visível (escolhido na lista, num problema, ou recém-adicionado): traz para a vista
  const selectedRef = useRef(selected);
  selectedRef.current = selected;
  const reveal = useCallback(
    (id: string | null) => {
      const el = box.current;
      const node = id ? flow.getInternalNode(id) : undefined;
      if (!el || !node) return;
      const { x, y, zoom } = flow.getViewport();
      const width = node.measured.width ?? 0;
      const left = node.internals.positionAbsolute.x * zoom + x;
      if (left >= 0 && left + width * zoom <= el.clientWidth) return;
      const center = node.internals.positionAbsolute.x + width / 2;
      void flow.setViewport({ x: el.clientWidth / 2 - center * zoom, y, zoom });
    },
    [flow],
  );

  // bloco ou ligação nova/removida muda o desenho: enquadra de novo (editar código não mexe no zoom)
  const shape = `${nodes.map((n) => `${n.id}:${n.height ?? 0}`).join("|")}#${edges.map((e) => e.id).join("|")}`;
  useEffect(() => {
    const timer = window.setTimeout(() => {
      void flow.fitView(FIT).then(async () => {
        const el = box.current;
        const all = flow.getNodes();
        if (!el || all.length === 0 || flow.getZoom() >= READABLE_ZOOM) {
          setWide(false);
          return;
        }
        // não cabe legível: zoom mínimo legível, começando pelo primeiro bloco (à esquerda)
        const bounds = flow.getNodesBounds(all);
        const zoom = READABLE_ZOOM;
        const y = Math.max(EDGE_GAP, (el.clientHeight - bounds.height * zoom) / 2) - bounds.y * zoom;
        await flow.setViewport({ x: EDGE_GAP - bounds.x * zoom, y, zoom });
        setWide(true);
        reveal(selectedRef.current);
      });
    }, 60);
    return () => window.clearTimeout(timer);
  }, [shape, flow, reveal]);

  useEffect(() => reveal(selected), [selected, reveal]);

  const onNodesChange = useCallback(
    (changes: NodeChange[]) => {
      for (const change of changes) {
        if (change.type === "select" && change.selected) onSelect(change.id);
      }
    },
    [onSelect],
  );

  const isValidConnection: IsValidConnection = useCallback(
    (c) =>
      !readOnly &&
      !!c.source &&
      !!c.target &&
      handlePort(c.targetHandle) !== null &&
      !wouldCycle(draft.blocks, c.source, c.target),
    [draft.blocks, readOnly],
  );

  const handleConnect = useCallback(
    (c: Connection) => {
      const param = handlePort(c.targetHandle);
      if (!param || !c.source || !c.target) return;
      if (wouldCycle(draft.blocks, c.source, c.target)) {
        onReject(t("builder.link.cycle"));
        return;
      }
      onConnect(c.source, c.target, param);
    },
    [draft.blocks, onConnect, onReject],
  );

  return (
    <>
      <div className="graph-canvas builder-canvas" style={{ height }} data-testid="builder-canvas" ref={box}>
        {draft.blocks.length === 0 && (
          <p className="builder-canvas-empty muted" data-testid="builder-canvas-empty">
            {t("builder.canvas.empty")}
          </p>
        )}
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onConnect={handleConnect}
          isValidConnection={isValidConnection}
          fitView
          fitViewOptions={FIT}
          nodesDraggable={false}
          nodesConnectable={!readOnly}
          elementsSelectable
          edgesFocusable={false}
          deleteKeyCode={null}
          selectionKeyCode={null}
          multiSelectionKeyCode={null}
          panOnScroll={false}
          zoomOnScroll={false}
          preventScrolling={false}
          zoomOnDoubleClick={false}
          ariaLabelConfig={ARIA}
          minZoom={0.25}
          maxZoom={1.6}
          nodeOrigin={[0, 0]}
          connectionRadius={28}
          aria-label={t("builder.canvas.label")}
        >
          <Background gap={18} size={1} color="#e2e8f0" />
          <Controls showInteractive={false} fitViewOptions={FIT} />
        </ReactFlow>
      </div>
      {wide && (
        <p className="muted small" data-testid="builder-canvas-wide">
          {t("builder.canvas.wide")}
        </p>
      )}
    </>
  );
}

/** Desenho do construtor (S3-04): ligar arrastando da saída de um bloco a um parâmetro de outro. */
export function BuilderCanvas(props: Props) {
  return (
    <ReactFlowProvider>
      <Canvas {...props} />
    </ReactFlowProvider>
  );
}

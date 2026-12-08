import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { memo } from "react";
import { stateLabel, t, typeLabel } from "../i18n";
import { taskTypeStyle } from "../graph/taskTypes";
import { BlockIcon } from "./BlockIcon";
import { BRANCH_SKIPPED, ORDER_HANDLE, OUTPUT_HANDLE, portHandle, type BlockNodeData } from "./builderGraph";

export type BlockFlowNode = Node<BlockNodeData, "block">;

/** Cartão de um bloco no construtor: uma porta por parâmetro à esquerda, a saída à direita. */
function BlockNodeComponent({ data, selected }: NodeProps<BlockFlowNode>) {
  const { block, ports, unread, problems, gates, readOnly } = data;
  const branchSkipped = data.runState === BRANCH_SKIPPED;
  const runState = branchSkipped ? "SKIPPED" : data.runState;
  const style = taskTypeStyle(block.type);
  const container = block.type === "container";
  return (
    <div
      className={`block-node${selected ? " selected" : ""}${problems > 0 ? " has-problems" : ""}${branchSkipped ? " branch-skipped" : ""}`}
      title={branchSkipped ? t("run.tasks.branchSkipped") : undefined}
      data-branch-skipped={branchSkipped ? "true" : undefined}
      data-testid={`block-node-${block.id}`}
      data-block-type={block.type}
      data-run-state={runState ?? undefined}
      style={{
        borderColor: style.accent,
        background: style.tint,
        color: style.text,
      }}
      aria-label={t("builder.node.select", { block: block.id })}
    >
      {/* ordem sem dados chega pela esquerda, na altura do nome (por cima, a seta dava a volta no bloco) */}
      <Handle
        type="target"
        id={ORDER_HANDLE}
        position={Position.Left}
        className="handle-order"
        style={{ top: 17 }}
        isConnectable={false}
      />
      <div className="block-node-head">
        <span className="block-node-icon" style={{ background: style.accent }} title={typeLabel(block.type)}>
          <BlockIcon type={block.type} size={14} />
        </span>
        <span className="block-node-name" title={`${block.id} (${typeLabel(block.type)})`}>
          {block.id}
        </span>
      </div>
      <div className="block-node-chips">
        {container && block.executor.kind === "docker" && (
          <span className="chip" title={block.executor.image}>
            {block.executor.image || "—"}
          </span>
        )}
        {!container && block.executor.kind === "docker" && (
          <span className="chip" title={block.executor.image}>
            {`${t("graph.node.executor.docker")} · ${block.executor.image}`}
          </span>
        )}
        {gates.length > 0 && (
          <span className="chip chip-gate" title={gates.join(", ")} data-testid={`gate-${block.id}`}>
            {t("builder.node.gate")}
          </span>
        )}
        {problems > 0 && (
          <span className="chip chip-problem" data-testid={`problems-${block.id}`}>
            {t("builder.node.problems", { count: problems })}
          </span>
        )}
        {runState && (
          <span className={`chip chip-run state-${runState}`} data-testid={`run-state-${block.id}`}>
            {stateLabel(runState)}
          </span>
        )}
      </div>
      <div className="block-node-ports">
        {ports.map((port) => (
          <div
            key={port.name}
            className={`block-port${port.orphan ? " orphan" : ""}${block.inputs[port.name] ? " linked" : ""}`}
            data-testid={`port-${block.id}-${port.name}`}
            title={
              port.hasDefault
                ? t("builder.node.portDefault", { param: port.name })
                : t("builder.node.port", { param: port.name })
            }
          >
            <Handle
              type="target"
              id={portHandle(port.name)}
              position={Position.Left}
              isConnectable={!readOnly && !port.orphan}
              className="handle-port"
            />
            <span className="block-port-name">{port.name}</span>
            {port.hasDefault && <span className="block-port-default">=…</span>}
          </div>
        ))}
        {ports.length === 0 && <div className="block-port empty muted">{unread ? "?" : t("builder.node.noPorts")}</div>}
      </div>
      <div className="block-node-foot">
        <span className="muted">{t("builder.node.output")}</span>
        <Handle
          type="source"
          id={OUTPUT_HANDLE}
          position={Position.Right}
          isConnectable={!readOnly}
          className="handle-out"
          data-testid={`out-${block.id}`}
        />
      </div>
    </div>
  );
}

export const BlockNode = memo(BlockNodeComponent);

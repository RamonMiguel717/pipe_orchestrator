import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { memo } from "react";
import { t, typeLabel } from "../i18n";
import { formatValue, paramReference } from "../utils/format";
import { taskTypeStyle } from "./taskTypes";
import type { GraphNodeData } from "./transform";

export type TaskFlowNode = Node<GraphNodeData, "task">;

const MAX_PARAMS = 3;
const MAX_VALUE = 26;

function ParamValue({ value }: { value: unknown }) {
  const ref = paramReference(value);
  if (ref) {
    return (
      <span className="param-ref" title={t("graph.node.paramRef", { name: ref })}>
        {`{${ref}}`}
      </span>
    );
  }
  const text = formatValue(value);
  return <span title={text}>{text.length > MAX_VALUE ? `${text.slice(0, MAX_VALUE - 1)}…` : text}</span>;
}

function TaskNodeComponent({ data, selected }: NodeProps<TaskFlowNode>) {
  const style = taskTypeStyle(data.type);
  const params = Object.entries(data.params);
  return (
    <div
      className={`task-node${selected ? " selected" : ""}`}
      data-testid={`task-node-${data.taskId}`}
      data-task-type={data.type}
      style={{ borderColor: style.accent, background: style.tint, color: style.text }}
    >
      <Handle type="target" position={Position.Left} isConnectable={false} />
      <div className="task-node-head">
        <span className="task-node-id" title={data.taskId}>
          {data.taskId}
        </span>
        <span className="type-badge" style={{ background: style.accent }}>
          {typeLabel(data.type)}
        </span>
      </div>
      <div className="task-node-meta">
        <span className="chip" title={data.image ?? undefined}>
          {data.executorKind === "docker"
            ? `${t("graph.node.executor.docker")} · ${data.image ?? ""}`
            : data.executorKind === "local"
              ? t("graph.node.executor.local")
              : data.executorKind}
        </span>
        {data.retries > 0 && <span className="chip">{t("graph.node.retries", { count: data.retries })}</span>}
        {data.timeoutS != null && <span className="chip">{t("graph.node.timeout", { seconds: data.timeoutS })}</span>}
      </div>
      <div className="task-node-params" title={t("graph.node.params")}>
        {params.length === 0 ? (
          <span className="muted">{t("graph.node.noParams")}</span>
        ) : (
          <>
            {params.slice(0, MAX_PARAMS).map(([name, value]) => (
              <span className="param-chip" key={name}>
                <b>{name}</b>=<ParamValue value={value} />
              </span>
            ))}
            {params.length > MAX_PARAMS && <span className="muted">+{params.length - MAX_PARAMS}</span>}
          </>
        )}
      </div>
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </div>
  );
}

export const TaskNode = memo(TaskNodeComponent);

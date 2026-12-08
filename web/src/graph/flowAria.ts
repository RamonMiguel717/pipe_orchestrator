import type { AriaLabelConfig } from "@xyflow/react";
import { t } from "../i18n";

/** Rótulos de acessibilidade do React Flow em pt-BR (os padrões da biblioteca vêm em inglês). */
export function flowAriaLabels(): Partial<AriaLabelConfig> {
  return {
    "node.a11yDescription.default": t("flow.aria.node"),
    "node.a11yDescription.keyboardDisabled": t("flow.aria.node"),
    "node.a11yDescription.ariaLiveMessage": ({ x, y }) => t("flow.aria.moved", { x, y }),
    "edge.a11yDescription.default": t("flow.aria.edge"),
    "controls.ariaLabel": t("flow.aria.controls"),
    "controls.zoomIn.ariaLabel": t("flow.aria.zoomIn"),
    "controls.zoomOut.ariaLabel": t("flow.aria.zoomOut"),
    "controls.fitView.ariaLabel": t("graph.fit"),
    "controls.interactive.ariaLabel": t("flow.aria.interactive"),
    "minimap.ariaLabel": t("flow.aria.minimap"),
    "handle.ariaLabel": t("flow.aria.handle"),
  };
}

/** Texto lido para uma aresta: de onde vem o dado ou quem espera quem. */
export function edgeAriaLabel(kind: "data" | "order", source: string, target: string, param?: string): string {
  return kind === "data"
    ? t("flow.aria.dataEdge", { source, target, param: param ?? "" })
    : t("flow.aria.orderEdge", { source, target });
}

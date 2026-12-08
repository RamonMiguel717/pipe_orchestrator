import type { CoreActionType } from "../api/types";
import { pluginType } from "./pluginTypes";

export interface TaskTypeStyle {
  /** Cor principal (borda, badge). */
  accent: string;
  /** Fundo claro do cartão. */
  tint: string;
  /** Texto sobre o fundo claro. */
  text: string;
}

/** Cor por tipo de passo — única fonte usada pelos nós do grafo e pela legenda. */
export const TASK_TYPE_STYLES: Record<CoreActionType, TaskTypeStyle> = {
  step: { accent: "#6b7280", tint: "#f3f4f6", text: "#374151" }, // gray
  test: { accent: "#b45309", tint: "#fef3c7", text: "#92400e" }, // amber 700: o 600 ficava abaixo de 3:1 (S3-14)
  extract: { accent: "#2563eb", tint: "#dbeafe", text: "#1e40af" }, // blue
  transform: { accent: "#7c3aed", tint: "#ede9fe", text: "#5b21b6" }, // violet
  load: { accent: "#16a34a", tint: "#dcfce7", text: "#166534" }, // green
  notify: { accent: "#0d9488", tint: "#ccfbf1", text: "#115e59" }, // teal
  container: { accent: "#0891b2", tint: "#cffafe", text: "#155e75" }, // cyan
  branch: { accent: "#ea580c", tint: "#ffedd5", text: "#9a3412" }, // orange
  wait: { accent: "#475569", tint: "#e2e8f0", text: "#1e293b" }, // slate
};

export const TASK_TYPES = Object.keys(TASK_TYPE_STYLES) as CoreActionType[];

/** Tipos de plugin trazem a própria cor (`GET /action-types`); sem cor válida, usam a de "step". */
function pluginStyle(type: string): TaskTypeStyle | undefined {
  const color = pluginType(type)?.color;
  if (!color || !/^#[0-9a-fA-F]{6}$/.test(color)) return undefined;
  return { accent: color, tint: `${color}1f`, text: "#1f2937" };
}

export function taskTypeStyle(type: string): TaskTypeStyle {
  return TASK_TYPE_STYLES[type as CoreActionType] ?? pluginStyle(type) ?? TASK_TYPE_STYLES.step;
}

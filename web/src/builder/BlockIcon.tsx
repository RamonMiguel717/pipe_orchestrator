import type { ActionType } from "../api/types";
import { pluginType } from "../graph/pluginTypes";

/** Ícone por tipo de ação (S3-01): traços simples em SVG, na cor do texto. */
const PATHS: Record<ActionType, string> = {
  // bandeja recebendo uma seta
  extract: "M8 2v7M5 6l3 3 3-3M2 10v3h12v-3",
  // escudo com visto
  test: "M8 1.5l5 2v4c0 3-2.2 5.3-5 7-2.8-1.7-5-4-5-7v-4zM5.5 8l1.8 1.8L10.8 6",
  // setas cruzadas
  transform: "M2 4h9l-2-2M14 12H5l2 2M11 4l-2 2M5 12l2-2",
  // cilindro (destino) com seta
  load: "M3 4c0-1.1 2.2-2 5-2s5 .9 5 2-2.2 2-5 2-5-.9-5-2zM3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4M8 12V7M6 9l2-2 2 2",
  // sino
  notify: "M4 11V7a4 4 0 018 0v4l1.5 1.5h-11zM6.5 14h3",
  // engrenagem simplificada (quadrado com cantos)
  step: "M3 3h10v10H3zM6 6h4v4H6z",
  // cubo
  container: "M8 1.5l6 3.2v6.6l-6 3.2-6-3.2V4.7zM2 4.7l6 3.2 6-3.2M8 7.9v6.6",
  // bifurcação
  branch: "M4 2v12M4 8c0-2 2-3 4-3h4M10 3l2 2-2 2",
  // ampulheta
  wait: "M4 2h8M4 14h8M5 2c0 3 6 4 6 6s-6 3-6 6M11 2c0 3-6 4-6 6s6 3 6 6",
};

/** Ícones que um plugin pode pedir pelo nome (DoR-8: conjunto fixo; nome desconhecido usa o do `step`). */
const NAMED: Record<string, string> = {
  database: PATHS.load!,
  mail: "M2 4h12v8H2zM2 4l6 5 6-5",
  clock: "M8 2a6 6 0 100 12A6 6 0 008 2zM8 5v3l2 2",
  globe: "M8 2a6 6 0 100 12A6 6 0 008 2zM2 8h12M8 2c2 2 2 10 0 12M8 2c-2 2-2 10 0 12",
  file: "M4 2h5l3 3v9H4zM9 2v3h3",
  code: "M6 4L2 8l4 4M10 4l4 4-4 4",
  cloud: "M4.5 12a3 3 0 01-.5-6 4 4 0 017.6-1A3 3 0 0112 12z",
};

function iconPath(type: string): string {
  const core = PATHS[type as ActionType];
  if (core) return core;
  const icon = pluginType(type)?.icon ?? "";
  return NAMED[icon] ?? PATHS[icon as ActionType] ?? PATHS.step!;
}

export function BlockIcon({ type, size = 16 }: { type: ActionType | string; size?: number }) {
  const d = iconPath(type);
  return (
    <svg
      className="block-icon"
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={d} />
    </svg>
  );
}

import { describe, expect, it } from "vitest";
import { TASK_TYPE_STYLES } from "../src/graph/taskTypes";

// S3-14 — contraste das cores dos tipos de ação (WCAG 2.1: 4,5:1 para texto, 3:1 para ícones e bordas).

function luminance(hex: string): number {
  const v = hex.replace("#", "");
  const channel = (i: number) => {
    const c = parseInt(v.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

function contrast(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

const WHITE = "#ffffff";
const SURFACE_2 = "#f1f5f9"; // fundo da paleta ao passar o mouse

describe("contraste dos tipos de ação", () => {
  for (const [type, style] of Object.entries(TASK_TYPE_STYLES)) {
    it(`${type}: texto sobre o fundo claro tem pelo menos 4,5:1`, () => {
      expect(contrast(style.text, style.tint)).toBeGreaterThanOrEqual(4.5);
      expect(contrast(style.text, WHITE)).toBeGreaterThanOrEqual(4.5);
    });
    it(`${type}: ícone branco e borda colorida têm pelo menos 3:1`, () => {
      expect(contrast(WHITE, style.accent)).toBeGreaterThanOrEqual(3);
      expect(contrast(style.accent, SURFACE_2)).toBeGreaterThanOrEqual(3);
    });
  }

  it("selos do construtor (portão, problema, estados) têm pelo menos 4,5:1", () => {
    const chips: [string, string][] = [
      ["#92400e", "#fef3c7"], // portão
      ["#991b1b", "#fee2e2"], // problema / falhou
      ["#1e40af", "#dbeafe"], // aguardando nova tentativa
      ["#166534", "#dcfce7"], // sucesso
      ["#475569", "#f1f5f9"], // cancelado
    ];
    for (const [fg, bg] of chips) expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
  });
});

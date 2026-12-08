/**
 * Leitura rápida da assinatura da função do bloco, para mostrar as portas na hora (DoR-4).
 *
 * É uma leitura aproximada, feita no navegador enquanto se digita: quem decide é o servidor
 * (`POST /pipelines:validate`, que usa `ast`). Cada parâmetro é uma porta de entrada; parâmetro com
 * valor padrão pode ficar sem ligação; `*args` e `**kwargs` não são aceitos.
 */

export interface PortInfo {
  name: string;
  hasDefault: boolean;
}

export type SignatureResult =
  | { ok: true; ports: PortInfo[]; line: number }
  | { ok: false; reason: "no_function" | "varargs" | "unclosed"; line?: number };

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Lê o texto entre os parênteses da assinatura, respeitando aninhamento, textos e comentários. */
function readParams(source: string, open: number): string | null {
  let depth = 0;
  let out = "";
  let quote: string | null = null;
  for (let i = open; i < source.length; i += 1) {
    const ch = source[i]!;
    if (quote) {
      out += ch;
      if (ch === "\\") {
        out += source[i + 1] ?? "";
        i += 1;
      } else if (source.startsWith(quote, i)) {
        out += quote.slice(1);
        i += quote.length - 1;
        quote = null;
      }
      continue;
    }
    if (ch === "#") {
      while (i < source.length && source[i] !== "\n") i += 1;
      out += "\n";
      continue;
    }
    if (ch === '"' || ch === "'") {
      quote = source.startsWith(ch.repeat(3), i) ? ch.repeat(3) : ch;
      out += quote;
      i += quote.length - 1;
      continue;
    }
    if (ch === "(" || ch === "[" || ch === "{") {
      depth += 1;
      if (depth === 1) continue;
    } else if (ch === ")" || ch === "]" || ch === "}") {
      depth -= 1;
      if (depth === 0) return out;
    }
    out += ch;
  }
  return null;
}

/** Divide por vírgulas que não estão dentro de parênteses, colchetes, chaves ou textos. */
function splitTopLevel(text: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let quote: string | null = null;
  let current = "";
  for (let i = 0; i < text.length; i += 1) {
    const ch = text[i]!;
    if (quote) {
      current += ch;
      if (ch === "\\") {
        current += text[i + 1] ?? "";
        i += 1;
      } else if (ch === quote) quote = null;
      continue;
    }
    if (ch === '"' || ch === "'") quote = ch;
    else if ("([{".includes(ch)) depth += 1;
    else if (")]}".includes(ch)) depth -= 1;
    else if (ch === "," && depth === 0) {
      parts.push(current);
      current = "";
      continue;
    }
    current += ch;
  }
  parts.push(current);
  return parts.map((p) => p.trim()).filter((p) => p !== "");
}

/** Há um `=` de valor padrão no nível de cima (não `==`, `<=`, `>=`, `!=`)? */
function hasTopLevelDefault(part: string): boolean {
  let depth = 0;
  for (let i = 0; i < part.length; i += 1) {
    const ch = part[i]!;
    if ("([{".includes(ch)) depth += 1;
    else if (")]}".includes(ch)) depth -= 1;
    else if (ch === "=" && depth === 0) {
      const prev = part[i - 1] ?? "";
      const next = part[i + 1] ?? "";
      if (next !== "=" && !"=<>!".includes(prev)) return true;
    }
  }
  return false;
}

export function parseSignature(source: string, name: string): SignatureResult {
  const re = new RegExp(`^(?:async[ \\t]+)?def[ \\t]+${escapeRegExp(name)}[ \\t]*\\(`, "m");
  const match = re.exec(source);
  if (!match) return { ok: false, reason: "no_function" };
  const line = source.slice(0, match.index).split("\n").length;
  const params = readParams(source, match.index + match[0].length - 1);
  if (params === null) return { ok: false, reason: "unclosed", line };
  const ports: PortInfo[] = [];
  for (const part of splitTopLevel(params)) {
    if (part === "/" || part === "*") continue;
    if (part.startsWith("*")) return { ok: false, reason: "varargs", line };
    const portName = part.split(/[:=]/, 1)[0]!.trim();
    if (!portName) continue;
    ports.push({ name: portName, hasDefault: hasTopLevelDefault(part) });
  }
  return { ok: true, ports, line };
}

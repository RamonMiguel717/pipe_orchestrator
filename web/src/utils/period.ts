/**
 * Filtro de período do histórico (S2-16). As datas escolhidas valem no fuso do navegador, o mesmo em que
 * os horários são exibidos: "de" vira a meia-noite local daquele dia e "até" vira a meia-noite do dia
 * SEGUINTE (a API trata `until` como exclusivo), para que o dia escolhido entre por inteiro.
 */

const DATE_INPUT = /^(\d{4})-(\d{2})-(\d{2})$/;

/** "2026-11-25" (valor de <input type="date">) → meia-noite local desse dia; null se inválido. */
export function parseDateInput(value: string | null | undefined): Date | null {
  if (!value) return null;
  const match = DATE_INPUT.exec(value.trim());
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(year, month - 1, day);
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null;
  return date;
}

/** Date → "AAAA-MM-DD" no fuso local (formato do <input type="date">). */
export function toDateInputValue(date: Date): string {
  const y = String(date.getFullYear()).padStart(4, "0");
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export interface PeriodRange {
  /** ISO UTC, inclusivo */
  since?: string;
  /** ISO UTC, exclusivo (meia-noite do dia seguinte ao "até") */
  until?: string;
}

export function periodToRange(from?: string | null, to?: string | null): PeriodRange {
  const range: PeriodRange = {};
  const start = parseDateInput(from);
  if (start) range.since = start.toISOString();
  const end = parseDateInput(to);
  if (end) {
    // setDate lida com fim de mês e horário de verão (dia de 23 ou 25 h)
    const next = new Date(end.getFullYear(), end.getMonth(), end.getDate() + 1);
    range.until = next.toISOString();
  }
  return range;
}

/** true quando as duas datas existem e "de" é depois de "até" (o filtro não traria nada). */
export function isPeriodInverted(from?: string | null, to?: string | null): boolean {
  const start = parseDateInput(from);
  const end = parseDateInput(to);
  return start != null && end != null && start.getTime() > end.getTime();
}

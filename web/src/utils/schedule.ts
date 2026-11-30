/** Textos e formatação dos agendamentos (S2-01, S2-02). Horários da API chegam em UTC; exibimos no fuso do navegador. */
import { hasKey, t } from "../i18n";
import { parseDate } from "./format";

const LOCALE = "pt-BR";
const DAY_MS = 24 * 60 * 60 * 1000;

const timeFormat = new Intl.DateTimeFormat(LOCALE, { hour: "2-digit", minute: "2-digit" });
const weekdayFormat = new Intl.DateTimeFormat(LOCALE, { weekday: "short" });
const dayMonthFormat = new Intl.DateTimeFormat(LOCALE, { day: "2-digit", month: "2-digit" });
const fullDateFormat = new Intl.DateTimeFormat(LOCALE, { day: "2-digit", month: "2-digit", year: "numeric" });

export const LOCAL_TIMEZONE = "local";

/** Fusos oferecidos no formulário além de "local" (o usuário ainda pode digitar qualquer nome IANA). */
export const COMMON_TIMEZONES = [
  "America/Sao_Paulo",
  "America/Manaus",
  "America/Fortaleza",
  "America/Cuiaba",
  "America/Rio_Branco",
  "America/Noronha",
  "UTC",
  "America/New_York",
  "Europe/Lisbon",
  "Europe/London",
];

/** "local" primeiro, depois o fuso do navegador (se não estiver na lista) e os fusos comuns. */
export function timezoneOptions(browserTimezone?: string | null): string[] {
  const options = [LOCAL_TIMEZONE];
  if (browserTimezone && !COMMON_TIMEZONES.includes(browserTimezone) && browserTimezone !== LOCAL_TIMEZONE) {
    options.push(browserTimezone);
  }
  return [...options, ...COMMON_TIMEZONES];
}

export function browserTimezone(): string | null {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch {
    return null;
  }
}

export function timezoneLabel(timezone: string): string {
  return timezone === LOCAL_TIMEZONE ? t("schedule.tz.local") : timezone;
}

/** Origem do agendamento: "código" (schedule= de @pipeline) ou "manual" (API, CLI, interface). */
export function scheduleSourceLabel(source: string): string {
  const key = `schedule.source.${source}`;
  return hasKey(key) ? t(key) : source;
}

export function scheduleSourceHint(source: string): string {
  const key = `schedule.source.${source}.hint`;
  return hasKey(key) ? t(key) : "";
}

export function missedPolicyLabel(policy: string): string {
  const key = `schedule.missed.${policy}`;
  return hasKey(key) ? t(key) : policy;
}

export function missedPolicyHint(policy: string): string {
  const key = `schedule.missed.${policy}.hint`;
  return hasKey(key) ? t(key) : "";
}

export function overlapPolicyLabel(policy: string): string {
  const key = `schedule.overlap.${policy}`;
  return hasKey(key) ? t(key) : policy;
}

export function overlapPolicyHint(policy: string): string {
  const key = `schedule.overlap.${policy}.hint`;
  return hasKey(key) ? t(key) : "";
}

function startOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

/** Diferença em dias de calendário (no fuso do navegador) entre `date` e `now`. */
export function calendarDayDiff(date: Date, now: Date): number {
  return Math.round((startOfDay(date) - startOfDay(now)) / DAY_MS);
}

/**
 * Disparo em linguagem natural, no horário local do navegador:
 * "hoje às 14:05", "amanhã às 06:00", "ontem às 23:00", "sex. 29/11 às 06:00", "03/01/2027 às 06:00".
 */
export function describeFire(value: string | null | undefined, now: Date = new Date(), fallback = "—"): string {
  const date = parseDate(value);
  if (!date) return fallback;
  const time = timeFormat.format(date);
  const diff = calendarDayDiff(date, now);
  if (diff === 0) return t("schedule.when.today", { time });
  if (diff === 1) return t("schedule.when.tomorrow", { time });
  if (diff === -1) return t("schedule.when.yesterday", { time });
  if (diff > 1 && diff < 7) {
    return t("schedule.when.weekday", { weekday: weekdayFormat.format(date), date: dayMonthFormat.format(date), time });
  }
  const sameYear = date.getFullYear() === now.getFullYear();
  return t("schedule.when.date", { date: sameYear ? dayMonthFormat.format(date) : fullDateFormat.format(date), time });
}

/** Distância até um instante futuro: "em menos de 1 min", "em 12 min", "em 3 h 05 min", "em 2 dias". */
export function untilText(value: string | null | undefined, now: Date = new Date()): string {
  const date = parseDate(value);
  if (!date) return "";
  const ms = date.getTime() - now.getTime();
  if (ms < 0) return t("schedule.until.due");
  const minutes = Math.floor(ms / 60_000);
  if (minutes < 1) return t("schedule.until.lessThanMinute");
  if (minutes < 60) return t("schedule.until.minutes", { minutes });
  const hours = Math.floor(minutes / 60);
  if (hours < 48) {
    const rest = minutes % 60;
    return rest === 0
      ? t("schedule.until.hours", { hours })
      : t("schedule.until.hoursMinutes", { hours, minutes: String(rest).padStart(2, "0") });
  }
  return t("schedule.until.days", { days: Math.floor(hours / 24) });
}

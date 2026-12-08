const LOCALE = "pt-BR";

const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

const timeFormat = new Intl.DateTimeFormat(LOCALE, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

export function parseDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDateTime(value: string | null | undefined, fallback = "—"): string {
  const date = parseDate(value);
  return date ? dateTimeFormat.format(date) : fallback;
}

export function formatTime(value: string | null | undefined, fallback = "—"): string {
  const date = parseDate(value);
  return date ? timeFormat.format(date) : fallback;
}

/** Duração legível: "850 ms", "4,2 s", "2 min 05 s", "1 h 03 min". */
export function formatDurationMs(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms) || ms < 0) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  const seconds = ms / 1000;
  if (seconds < 60) return `${seconds.toLocaleString(LOCALE, { maximumFractionDigits: 1 })} s`;
  const totalSeconds = Math.floor(seconds);
  const minutes = Math.floor(totalSeconds / 60);
  if (minutes < 60) return `${minutes} min ${String(totalSeconds % 60).padStart(2, "0")} s`;
  const hours = Math.floor(minutes / 60);
  return `${hours} h ${String(minutes % 60).padStart(2, "0")} min`;
}

/** Contagem regressiva até um instante ISO, com segundos: "em 42 s", "em 2 min 05 s", "agora". */
export function countdownText(value: string | null | undefined, now: Date = new Date()): string {
  const date = parseDate(value);
  if (!date) return "";
  const ms = date.getTime() - now.getTime();
  if (ms <= 500) return "agora";
  const total = Math.ceil(ms / 1000);
  if (total < 60) return `em ${total} s`;
  const minutes = Math.floor(total / 60);
  if (minutes < 60) return `em ${minutes} min ${String(total % 60).padStart(2, "0")} s`;
  return `em ${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
}

/** Duração entre dois instantes ISO; se `end` faltar e `live` for true, usa agora. */
export function formatDuration(start: string | null | undefined, end: string | null | undefined, live = false): string {
  const from = parseDate(start);
  if (!from) return "—";
  const to = parseDate(end) ?? (live ? new Date() : null);
  if (!to) return "—";
  return formatDurationMs(to.getTime() - from.getTime());
}

/** Id curto para exibir runs (os ids são UUIDs/strings longas). */
export function shortId(id: string, size = 8): string {
  return id.length > size ? id.slice(0, size) : id;
}

/** Representação compacta de um valor de parâmetro. */
export function formatValue(value: unknown): string {
  if (value === null || value === undefined) return "null";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

const PARAM_REF = /^\$\{param:([A-Za-z_][A-Za-z0-9_]*)\}$/;

/** Se o valor for uma referência "${param:nome}" a um parâmetro da pipeline, devolve o nome. */
export function paramReference(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const match = PARAM_REF.exec(value);
  return match?.[1] ?? null;
}

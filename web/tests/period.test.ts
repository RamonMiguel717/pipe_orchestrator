import { describe, expect, it } from "vitest";
import { isPeriodInverted, parseDateInput, periodToRange, toDateInputValue } from "../src/utils/period";

// As datas são construídas no fuso local (o mesmo da conversão), então os testes valem em qualquer fuso.
const localMidnight = (y: number, m: number, d: number) => new Date(y, m - 1, d).toISOString();

describe("parseDateInput / toDateInputValue", () => {
  it("lê AAAA-MM-DD como meia-noite local", () => {
    const date = parseDateInput("2026-11-25");
    expect(date).not.toBeNull();
    expect(date!.getFullYear()).toBe(2026);
    expect(date!.getMonth()).toBe(10);
    expect(date!.getDate()).toBe(25);
    expect(date!.getHours()).toBe(0);
  });

  it("rejeita valores vazios, mal formados ou datas inexistentes", () => {
    expect(parseDateInput("")).toBeNull();
    expect(parseDateInput(null)).toBeNull();
    expect(parseDateInput(undefined)).toBeNull();
    expect(parseDateInput("25/11/2026")).toBeNull();
    expect(parseDateInput("2026-02-30")).toBeNull();
    expect(parseDateInput("2026-13-01")).toBeNull();
  });

  it("faz o caminho inverso no fuso local", () => {
    expect(toDateInputValue(new Date(2026, 0, 5, 23, 59))).toBe("2026-01-05");
    expect(toDateInputValue(parseDateInput("2026-11-25")!)).toBe("2026-11-25");
  });
});

describe("periodToRange", () => {
  it("sem datas não filtra", () => {
    expect(periodToRange("", "")).toEqual({});
    expect(periodToRange(null, undefined)).toEqual({});
  });

  it("'de' vira since na meia-noite local do dia", () => {
    expect(periodToRange("2026-11-25", "")).toEqual({ since: localMidnight(2026, 11, 25) });
  });

  it("'até' vira until na meia-noite do dia seguinte (inclui o dia escolhido; until é exclusivo)", () => {
    expect(periodToRange("", "2026-11-25")).toEqual({ until: localMidnight(2026, 11, 26) });
  });

  it("o mesmo dia nos dois campos cobre exatamente 24 h locais", () => {
    expect(periodToRange("2026-11-25", "2026-11-25")).toEqual({
      since: localMidnight(2026, 11, 25),
      until: localMidnight(2026, 11, 26),
    });
  });

  it("vira o mês e o ano corretamente", () => {
    expect(periodToRange("", "2026-11-30").until).toBe(localMidnight(2026, 12, 1));
    expect(periodToRange("", "2026-12-31").until).toBe(localMidnight(2027, 1, 1));
    expect(periodToRange("", "2028-02-28").until).toBe(localMidnight(2028, 2, 29));
  });

  it("ignora datas inválidas", () => {
    expect(periodToRange("ontem", "2026-11-25")).toEqual({ until: localMidnight(2026, 11, 26) });
  });

  it("devolve ISO em UTC (com Z), como a API espera", () => {
    const { since, until } = periodToRange("2026-11-25", "2026-11-25");
    expect(since).toMatch(/Z$/);
    expect(until).toMatch(/Z$/);
    expect(new Date(until!).getTime() - new Date(since!).getTime()).toBeGreaterThanOrEqual(23 * 3600_000);
  });
});

describe("isPeriodInverted", () => {
  it("só acusa quando as duas datas existem e 'de' > 'até'", () => {
    expect(isPeriodInverted("2026-11-26", "2026-11-25")).toBe(true);
    expect(isPeriodInverted("2026-11-25", "2026-11-25")).toBe(false);
    expect(isPeriodInverted("2026-11-24", "2026-11-25")).toBe(false);
    expect(isPeriodInverted("", "2026-11-25")).toBe(false);
    expect(isPeriodInverted("2026-11-25", "")).toBe(false);
  });
});

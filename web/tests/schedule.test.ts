import { describe, expect, it } from "vitest";
import { MISSED_POLICIES, OVERLAP_POLICIES } from "../src/api/types";
import { triggerLabel } from "../src/i18n";
import {
  calendarDayDiff,
  COMMON_TIMEZONES,
  describeFire,
  LOCAL_TIMEZONE,
  missedPolicyHint,
  missedPolicyLabel,
  overlapPolicyHint,
  overlapPolicyLabel,
  scheduleSourceHint,
  scheduleSourceLabel,
  timezoneLabel,
  timezoneOptions,
  untilText,
} from "../src/utils/schedule";

// "agora" fixo numa quarta-feira, no fuso local de quem roda os testes
const NOW = new Date(2026, 10, 25, 10, 0, 0);
const at = (y: number, m: number, d: number, h: number, min: number) => new Date(y, m - 1, d, h, min).toISOString();

describe("rótulos de agendamento", () => {
  it("origem: código vs manual", () => {
    expect(scheduleSourceLabel("definition")).toBe("código");
    expect(scheduleSourceLabel("manual")).toBe("manual");
    expect(scheduleSourceLabel("outra")).toBe("outra");
    expect(scheduleSourceHint("definition")).toContain("schedule=");
    expect(scheduleSourceHint("outra")).toBe("");
  });

  it("todas as políticas têm rótulo e explicação em pt-BR", () => {
    for (const policy of MISSED_POLICIES) {
      expect(missedPolicyLabel(policy)).not.toBe(policy);
      expect(missedPolicyHint(policy).length).toBeGreaterThan(10);
    }
    for (const policy of OVERLAP_POLICIES) {
      expect(overlapPolicyLabel(policy)).not.toBe(policy);
      expect(overlapPolicyHint(policy).length).toBeGreaterThan(10);
    }
    expect(missedPolicyLabel("skip")).toBe("Pular");
    expect(missedPolicyLabel("run_once")).toBe("Executar uma vez");
    expect(missedPolicyLabel("run_all")).toBe("Executar todos");
    expect(overlapPolicyLabel("queue")).toBe("Enfileirar");
    expect(missedPolicyLabel("nova")).toBe("nova");
    expect(overlapPolicyHint("nova")).toBe("");
  });

  it("fuso 'local' é explicado; nomes IANA ficam como estão", () => {
    expect(timezoneLabel(LOCAL_TIMEZONE)).toContain("local");
    expect(timezoneLabel(LOCAL_TIMEZONE)).not.toBe("local");
    expect(timezoneLabel("America/Sao_Paulo")).toBe("America/Sao_Paulo");
  });

  it("opções de fuso: local primeiro, o do navegador se faltar, sem repetir", () => {
    expect(timezoneOptions(null)[0]).toBe("local");
    expect(timezoneOptions(null)).toEqual(["local", ...COMMON_TIMEZONES]);
    expect(timezoneOptions("Asia/Tokyo").slice(0, 2)).toEqual(["local", "Asia/Tokyo"]);
    const withCommon = timezoneOptions("America/Sao_Paulo");
    expect(withCommon.filter((tz) => tz === "America/Sao_Paulo")).toHaveLength(1);
  });

  it("gatilho de run criado pelo agendador", () => {
    expect(triggerLabel("schedule")).toBe("agendamento");
    expect(triggerLabel("manual")).toBe("manual");
  });
});

describe("describeFire", () => {
  it("hoje / amanhã / ontem com hora local", () => {
    expect(describeFire(at(2026, 11, 25, 14, 5), NOW)).toBe("hoje às 14:05");
    expect(describeFire(at(2026, 11, 26, 6, 0), NOW)).toBe("amanhã às 06:00");
    expect(describeFire(at(2026, 11, 24, 23, 0), NOW)).toBe("ontem às 23:00");
  });

  it("dentro da semana mostra o dia da semana e a data", () => {
    const text = describeFire(at(2026, 11, 28, 6, 0), NOW); // sábado
    expect(text).toMatch(/^s[áa]b/i);
    expect(text).toContain("28/11");
    expect(text.endsWith("às 06:00")).toBe(true);
  });

  it("mais longe mostra a data; com ano quando muda o ano", () => {
    expect(describeFire(at(2026, 12, 20, 6, 0), NOW)).toBe("20/12 às 06:00");
    expect(describeFire(at(2027, 1, 3, 6, 0), NOW)).toBe("03/01/2027 às 06:00");
  });

  it("sem valor devolve o substituto", () => {
    expect(describeFire(null, NOW)).toBe("—");
    expect(describeFire("lixo", NOW, "nunca")).toBe("nunca");
  });

  it("diferença em dias de calendário ignora a hora", () => {
    expect(calendarDayDiff(new Date(2026, 10, 26, 0, 1), new Date(2026, 10, 25, 23, 59))).toBe(1);
    expect(calendarDayDiff(new Date(2026, 10, 25, 0, 0), new Date(2026, 10, 25, 23, 59))).toBe(0);
  });
});

describe("untilText", () => {
  it("formata a distância até o disparo", () => {
    expect(untilText(at(2026, 11, 25, 10, 0), new Date(2026, 10, 25, 9, 59, 30))).toBe("em menos de 1 min");
    expect(untilText(at(2026, 11, 25, 10, 12), NOW)).toBe("em 12 min");
    expect(untilText(at(2026, 11, 25, 13, 0), NOW)).toBe("em 3 h");
    expect(untilText(at(2026, 11, 25, 13, 5), NOW)).toBe("em 3 h 05 min");
    expect(untilText(at(2026, 11, 28, 10, 0), NOW)).toBe("em 3 dias");
    expect(untilText(at(2026, 11, 25, 9, 0), NOW)).toBe("agora");
    expect(untilText(null, NOW)).toBe("");
  });
});

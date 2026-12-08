import { describe, expect, it } from "vitest";
import type { AttemptOut, TaskRunOut } from "../src/api/types";
import {
  attemptChipLabel,
  attemptDurationText,
  latestAttemptNumber,
  pickDefaultTask,
  resolveAttempt,
  taskDurationText,
} from "../src/utils/attempts";

function attempt(number: number, state: AttemptOut["state"], start: string | null, end: string | null): AttemptOut {
  return {
    number,
    state,
    executor: "local",
    started_at: start,
    finished_at: end,
    exit_code: state === "FAILED" ? 1 : state === "SUCCESS" ? 0 : null,
    error: state === "FAILED" ? "falhou" : null,
    has_outputs: state === "SUCCESS",
  };
}

const retried: TaskRunOut = {
  task_id: "instavel",
  type: "step",
  state: "SUCCESS",
  current_attempt: 3,
  max_attempts: 3,
  error: null,
  attempts: [
    attempt(1, "FAILED", "2026-11-25T10:00:00Z", "2026-11-25T10:00:00.400Z"),
    attempt(2, "FAILED", "2026-11-25T10:00:01Z", "2026-11-25T10:00:01.500Z"),
    attempt(3, "SUCCESS", "2026-11-25T10:00:03Z", "2026-11-25T10:00:05Z"),
  ],
};

describe("attemptChipLabel", () => {
  it("número · estado em pt-BR", () => {
    expect(attemptChipLabel({ number: 1, state: "FAILED" })).toBe("1 · Falhou");
    expect(attemptChipLabel({ number: 2, state: "SUCCESS" })).toBe("2 · Sucesso");
    expect(attemptChipLabel({ number: 3, state: "CANCELLED" })).toBe("3 · Cancelado");
    expect(attemptChipLabel({ number: 4, state: "RUNNING" })).toBe("4 · Executando");
  });
});

describe("durações", () => {
  it("de cada tentativa", () => {
    expect(retried.attempts.map((a) => attemptDurationText(a, false))).toEqual(["400 ms", "500 ms", "2 s"]);
  });

  it("tentativa sem início não tem duração", () => {
    expect(attemptDurationText(attempt(1, "QUEUED", null, null), true)).toBe("—");
  });

  it("do passo: da primeira tentativa ao fim da última, incluindo as esperas", () => {
    expect(taskDurationText(retried, false)).toBe("5 s");
  });

  it("passo sem tentativas", () => {
    expect(taskDurationText({ state: "CANCELLED", attempts: [] }, false)).toBe("—");
  });

  it("passo terminado não conta até agora mesmo com o run ao vivo", () => {
    expect(taskDurationText(retried, true)).toBe("5 s");
  });
});

describe("qual tentativa mostrar", () => {
  it("padrão é a mais recente", () => {
    expect(latestAttemptNumber(retried)).toBe(3);
    expect(resolveAttempt(retried, null)).toBe(3);
  });

  it("respeita a escolha se ela existir", () => {
    expect(resolveAttempt(retried, 1)).toBe(1);
    expect(resolveAttempt(retried, 9)).toBe(3);
  });

  it("sem passo ou sem tentativas devolve 0", () => {
    expect(resolveAttempt(null, 1)).toBe(0);
    expect(resolveAttempt({ current_attempt: 0, attempts: [] }, null)).toBe(0);
  });

  it("em RETRY_WAIT a última tentativa (que falhou) continua sendo a padrão", () => {
    const waiting = { current_attempt: 1, attempts: [retried.attempts[0]!] };
    expect(resolveAttempt(waiting, null)).toBe(1);
  });
});

describe("pickDefaultTask", () => {
  it("prefere o que roda, depois o que espera nova tentativa, depois o que falhou", () => {
    expect(
      pickDefaultTask([
        { task_id: "a", state: "SUCCESS" },
        { task_id: "b", state: "FAILED" },
        { task_id: "c", state: "RETRY_WAIT" },
      ]),
    ).toBe("c");
    expect(
      pickDefaultTask([
        { task_id: "a", state: "RETRY_WAIT" },
        { task_id: "b", state: "RUNNING" },
      ]),
    ).toBe("b");
    expect(
      pickDefaultTask([
        { task_id: "a", state: "SUCCESS" },
        { task_id: "b", state: "FAILED" },
      ]),
    ).toBe("b");
    expect(pickDefaultTask([{ task_id: "a", state: "SUCCESS" }])).toBe("a");
    expect(pickDefaultTask([])).toBeNull();
  });
});

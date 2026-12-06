import { describe, expect, it } from "vitest";
import { applyPullEvent, isPulling, type PullProgress, type PullsByTask, pullText } from "../src/utils/pull";

const step = (state: PullsByTask): PullProgress => {
  const progress = state.carregar;
  if (!progress) throw new Error("sem progresso para o passo");
  return progress;
};

const ev = (data: object) => JSON.stringify({ run_id: "r", task_id: "carregar", image: "python:3.12-slim", ...data });

describe("progresso do download da imagem", () => {
  it("acompanha início, porcentagem e fim por passo", () => {
    let state = applyPullEvent({}, ev({ status: "started", percent: 0 }));
    expect(isPulling(step(state))).toBe(true);
    expect(pullText(step(state))).toBe("Baixando a imagem python:3.12-slim…");
    state = applyPullEvent(state, ev({ status: "downloading", percent: 45.6 }));
    expect(pullText(step(state))).toBe("Baixando a imagem python:3.12-slim… 46%");
    state = applyPullEvent(state, ev({ status: "downloading", percent: null }));
    expect(step(state).percent).toBe(46);
    state = applyPullEvent(state, ev({ status: "done", percent: 100 }));
    expect(isPulling(step(state))).toBe(false);
  });

  it("guarda o erro de uma falha e ignora dados inválidos", () => {
    const failed = applyPullEvent({}, ev({ status: "failed", error: "not found" }));
    expect(failed.carregar).toMatchObject({ status: "failed", error: "not found" });
    expect(applyPullEvent(failed, "não é json")).toBe(failed);
    expect(applyPullEvent(failed, JSON.stringify({ task_id: "x", status: "outro" }))).toBe(failed);
    expect(applyPullEvent(failed, JSON.stringify({ status: "done" }))).toBe(failed);
  });
});

import { describe, expect, it } from "vitest";
import { parseMaxParallel } from "../src/components/MaxParallelRunsEditor";

describe("parseMaxParallel", () => {
  it("aceita inteiros de 1 a 100 (limites do PATCH /pipelines)", () => {
    expect(parseMaxParallel("1")).toBe(1);
    expect(parseMaxParallel(" 3 ")).toBe(3);
    expect(parseMaxParallel("100")).toBe(100);
  });

  it("recusa vazio, zero, negativo, decimal e acima do teto", () => {
    for (const value of ["", "0", "-1", "2.5", "101", "abc", "1e2"]) {
      expect(parseMaxParallel(value), value).toBeNull();
    }
  });
});

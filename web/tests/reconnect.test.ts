import { describe, expect, it } from "vitest";
import { reconnectDelayMs } from "../src/api/useSse";

describe("reconexão do fluxo de eventos (D-11)", () => {
  it("espera 1, 2, 4 e 8 s e depois fica em 15 s", () => {
    expect([1, 2, 3, 4, 5, 6, 20].map(reconnectDelayMs)).toEqual([1000, 2000, 4000, 8000, 15000, 15000, 15000]);
  });
});

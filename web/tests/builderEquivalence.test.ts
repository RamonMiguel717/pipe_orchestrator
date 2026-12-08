/**
 * S3-12 — as três pipelines de referência montadas com as ações do construtor da interface geram a
 * mesma IR (forma semântica) que as tags. A forma esperada é a mesma do teste em Python:
 * tests/equivalence/fixtures/<nome>.semantic.json.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { ActionType, PipelineIR } from "../src/api/types";
import { builderReducer, initialState, type BuilderAction, type BuilderState } from "../src/builder/history";
import { draftToIr } from "../src/builder/model";
import { validateDraft } from "../src/builder/validate";

const FIXTURES = resolve(__dirname, "../../tests/equivalence/fixtures");

function expected(name: string): unknown {
  return JSON.parse(readFileSync(resolve(FIXTURES, `${name}.semantic.json`), "utf-8"));
}

/** Mesma forma de tests/helpers/builder.py::semantic_view (canonical_dict sem origem e sem código). */
function semantic(ir: PipelineIR): unknown {
  const copy = JSON.parse(JSON.stringify(ir)) as PipelineIR;
  const { source: _source, ...pipeline } = copy.pipeline;
  const tasks = copy.tasks
    .map((task) => {
      const { code: _code, ...rest } = task;
      return { ...rest, after: [...rest.after].sort() };
    })
    .sort((a, b) => (a.id < b.id ? -1 : 1));
  return { ...copy, pipeline, tasks };
}

/** Roteiro de uso da tela: cada bloco sai da paleta, ganha nome, código e ligações. */
class Session {
  state: BuilderState;
  clock = 0;

  constructor(name: string, description: string, schedule = "") {
    this.state = initialState({ name: "", description: "", schedule: "", blocks: [] });
    this.do({ type: "meta", patch: { name } });
    this.do({ type: "meta", patch: { description } });
    if (schedule) this.do({ type: "meta", patch: { schedule } });
  }

  do(action: BuilderAction): this {
    this.clock += 5000; // ações separadas no tempo: cada uma vira um passo do desfazer
    const timed = "at" in action || action.type === "meta" || action.type === "code" || action.type === "param";
    this.state = builderReducer(this.state, timed ? ({ ...action, at: this.clock } as BuilderAction) : action);
    return this;
  }

  /** Paleta → renomear → escrever o código, como alguém faria na tela. */
  add(type: ActionType, name: string, source?: string): this {
    this.do({ type: "add", blockType: type });
    const added = this.state.added!;
    this.do({ type: "rename", id: added, to: name });
    if (source !== undefined) this.do({ type: "code", id: name, source });
    return this;
  }

  link(source: string, target: string, param: string): this {
    return this.do({ type: "connect", source, target, param });
  }

  ir(): PipelineIR {
    expect(validateDraft(this.state.present)).toEqual([]);
    return draftToIr(this.state.present);
  }
}

describe("equivalência tags ≡ construtor da interface (S3-12)", () => {
  it("linear", () => {
    const s = new Session("linear", "Lê os pedidos, soma com a taxa e grava o total.")
      .add("extract", "ler_pedidos", "def ler_pedidos():\n    return []\n")
      .add("transform", "somar", "def somar(pedidos, taxa=0.1):\n    return 0\n")
      .link("ler_pedidos", "somar", "pedidos")
      .do({ type: "param", id: "somar", name: "taxa", value: 0.2 })
      .add("load", "gravar", "def gravar(total):\n    return total\n")
      .link("somar", "gravar", "total")
      .do({ type: "props", id: "ler_pedidos", patch: { retries: 1 } })
      .do({ type: "props", id: "gravar", patch: { timeoutS: 60 } });
    expect(semantic(s.ir())).toEqual(expected("linear"));
  });

  it("fan_out_in", () => {
    const s = new Session(
      "fan_out_in",
      "Um número vira três listas em paralelo, que são juntadas e salvas.",
      "30 7 * * 1-5",
    ).add("extract", "origem", "def origem():\n    return []\n");
    for (const name of ["pares", "impares", "quadrados"]) {
      s.add("transform", name, `def ${name}(numeros):\n    return numeros\n`).link("origem", name, "numeros");
    }
    s.add("step", "juntar", "def juntar(pares, impares, quadrados):\n    return {}\n")
      .link("pares", "juntar", "pares")
      .link("impares", "juntar", "impares")
      .link("quadrados", "juntar", "quadrados")
      .add("load", "salvar", "def salvar(resumo, destino='resumo.json'):\n    return destino\n")
      .link("juntar", "salvar", "resumo");
    expect(semantic(s.ir())).toEqual(expected("fan_out_in"));
  });

  it("portao_wait_for: portão automático, ordem explícita, Docker e contêiner", () => {
    const s = new Session(
      "portao_wait_for",
      "O teste é portão para o resto; o aviso espera a publicação e o arquivo.",
    )
      .add("extract", "ler_arquivo", "def ler_arquivo():\n    return []\n")
      .add("test", "conferir", "def conferir(linhas):\n    assert linhas\n")
      .link("ler_arquivo", "conferir", "linhas")
      // os blocos abaixo saem da paleta já esperando o portão (DoR-5)
      .add("step", "ordenar", "def ordenar(linhas):\n    return linhas\n")
      .link("ler_arquivo", "ordenar", "linhas")
      .do({ type: "props", id: "ordenar", patch: { retries: 2 } })
      .add("load", "publicar", "def publicar(ordenadas):\n    return 0\n")
      .link("ordenar", "publicar", "ordenadas")
      .do({
        type: "props",
        id: "publicar",
        patch: { executor: { kind: "docker", image: "python:3.12-slim", env: { MODO: "teste" } } },
      })
      .add("container", "arquivar")
      .do({ type: "addAfter", target: "arquivar", source: "publicar" })
      .add("notify", "avisar", "def avisar(canal='email'):\n    print(canal)\n")
      .do({ type: "addAfter", target: "avisar", source: "publicar" })
      .do({ type: "addAfter", target: "avisar", source: "arquivar" });

    const blocks = new Map(s.state.present.blocks.map((b) => [b.id, b]));
    expect(blocks.get("ordenar")!.after).toEqual(["conferir"]);
    expect(blocks.get("arquivar")!.after).toEqual(["conferir", "publicar"]);
    expect(semantic(s.ir())).toEqual(expected("portao_wait_for"));
  });
});

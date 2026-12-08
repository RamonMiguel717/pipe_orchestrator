/** S3-06 — validação no cliente antes de salvar: ciclo, parâmetro sem ligação, nome duplicado, Docker sem imagem. */
import { describe, expect, it } from "vitest";
import { builderReducer, initialState, type BuilderAction } from "../src/builder/history";
import { MAX_BLOCK_BYTES, MAX_BLOCKS, newBlock, type Block, type PipelineDraft } from "../src/builder/model";
import { parseSignature } from "../src/builder/signature";
import { cycleBlocks, validateDraft, wouldCycle } from "../src/builder/validate";

function block(id: string, source: string, extra: Partial<Block> = {}): Block {
  return {
    id,
    type: "step",
    source,
    inputs: {},
    after: [],
    retries: 0,
    timeoutS: null,
    executor: { kind: "local" },
    params: {},
    ...extra,
  };
}

function draft(blocks: Block[], name = "minha_pipeline"): PipelineDraft {
  return { name, description: "", schedule: "", blocks };
}

const messages = (d: PipelineDraft) => validateDraft(d).map((p) => p.message);

describe("validateDraft", () => {
  it("aceita uma pipeline correta", () => {
    const d = draft([
      block("ler", "def ler():\n    return [1]\n", { type: "extract" }),
      block("somar", "def somar(dados, fator=2):\n    return sum(dados) * fator\n", { inputs: { dados: "ler" } }),
    ]);
    expect(validateDraft(d)).toEqual([]);
  });

  it("aponta o ciclo com os blocos envolvidos", () => {
    const d = draft([
      block("a", "def a(x):\n    return x\n", { inputs: { x: "b" } }),
      block("b", "def b(y):\n    return y\n", { inputs: { y: "a" } }),
    ]);
    const problems = validateDraft(d);
    expect(problems).toContainEqual(
      expect.objectContaining({ block: "a", message: "Há um ciclo entre os blocos a, b: um depende do outro." }),
    );
    expect(cycleBlocks(d.blocks)).toEqual(["a", "b"]);
  });

  it("ciclo também por ligação de ordem", () => {
    const d = draft([
      block("a", "def a():\n    return 1\n", { after: ["b"] }),
      block("b", "def b():\n    return 1\n", { after: ["a"] }),
    ]);
    expect(messages(d).some((m) => m.startsWith("Há um ciclo"))).toBe(true);
  });

  it("parâmetro sem ligação, sem valor e sem valor padrão", () => {
    const d = draft([block("passo", "def passo(entrada, vezes=1):\n    return entrada\n")]);
    const problems = validateDraft(d);
    expect(problems).toEqual([
      {
        block: "passo",
        line: 1,
        message: "bloco 'passo': o parâmetro 'entrada' não tem ligação, valor nem valor padrão.",
      },
    ]);
    // com valor nas propriedades, passa
    d.blocks[0]!.params = { entrada: 3 };
    expect(validateDraft(d)).toEqual([]);
  });

  it("nome de bloco duplicado", () => {
    const d = draft([block("dup", "def dup():\n    return 1\n"), block("dup", "def dup():\n    return 2\n")]);
    expect(messages(d)).toContain("Há mais de um bloco chamado 'dup'.");
  });

  it("Docker sem imagem", () => {
    const d = draft([block("roda", "def roda():\n    return 1\n", { executor: { kind: "docker", image: "  " } })]);
    expect(validateDraft(d)).toContainEqual({
      block: "roda",
      message: "bloco 'roda': roda no Docker, mas falta a imagem.",
      line: undefined,
    });
  });

  it("contêiner precisa de imagem e comando", () => {
    const d = draft([
      block("c", "", {
        type: "container",
        executor: { kind: "docker", image: "alpine:3.20" },
        params: { command: "" },
      }),
    ]);
    expect(messages(d)).toContain("bloco 'c': informe o comando do contêiner.");
  });

  it("função ausente, *args e ligação para parâmetro que não existe", () => {
    expect(messages(draft([block("p", "def outro():\n    return 1\n")]))).toEqual([
      "bloco 'p': o código precisa definir a função p(...).",
    ]);
    expect(messages(draft([block("p", "def p(*itens):\n    return 1\n")]))[0]).toContain("*args e **kwargs");
    const extra = draft([
      block("a", "def a():\n    return 1\n"),
      block("b", "def b():\n    return 1\n", { inputs: { x: "a" } }),
    ]);
    expect(messages(extra)).toContain("bloco 'b': 'x' não é parâmetro da função do bloco.");
  });

  it("nome da pipeline, pipeline vazia e limites da DoR-6", () => {
    expect(messages(draft([], ""))).toEqual(["Dê um nome à pipeline.", "Adicione pelo menos um bloco."]);
    expect(messages(draft([], "com espaço"))[0]).toBe("O nome da pipeline aceita letras, números, _ e -.");
    const big = draft([block("g", `def g():\n    return 1\n# ${"x".repeat(MAX_BLOCK_BYTES)}\n`)]);
    expect(messages(big)[0]).toMatch(/^bloco 'g': o código tem \d+ KB; o limite é 64 KB por bloco\.$/);
    const many = draft(
      Array.from({ length: MAX_BLOCKS + 1 }, (_, i) => block(`b${i}`, `def b${i}():\n    return ${i}\n`)),
    );
    expect(messages(many)).toContain(`A pipeline tem ${MAX_BLOCKS + 1} blocos; o limite é ${MAX_BLOCKS}.`);
  });

  it("bloco que depende de outro que não existe", () => {
    const d = draft([block("a", "def a():\n    return 1\n", { after: ["sumiu"] })]);
    expect(messages(d)).toContain("bloco 'a': depende de 'sumiu', que não existe.");
  });

  it("wouldCycle impede ligar de volta", () => {
    const blocks = [
      block("a", "def a():\n    return 1\n"),
      block("b", "def b(x):\n    return x\n", { inputs: { x: "a" } }),
    ];
    expect(wouldCycle(blocks, "b", "a")).toBe(true);
    expect(wouldCycle(blocks, "a", "a")).toBe(true);
    expect(wouldCycle(blocks, "a", "b")).toBe(false);
  });
});

describe("parseSignature (portas da assinatura, DoR-4)", () => {
  it("lê parâmetros, valores padrão, anotações e só-nomeados", () => {
    const sig = parseSignature(
      "import os\n\nasync def f(a, b: int = 2, /, c: dict[str, int] = {'x': 1}, *, d, e=(1, 2)):\n    pass\n",
      "f",
    );
    expect(sig).toEqual({
      ok: true,
      line: 3,
      ports: [
        { name: "a", hasDefault: false },
        { name: "b", hasDefault: true },
        { name: "c", hasDefault: true },
        { name: "d", hasDefault: false },
        { name: "e", hasDefault: true },
      ],
    });
  });

  it("assinatura em várias linhas, com comentário e texto com vírgula e parêntese", () => {
    const sig = parseSignature('def g(\n    x,  # entrada, a principal\n    y="a,(b",\n):\n    return x\n', "g");
    expect(sig.ok && sig.ports).toEqual([
      { name: "x", hasDefault: false },
      { name: "y", hasDefault: true },
    ]);
  });

  it("recusa *args/**kwargs e aponta função ausente ou incompleta", () => {
    expect(parseSignature("def h(**k):\n    pass\n", "h")).toMatchObject({ ok: false, reason: "varargs" });
    expect(parseSignature("def outra():\n    pass\n", "h")).toMatchObject({ ok: false, reason: "no_function" });
    expect(parseSignature("def h(a, b\n", "h")).toMatchObject({ ok: false, reason: "unclosed" });
    // função aninhada não conta: precisa estar no nível de cima
    expect(parseSignature("class C:\n    def h(self):\n        pass\n", "h")).toMatchObject({ ok: false });
  });
});

describe("desfazer e refazer (DoR-8)", () => {
  const run = (actions: BuilderAction[]) =>
    actions.reduce(builderReducer, initialState({ name: "p", description: "", schedule: "", blocks: [] }));

  it("adiciona, renomeia, desfaz e refaz", () => {
    let state = run([
      { type: "add", blockType: "extract" },
      { type: "add", blockType: "transform" },
      { type: "connect", source: "extrair", target: "transformar", param: "dados" },
      { type: "rename", id: "extrair", to: "ler_vendas" },
    ]);
    const [ler, transformar] = state.present.blocks;
    expect(ler!.id).toBe("ler_vendas");
    expect(ler!.source.startsWith("def ler_vendas():")).toBe(true);
    expect(transformar!.inputs).toEqual({ dados: "ler_vendas" });
    state = builderReducer(state, { type: "undo" });
    expect(state.present.blocks[0]!.id).toBe("extrair");
    expect(state.present.blocks[1]!.inputs).toEqual({ dados: "extrair" });
    state = builderReducer(state, { type: "redo" });
    expect(state.present.blocks[0]!.id).toBe("ler_vendas");
  });

  it("digitação seguida no código vira um passo só; o histórico guarda até 50 passos", () => {
    let state = run([{ type: "add", blockType: "step" }]);
    for (let i = 0; i < 5; i += 1) {
      state = builderReducer(state, {
        type: "code",
        id: "passo",
        source: `def passo(entrada):\n    return ${i}\n`,
        at: 1000 + i * 100,
      });
    }
    expect(state.past.length).toBe(2); // vazio → bloco → código
    const many = Array.from({ length: 70 }, (_, i): BuilderAction => ({
      type: "meta",
      patch: { description: `d${i}` },
      at: i * 5000 + 10_000,
    }));
    state = many.reduce(builderReducer, state);
    expect(state.past.length).toBe(50);
  });

  it("ação que não muda nada não vira passo de desfazer (o editor avisa mudança com o mesmo texto)", () => {
    let state = run([
      { type: "add", blockType: "extract" },
      { type: "add", blockType: "load" },
    ]);
    const before = state.past.length;
    const same = state.present.blocks[1]!.source;
    state = builderReducer(state, { type: "code", id: "carregar", source: same, at: 99_000 });
    state = builderReducer(state, { type: "props", id: "carregar", patch: { retries: 0 } });
    expect(state.past.length).toBe(before);
    // o primeiro desfazer tira de fato o último bloco
    state = builderReducer(state, { type: "undo" });
    expect(state.present.blocks.map((b) => b.id)).toEqual(["extrair"]);
  });

  it("remover tira as ligações que chegavam ao bloco", () => {
    const state = run([
      { type: "add", blockType: "extract" },
      { type: "add", blockType: "load" },
      { type: "connect", source: "extrair", target: "carregar", param: "dados" },
      { type: "addAfter", target: "carregar", source: "extrair" },
      { type: "remove", id: "extrair" },
    ]);
    expect(state.present.blocks.map((b) => b.id)).toEqual(["carregar"]);
    expect(state.present.blocks[0]!.inputs).toEqual({});
    expect(state.present.blocks[0]!.after).toEqual([]);
  });
});

describe("portão do teste (DoR-5)", () => {
  it("um bloco adicionado depois de um test espera por ele", () => {
    const extrair = newBlock("extract", []);
    const testar = newBlock("test", [extrair]);
    const carregar = newBlock("load", [extrair, testar]);
    expect(extrair.after).toEqual([]);
    expect(testar.after).toEqual([]);
    expect(carregar.after).toEqual(["testar"]);
  });
});

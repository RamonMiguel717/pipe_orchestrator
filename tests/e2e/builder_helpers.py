"""Ações do construtor de blocos usadas pelos testes de ponta a ponta da Sprint 3."""

from __future__ import annotations

from playwright.sync_api import Locator, Page, expect

from tests.e2e.conftest import open_ui
from tests.integration.conftest import ServerHandle


def open_builder(page: Page, server: ServerHandle, path: str = "/builder/new") -> Page:
    page.set_default_timeout(15_000)
    page.set_viewport_size({"width": 1440, "height": 1000})
    open_ui(page, server, path)
    expect(page.get_by_test_id("builder")).to_be_visible()
    return page


def add_block(page: Page, type_: str) -> str:
    """Adiciona um bloco pela paleta e devolve o nome que ele recebeu (fica selecionado)."""
    nodes = page.locator("[data-testid^='block-node-']")
    before = set(nodes.evaluate_all("els => els.map(e => e.dataset.testid.slice('block-node-'.length))"))
    page.get_by_test_id(f"palette-{type_}").click()
    expect(nodes).to_have_count(len(before) + 1)
    now = set(nodes.evaluate_all("els => els.map(e => e.dataset.testid.slice('block-node-'.length))"))
    (name,) = now - before
    expect(page.get_by_test_id("prop-name")).to_have_value(name)
    return name


def select_block(page: Page, block: str) -> None:
    page.get_by_test_id("block-select").select_option(block)
    expect(page.get_by_test_id("prop-name")).to_have_value(block)


def rename(page: Page, block: str, to: str) -> None:
    select_block(page, block)
    field = page.get_by_test_id("prop-name")
    field.fill(to)
    field.press("Enter")
    expect(page.get_by_test_id(f"block-node-{to}")).to_be_visible()


def editor(page: Page) -> Locator:
    return page.get_by_test_id("builder-code").locator(".monaco-editor")


def set_code(page: Page, source: str) -> None:
    """Troca todo o código do bloco selecionado, como colar no editor (sem autoindentação)."""
    ed = editor(page)
    expect(ed).to_be_visible()
    ed.locator(".view-lines").click()
    page.keyboard.press("Control+A")
    # colar: digitar faria o Monaco reindentar cada linha nova
    page.evaluate(
        """(text) => {
            const data = new DataTransfer();
            data.setData("text/plain", text);
            const init = { clipboardData: data, bubbles: true, cancelable: true };
            document.activeElement.dispatchEvent(new ClipboardEvent("paste", init));
        }""",
        source,
    )
    expect(ed.locator(".view-lines")).to_contain_text(source.split("\n", 1)[0].split("(")[0])


def code_text(page: Page) -> str:
    """Texto visível do editor (o Monaco usa espaço não separável na tela)."""
    lines = editor(page).locator(".view-line").all_inner_texts()
    return "\n".join(line.replace(" ", " ") for line in lines)


def settle(page: Page) -> None:
    """Espera o desenho parar de se reenquadrar (acontece logo depois de um bloco ou ligação nova)."""
    page.wait_for_function(
        """() => new Promise((done) => {
            const read = () => document.querySelector(".react-flow__viewport")?.style.transform ?? "";
            const first = read();
            setTimeout(() => done(read() === first), 150);
        })"""
    )


def link(page: Page, source: str, target: str, param: str) -> None:
    """Liga a saída de `source` ao parâmetro `param` de `target` arrastando no desenho."""
    settle(page)
    page.get_by_test_id(f"out-{source}").drag_to(
        page.locator(f"[data-testid='port-{target}-{param}'] .react-flow__handle")
    )
    expect(page.locator(f"[data-testid='port-{target}-{param}']")).to_have_class("block-port linked")


def save(page: Page) -> str:
    page.get_by_test_id("builder-save").click()
    notice = page.get_by_test_id("builder-notice")
    expect(notice).to_be_visible()
    return notice.inner_text()


def wait_server_ok(page: Page) -> None:
    """Espera o servidor conferir a pipeline (S3-07) sem apontar problemas."""
    expect(page.get_by_test_id("problems-ok")).to_have_text(
        "O servidor conferiu: pipeline válida.", timeout=10_000
    )

"""S0-38 — interface servida em `/`, API em `/api/v1`, textos em pt-BR, token pelo hash."""

from __future__ import annotations

import re

import httpx
import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import open_ui, skip_without_ui

skip_without_ui()
pytestmark = pytest.mark.e2e


def test_ui_is_served_at_root_with_spa_fallback(live_server):
    index = httpx.get(live_server.base_url + "/")
    assert index.status_code == 200
    assert index.headers["content-type"].startswith("text/html")
    assert '<div id="root">' in index.text
    assert 'lang="pt-BR"' in index.text

    # rotas da SPA caem no index.html; a API continua em /api/v1 (401 sem token, formato único)
    deep = httpx.get(live_server.base_url + "/pipelines/qualquer")
    assert deep.status_code == 200 and '<div id="root">' in deep.text
    api = httpx.get(live_server.base_url + "/api/v1/pipelines")
    assert api.status_code == 401 and api.json()["error"]["code"] == "unauthorized"

    # os assets referenciados pelo index existem
    scripts = re.findall(r'src="(/assets/[^"]+\.js)"', index.text)
    assert scripts, "index.html sem script em /assets"
    asset = httpx.get(live_server.base_url + scripts[0])
    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]


def test_token_in_hash_is_stored_and_removed(live_server, page: Page):
    open_ui(page, live_server, "/")  # como `pipeorc ui`: a raiz leva à Visão geral (S4-01)
    assert page.evaluate("localStorage.getItem('pipeorc.token')") == live_server.token
    assert "token=" not in page.url
    expect(page).to_have_url(re.compile(r"/overview$"))


def test_ptbr_texts_and_layout(ui: Page):
    header = ui.get_by_test_id("app-header")
    expect(header).to_contain_text("pipeorc")
    expect(header.get_by_role("link", name="Pipelines")).to_be_visible()
    expect(header.get_by_role("link", name="Runs")).to_be_visible()
    expect(ui.get_by_test_id("executor-local")).to_contain_text("Local")
    expect(ui.get_by_test_id("executor-local")).to_contain_text("pronto")
    expect(ui.get_by_test_id("footer-version")).to_contain_text("versão")
    # sem pipelines registradas: estado vazio em pt-BR
    expect(ui.get_by_text("Nenhuma pipeline registrada.")).to_be_visible()
    assert ui.locator("html").get_attribute("lang") == "pt-BR"
    expect(ui).to_have_title("pipeorc")


def test_connect_screen_without_token(live_server, page: Page):
    open_ui(page, live_server, with_token=False)
    screen = page.get_by_test_id("connect-screen")
    expect(screen).to_be_visible()
    expect(screen).to_contain_text("Conectar ao pipeorc")
    expect(screen).to_contain_text("pipeorc init")
    expect(screen).to_contain_text("config.toml")
    expect(screen).to_contain_text("pipeorc ui")
    # submeter vazio avisa; colar o token conecta
    page.get_by_test_id("token-submit").click()
    expect(screen).to_contain_text("Informe o token para continuar.")
    page.get_by_test_id("token-input").fill(live_server.token)
    page.get_by_test_id("token-submit").click()
    expect(page.get_by_test_id("app-header")).to_be_visible()
    expect(page.get_by_test_id("executor-local")).to_contain_text("pronto")


def test_invalid_token_returns_to_connect_screen(live_server, page: Page):
    page.goto(f"{live_server.base_url}/#token=po_token_invalido")
    screen = page.get_by_test_id("connect-screen")
    expect(screen).to_be_visible()
    expect(screen).to_contain_text("O servidor recusou o token.")
    assert page.evaluate("localStorage.getItem('pipeorc.token')") is None

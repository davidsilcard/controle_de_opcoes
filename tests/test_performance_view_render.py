from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect

from opcoes.finance import TransactionType
from opcoes.web import create_app
from opcoes.wheel_cycles import build_wheel_cycle_metrics


def _option(
    position_id: int,
    ticker: str,
    *,
    strategy: str,
    strike: float | None,
    expiry: str | None,
    capital: float | None,
    exit_reason: str = "Expiracao",
    shared_fee_note_ref: str | None = None,
) -> dict:
    return {
        "id": position_id,
        "ticker": ticker,
        "underlying": "BBAS3" if strategy == "cash_put" else "PETR4",
        "strategy_tag": strategy,
        "side": "short",
        "status": "closed",
        "trade_date": "2026-03-23",
        "exit_date": "2026-04-17",
        "exit_reason": exit_reason,
        "qty": 100,
        "contract_strike": strike,
        "contract_expiry": expiry,
        "capital_committed": capital,
        "shared_fee_pending": bool(shared_fee_note_ref),
        "shared_fee_note_ref": shared_fee_note_ref,
        "is_simulated": False,
    }


def test_performance_browser_shows_scoped_coverage_and_empty_mode(browser, monkeypatch):
    position = _option(66, "CMIGT111", strategy="cash_put", strike=10.96,
                       expiry="2026-08-21", capital=23016)
    position.update(trade_date="2026-07-21", exit_date="2026-08-20", exit_reason="Exercício",
                    underlying="CMIG4", performance_source_ref="Nota BTG 33861523")
    position["contract_field_reviews"] = {"contract_strike": {
        "state": "requires_review", "source": "Histórico da série", "date": "2026-11-30",
        "reason": "Conferir o strike original", "value": 10.96,
    }}
    sums = {66: {"PREMIUM": 335.56, "REALIZED": 335.56, "DARF": -50.33}}
    cycle = build_wheel_cycle_metrics(
        {"id": 2, "underlying": "CMIG4", "status": "open", "opened_at": "2026-07-21"},
        [{"position_id": 66, "leg_type": "put_origin", "quantity": 100}],
        positions_by_id={66: position}, ledger_sums=sums,
    )
    monkeypatch.setattr("opcoes.web.list_positions", lambda **_: [position])
    monkeypatch.setattr("opcoes.web.finance.get_ledger_sums_by_position", lambda **_: sums)
    monkeypatch.setattr("opcoes.web.list_wheel_cycles", lambda *, is_simulated: [] if is_simulated else [cycle])
    linked_note = {"broker": "BTG", "note_number": "33861523", "ledger_id": 112,
                   "position_ids": [66, 67], "ledger_amount": -53.37, "ledger_date": "2026-08-20",
                   "trade_date": "2026-08-20", "source": "Nota de exercício", "reversed": False}
    monkeypatch.setattr("opcoes.web.list_shared_note_links",
                        lambda *, is_simulated: [] if is_simulated else [dict(linked_note)])
    app = create_app()
    app.testing = True
    client = app.test_client()
    real_html = client.get("/performance").get_data(as_text=True)
    assert "1 de 1 encerradas com contrato" in real_html
    simulated_html = client.get("/performance?mode=simulated").get_data(as_text=True)
    css = Path(__file__).parent / "assets" / "bootstrap-5.3.3.min.css"
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        page.route("**/bootstrap.min.css", lambda route: route.fulfill(path=css, content_type="text/css"))
        page.route("http://opcoes.test/**", lambda route: route.fulfill(
            body=simulated_html if urlsplit(route.request.url).query == "mode=simulated" else real_html,
            content_type="text/html; charset=utf-8",
        ))
        page.goto("http://opcoes.test/performance")
        expect(page.get_by_text("1 de 1 encerradas com contrato", exact=False)).to_be_visible()
        expect(page.get_by_text("1 de 1 pernas com referência", exact=False)).to_be_visible()
        expect(page.get_by_text("Da abertura ao último evento", exact=True)).to_be_visible()
        expect(page.get_by_text("R$ 53.37 no caixa (#112)", exact=False)).to_be_visible()
        expect(page.locator("article").get_by_role("cell", name="R$ 335.56", exact=True)).to_have_css("white-space", "nowrap")
        expect(page.get_by_text("Strike original · Em conferência", exact=True).first).to_be_visible()
        page.get_by_text("Revisar evidência do contrato", exact=True).click()
        expect(page.get_by_label("Data da revisão")).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.get_by_role("heading", name="Ciclo Wheel")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_role("button", name="Simulado", exact=True).click()
        expect(page.get_by_text("Sem operações encerradas", exact=True)).to_be_visible()
        expect(page.get_by_text("100.00%", exact=True)).to_have_count(0)
    finally:
        page.close()


def test_performance_view_groups_action_queues_by_position(monkeypatch) -> None:
    positions = [
        _option(
            1,
            "BBASP226",
            strategy="cash_put",
            strike=22.61,
            expiry="2026-04-17",
            capital=None,
            shared_fee_note_ref="Nota BTG #1",
        ),
        _option(
            2,
            "PETRD521",
            strategy="covered_call",
            strike=52.15,
            expiry="2026-04-17",
            capital=None,
        ),
        _option(
            3,
            "PETRE500",
            strategy="covered_call",
            strike=None,
            expiry="2026-05-15",
            capital=3190.0,
        ),
        _option(
            4,
            "PETRG405",
            strategy="covered_call",
            strike=39.36,
            expiry="2026-07-17",
            capital=3190.0,
            exit_reason="Exercicio",
        ),
        _option(
            5,
            "CAMLD794",
            strategy="covered_call",
            strike=None,
            expiry="2026-04-17",
            capital=6600.0,
        ),
    ]
    positions[1]["capital_source"] = "garantia_declarada_usuario"
    positions[4]["performance_evidence_state"] = "documents_exhausted"
    monkeypatch.setattr("opcoes.web.list_positions", lambda **_kwargs: positions)
    monkeypatch.setattr(
        "opcoes.web.finance.get_ledger_sums_by_position",
        lambda **_kwargs: {
            position["id"]: {
                TransactionType.PREMIUM.value: 50.0,
                TransactionType.REALIZED.value: 50.0,
            }
            for position in positions
        },
    )
    monkeypatch.setattr("opcoes.web.list_wheel_cycles", lambda **_kwargs: [])

    app = create_app()
    app.testing = True
    response = app.test_client().get("/performance?mode=real")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Pendências de cadastro por posição" in html
    assert "não representam duplicidade de dados" in html
    assert "Contratos aguardando confirmação documental" not in html
    assert "Garantias históricas a declarar" not in html
    assert "Custos compartilhados sem rateio — informativo (1 referências)" in html
    assert "não verifica a contabilização da despesa no caixa" in html
    assert "Cadastro das operações de PUT e CALL" in html
    assert "não representam o lucro líquido final" in html
    assert "Cálculo conhecido" in html
    assert "Declaração manual" in html
    assert "Pendência documental" in html
    assert "Auditoria concluída sem prova" in html
    assert "Aguardando rateio da corretora" not in html
    assert "#1 BBASP226" in html
    assert "R$ 2261.00" in html
    assert "automático" in html
    assert 'action="/performance/contract/2"' in html
    assert 'action="/performance/contract/3"' in html
    assert 'action="/performance/contract/4"' in html


def test_performance_view_shows_audited_contract_adjustment(monkeypatch) -> None:
    position = _option(
        53, "PETRE500", strategy="covered_call", strike=50.0,
        expiry="2026-05-15", capital=None,
    )
    position.update(contract_adjusted_strike=49.46, contract_adjustment_date="2026-04-23")
    monkeypatch.setattr("opcoes.web.list_positions", lambda **_kwargs: [position])
    monkeypatch.setattr(
        "opcoes.web.finance.get_ledger_sums_by_position",
        lambda **_kwargs: {53: {TransactionType.PREMIUM.value: 106.0, TransactionType.REALIZED.value: 106.0}},
    )
    monkeypatch.setattr("opcoes.web.list_wheel_cycles", lambda **_kwargs: [])

    app = create_app()
    app.testing = True
    html = app.test_client().get("/performance?mode=real").get_data(as_text=True)

    assert "Strike ajustado: R$ 49.46 em 2026-04-23" in html


def test_shared_fee_groups_do_not_merge_unknown_references(monkeypatch) -> None:
    positions = [
        _option(
            position_id, "BBASP226", strategy="cash_put", strike=22.61,
            expiry="2026-04-17", capital=None,
            shared_fee_note_ref="Nota BTG #1" if position_id < 3 else None,
        )
        for position_id in range(1, 5)
    ]
    for position in positions:
        position["shared_fee_pending"] = True
    monkeypatch.setattr("opcoes.web.list_positions", lambda **_kwargs: positions)
    monkeypatch.setattr("opcoes.web.finance.get_ledger_sums_by_position", lambda **_kwargs: {})
    monkeypatch.setattr("opcoes.web.list_wheel_cycles", lambda **_kwargs: [])
    captured = {}

    def render(_template, **context):
        captured.update(context)
        return "ok"

    monkeypatch.setattr("opcoes.web.render_template", render)
    app = create_app()
    app.testing = True
    assert app.test_client().get("/performance").status_code == 200

    groups = captured["performance"]["shared_fee_groups"]
    assert sorted(len(group["cycles"]) for group in groups) == [1, 1, 2]
    assert len({group["note_ref"] for group in groups}) == 3
    assert captured["performance"]["pending_position_groups"] == []

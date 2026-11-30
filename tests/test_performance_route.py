from __future__ import annotations

import pytest

from opcoes import finance, portfolio
from opcoes.web import create_app
from opcoes.contract_reviews import review_contract_field


pytestmark = pytest.mark.requires_postgres


def test_performance_page_renders_auditable_result_and_updates_legacy_contract() -> None:
    complete_id = portfolio.add_position(
        ticker="BBASS198",
        underlying="BBAS3",
        trade_date="2026-06-22",
        qty=100,
        entry_price=0.30,
        side="short",
        strategy_tag="cash_put",
        contract_strike=20.0,
        contract_expiry="2026-07-17",
        capital_committed=2000.0,
        capital_source="strike_x_quantidade",
        performance_source_ref="nota 1",
    )
    portfolio.close_position(
        position_id=complete_id,
        exit_date="2026-07-17",
        exit_price=0.0,
        exit_reason="Expirou",
    )
    finance.add_transaction(
        date="2026-06-22",
        type=finance.TransactionType.PREMIUM,
        amount=30.0,
        description="Prêmio teste",
        position_id=complete_id,
    )
    finance.sync_position_closure_effects(position_id=complete_id)

    legacy_id = portfolio.add_position(
        ticker="BBASS198",
        underlying="BBAS3",
        trade_date="2026-05-18",
        qty=100,
        entry_price=0.20,
        side="short",
        strategy_tag="cash_put",
    )
    portfolio.close_position(
        position_id=legacy_id,
        exit_date="2026-06-19",
        exit_price=0.0,
        exit_reason="Expirou",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()

    page = client.get("/performance?mode=real")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Desempenho das Estratégias" in html
    assert f"#{legacy_id} BBASS198" in html

    response = client.post(
        f"/performance/contract/{legacy_id}",
        data={
            "mode": "real",
            "contract_strike": "19.50",
            "contract_expiry": "2026-06-19",
            "performance_source_ref": "nota de corretagem 2",
        },
    )
    assert response.status_code in (302, 303)
    updated = portfolio.get_position(legacy_id)
    assert updated["contract_strike"] == pytest.approx(19.50)
    assert updated["contract_expiry"] == "2026-06-19"
    assert updated["capital_committed"] == pytest.approx(1950.0)
    assert updated["performance_source_ref"] == "nota de corretagem 2"


def test_performance_separates_shared_fee_and_preserves_confirmed_contract_fields() -> None:
    shared_id = portfolio.add_position(
        ticker="BBASS198",
        underlying="BBAS3",
        trade_date="2026-06-22",
        qty=100,
        entry_price=0.30,
        side="short",
        strategy_tag="cash_put",
        contract_strike=20.0,
        contract_expiry="2026-07-17",
        capital_committed=2000.0,
        capital_source="strike_x_quantidade",
        performance_source_ref="nota compartilhada",
        shared_fee_pending=True,
        shared_fee_note_ref="Nota BTG #1",
    )
    portfolio.close_position(
        position_id=shared_id,
        exit_date="2026-07-17",
        exit_price=0.0,
        exit_reason="Expirou",
    )
    finance.add_transaction(
        date="2026-06-22",
        type=finance.TransactionType.PREMIUM,
        amount=30.0,
        description="Prêmio compartilhado",
        position_id=shared_id,
    )
    finance.sync_position_closure_effects(position_id=shared_id)

    partial_id = portfolio.add_position(
        ticker="BBASP226",
        underlying="BBAS3",
        trade_date="2026-03-23",
        qty=100,
        entry_price=0.20,
        side="short",
        strategy_tag="cash_put",
        contract_expiry="2026-04-17",
        performance_source_ref="nota comprovada",
    )
    portfolio.close_position(
        position_id=partial_id,
        exit_date="2026-04-17",
        exit_price=0.0,
        exit_reason="Expirou",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()

    html = client.get("/performance?mode=real").get_data(as_text=True)
    assert "Pendências de cadastro por posição" in html
    assert "Custos compartilhados sem rateio" in html
    assert f'action="/performance/contract/{shared_id}"' not in html
    assert f'action="/performance/contract/{shared_id}/review"' in html
    assert f"/performance/contract/{partial_id}" in html
    assert 'placeholder="Strike"' in html
    assert 'name="contract_expiry"' not in html

    response = client.post(
        f"/performance/contract/{partial_id}",
        data={
            "mode": "real",
            "contract_strike": "22.61",
            "capital_committed": "2261.00",
            "performance_source_ref": "Opções.net BBASP226",
        },
    )
    assert response.status_code in (302, 303)
    updated = portfolio.get_position(partial_id)
    assert updated["contract_strike"] == pytest.approx(22.61)
    assert updated["capital_committed"] == pytest.approx(2261.0)
    assert updated["contract_expiry"] == "2026-04-17"
    assert updated["performance_source_ref"] == (
        "nota comprovada | Opções.net BBASP226"
    )


def test_performance_accepts_expiry_evidence_without_unproven_strike_or_capital() -> None:
    partial_id = portfolio.add_position(
        ticker="PETRD521",
        underlying="PETR4",
        trade_date="2026-04-06",
        qty=100,
        entry_price=0.53,
        side="short",
        strategy_tag="covered_call",
    )
    portfolio.close_position(
        position_id=partial_id,
        exit_date="2026-04-17",
        exit_price=0.0,
        exit_reason="Expirou",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()
    response = client.post(
        f"/performance/contract/{partial_id}",
        data={
            "mode": "real",
            "contract_expiry": "2026-04-17",
            "performance_source_ref": "Calendário oficial B3 — abril/2026",
        },
    )

    assert response.status_code in (302, 303)
    updated = portfolio.get_position(partial_id)
    assert updated["contract_strike"] is None
    assert updated["capital_committed"] is None
    assert updated["contract_expiry"] == "2026-04-17"
    assert updated["performance_source_ref"] == "Calendário oficial B3 — abril/2026"


def test_performance_accepts_declared_guarantee_without_document_source() -> None:
    position_id = portfolio.add_position(
        ticker="CAMLD794",
        underlying="CAML3",
        trade_date="2026-04-15",
        qty=1000,
        entry_price=0.05,
        side="short",
        strategy_tag="covered_call",
        contract_strike=7.94,
        contract_expiry="2026-04-17",
        performance_evidence_state="documents_exhausted",
        performance_evidence_note="Contrato auditado anteriormente.",
    )
    portfolio.close_position(
        position_id=position_id,
        exit_date="2026-04-17",
        exit_price=0.0,
        exit_reason="Expiração",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()
    response = client.post(
        f"/performance/contract/{position_id}",
        data={"mode": "real", "capital_committed": "6600.00"},
    )

    assert response.status_code in (302, 303)
    updated = portfolio.get_position(position_id)
    assert updated["capital_committed"] == pytest.approx(6600.0)
    assert updated["capital_source"] == "garantia_declarada_usuario"
    assert updated["performance_source_ref"] is None
    assert updated["performance_evidence_state"] == "documents_exhausted"


def test_performance_updates_call_guarantee_without_forcing_stock_link() -> None:
    position_id = portfolio.add_position(
        ticker="PETRG405",
        underlying="PETR4",
        trade_date="2026-06-22",
        qty=100,
        entry_price=1.09,
        side="short",
        strategy_tag="covered_call",
        contract_strike=39.36,
        contract_expiry="2026-07-17",
        performance_source_ref="Nota BTG #32674228",
    )
    portfolio.close_position(
        position_id=position_id,
        exit_date="2026-07-17",
        exit_price=0.0,
        exit_reason="Exercicio",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()
    response = client.post(
        f"/performance/contract/{position_id}",
        data={"mode": "real", "capital_committed": "3190.00"},
    )

    assert response.status_code in (302, 303)
    updated = portfolio.get_position(position_id)
    assert updated["capital_committed"] == pytest.approx(3190.0)
    assert updated["capital_source"] == "garantia_declarada_usuario"


def test_performance_moves_documents_exhausted_out_of_action_queue() -> None:
    position_id = portfolio.add_position(
        ticker="PETRD521",
        underlying="PETR4",
        trade_date="2026-04-06",
        qty=100,
        entry_price=0.53,
        side="short",
        strategy_tag="covered_call",
        contract_expiry="2026-04-17",
        performance_source_ref="Opções.net; calendário B3",
    )
    portfolio.close_position(
        position_id=position_id,
        exit_date="2026-04-17",
        exit_price=0.0,
        exit_reason="Expiração",
    )

    app = create_app()
    app.testing = True
    client = app.test_client()
    response = client.post(
        f"/performance/contract/{position_id}/documents-exhausted",
        data={
            "mode": "real",
            "performance_evidence_note": "Notas e extratos auditados; capital não comprovável.",
        },
    )
    assert response.status_code in (302, 303)
    exhausted = portfolio.get_position(position_id)
    assert exhausted["performance_evidence_state"] == "documents_exhausted"

    html = client.get("/performance?mode=real").get_data(as_text=True)
    assert "Auditoria concluída — campos sem comprovação" in html
    assert "Pendências de cadastro por posição" in html
    assert f'action="/performance/contract/{position_id}"' in html
    assert f'action="/performance/contract/{position_id}/reopen-evidence"' in html

    response = client.post(
        f"/performance/contract/{position_id}/reopen-evidence",
        data={"mode": "real"},
    )
    assert response.status_code in (302, 303)
    assert portfolio.get_position(position_id)["performance_evidence_state"] == "pending"
@pytest.mark.requires_postgres
def test_contract_field_review_preserves_populated_strike_and_records_source():
    from opcoes.portfolio import add_position, get_position

    position_id = add_position(
        ticker="GGBRD221", underlying="GGBR4", qty=800, trade_date="2026-04-08",
        entry_price=0.05, side="short", strategy_tag="covered_call", contract_strike=22.03,
        contract_expiry="2026-04-17", capital_committed=17168.0,
    )
    args = dict(position_id=position_id, ticker="GGBRD221", field="contract_strike",
                state="requires_review", source="Histórico da série", reviewed_on="2026-11-30",
                reason="Original e ajustado ainda em conferência", expected_value="22.03")
    assert review_contract_field(**args)["changed"]
    assert get_position(position_id)["contract_field_reviews"] == {}
    assert review_contract_field(**args, apply=True)["applied"]
    assert not review_contract_field(**args, apply=True)["applied"]
    pos = get_position(position_id)
    assert pos["contract_strike"] == 22.03
    assert pos["contract_field_reviews"]["contract_strike"]["source"] == "Histórico da série"

    app = create_app()
    app.testing = True
    client = app.test_client()
    assert "Strike original · Em conferência" in client.get("/performance").get_data(as_text=True)
    response = client.post(f"/performance/contract/{position_id}/review", data={
        "ticker": "GGBRD221", "field": "contract_expiry", "state": "confirmed", "source": "Registro B3",
        "reviewed_on": "2026-11-30", "reason": "Vencimento confirmado na referência", "mode": "real",
    })
    assert response.status_code == 302
    assert get_position(position_id)["contract_field_reviews"]["contract_expiry"]["state"] == "confirmed"

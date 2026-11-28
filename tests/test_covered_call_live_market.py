from __future__ import annotations

from datetime import datetime

import pytest

from opcoes.strategies.covered_call import (
    _bova_coverage,
    _build_underlying_quick_filter,
    calculate_covered_call_strategy,
    get_covered_call_context,
    get_covered_call_shell_context,
)
from opcoes.web import create_app


@pytest.fixture(autouse=True)
def _covered_call_audit_db_mocks(monkeypatch):
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.finance.get_ledger_sums_by_position",
        lambda **_kwargs: {},
    )
    monkeypatch.setattr("opcoes.strategies.covered_call.list_holding_events", lambda **_kwargs: [])


def test_consolidated_stock_replaces_legacy_quantities_including_zero() -> None:
    lots = [
        {"id": 1, "ticker": "CAML3", "underlying": "CAML3", "qty": 1000, "side": "long"},
        {"id": 2, "ticker": "BBAS3", "underlying": "BBAS3", "qty": 1000, "side": "long"},
    ]
    sold = {"ticker": "CAML3", "shares_total": 0, "shares_reserved": 0, "shares_free": 0}
    current = {"ticker": "BBAS3", "shares_total": 2300}

    quick = {
        row["ticker"]: row
        for row in _build_underlying_quick_filter(lots, "CMIG4", [sold, current])
    }
    assert quick["CAML3"]["qty_real"] == 0
    assert quick["BBAS3"]["qty_real"] == 2300
    summary, _, _ = _bova_coverage(lots, "CAML3", holding_snapshot=sold)
    assert summary["shares_total"] == summary["shares_free"] == 0


def test_expired_covered_call_awaits_settlement_with_reservation(monkeypatch) -> None:
    monkeypatch.setattr("opcoes.strategies.covered_call.market_now", lambda: datetime(2026, 11, 28))
    call = {
        "ticker": "CMIGK130",
        "underlying": "CMIG4",
        "qty": 2600,
        "side": "short",
        "strategy_tag": "covered_call",
        "contract_expiry": "2026-11-19",
        "entry_price": 0.16,
        "last_price": 0.01,
    }
    holding = {"ticker": "CMIG4", "shares_total": 2600, "shares_reserved": 2600, "shares_free": 0}
    quick = _build_underlying_quick_filter([call], "CMIG4", [holding])[0]
    assert quick["has_pending_calls"] is True
    assert quick["has_open_calls"] is False

    context = calculate_covered_call_strategy(
        "CMIG4",
        [call],
        [],
        None,
        min_extrinsic=0.5,
        min_days=2,
        max_days=90,
        min_dist_strike=2.0,
        buyback_target_pct=70.0,
        target_upside_pct=12.0,
        only_target_hits=True,
        holding_snapshots=[holding],
    )
    assert context["covered_real"][0]["expiry_pending"] is True
    assert context["stock_real"]["shares_covered"] == 2600
    assert context["buyback_candidates_real"] == []


def test_covered_call_context_uses_snapshot_data_in_primary_flow(monkeypatch) -> None:
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_positions",
        lambda include_closed=False: [
            {
                "id": 1,
                "ticker": "PETRD999",
                "underlying": "PETR4",
                "trade_date": "2026-04-14",
                "qty": 100,
                "open_qty": 100,
                "entry_price": 0.2,
                "last_price": 0.05,
                "underlying_price": 47.0,
                "status": "open",
                "side": "short",
                "trade_type": "swing",
                "strategy_tag": "covered_call",
                "is_simulated": 0,
                "fees": 1.0,
                "realized_pl": None,
                "dias_uteis": 3,
                "vencimento": "17/04/2026",
                "strike": 49.0,
                "pct_2x": None,
                "extrinsic_pct_spot": None,
            },
            {
                "id": 2,
                "ticker": "PETR4",
                "underlying": "PETR4",
                "trade_date": "2026-04-01",
                "qty": 100,
                "open_qty": 100,
                "entry_price": 45.0,
                "status": "open",
                "side": "long",
                "trade_type": "stock",
                "strategy_tag": "estoque",
                "is_simulated": 0,
                "fees": 0.0,
                "realized_pl": None,
                "last_price": 47.0,
            },
        ],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_holding_snapshots",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_options",
        lambda underlying: [
            {
                "ticker": "PETRD999",
                "underlying": underlying,
                "option_type": "CALL",
                "vencimento": "17/04/2026",
                "dias_uteis": 3,
                "strike": 49.0,
                "underlying_price": 47.0,
                "dist_perc_strike": 4.25,
                "ultimo": 0.09,
                "best_bid": 0.08,
                "pct_2x": 5.0,
                "score_total": 1.2,
                "extrinsic_pct_spot": 0.1,
            }
        ],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_quote",
        lambda underlying: {"underlying": underlying, "price": 47.0, "price_date": "2026-04-14"},
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.get_covered_call_settings",
        lambda: type(
            "Settings",
            (),
            {
                "underlying": "PETR4",
                "min_extrinsic": 0.0,
                "min_days": 1,
                "max_days": 30,
                "min_dist_strike": 0.0,
                "buyback_target_pct": 70.0,
                "only_target_hits": False,
            },
        )(),
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.finance.get_monthly_premiums",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.update_covered_call_settings",
        lambda **_kwargs: None,
    )

    ctx = get_covered_call_context({"underlying": "PETR4"}, market_data_client=object())

    assert ctx["underlying_quote"]["price"] == 47.0
    assert ctx["underlying_quote"]["market_status_label"] == "Snapshot"
    assert ctx["covered_real"][0]["last_price"] == 0.05
    assert ctx["covered_real"][0]["market_source_label"] == "Snapshot"
    assert ctx["covered_real"][0]["underlying_price"] == 47.0
    assert ctx["suggestions"][0]["premium_ref"] == 0.08
    assert ctx["suggestions"][0]["market_status_label"] == "Snapshot"
    assert ctx["underlying_quote"]["market_time_display"] == "14/04/2026"


def test_covered_call_context_marks_snapshot_fallbacks(monkeypatch) -> None:
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_positions",
        lambda include_closed=False: [
            {
                "id": 1,
                "ticker": "GGBRD221",
                "underlying": "GGBR4",
                "trade_date": "2026-04-08",
                "qty": 800,
                "open_qty": 800,
                "entry_price": 0.05,
                "last_price": 0.1,
                "underlying_price": 21.6,
                "last_snapshot_date": "2026-04-15",
                "status": "open",
                "side": "short",
                "trade_type": "swing",
                "strategy_tag": "covered_call",
                "is_simulated": 0,
                "fees": 0.04,
                "realized_pl": None,
                "dias_uteis": 2,
                "vencimento": "17/04/2026",
                "strike": 22.03,
                "pct_2x": 1.0,
                "extrinsic_pct_spot": 0.46,
            }
        ],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_holding_snapshots",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_options",
        lambda underlying: [
            {
                "snapshot_date": "2026-04-15",
                "ticker": "GGBRD261",
                "underlying": underlying,
                "option_type": "CALL",
                "vencimento": "17/04/2026",
                "dias_uteis": 2,
                "strike": 26.03,
                "underlying_price": 21.6,
                "underlying_price_date": "2026-04-15",
                "dist_perc_strike": 20.51,
                "ultimo": 0.15,
                "best_bid": 0.14,
                "pct_2x": 1.0,
                "score_total": 1.2,
                "extrinsic_pct_spot": 0.69,
            }
        ],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_quote",
        lambda underlying: {
            "snapshot_date": "2026-04-15",
            "underlying": underlying,
            "price": 21.6,
            "price_date": "2026-04-15",
        },
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.get_covered_call_settings",
        lambda: type(
            "Settings",
            (),
            {
                "underlying": "GGBR4",
                "min_extrinsic": 0.0,
                "min_days": 1,
                "max_days": 30,
                "min_dist_strike": 0.0,
                "buyback_target_pct": 50.0,
                "only_target_hits": False,
            },
        )(),
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.finance.get_monthly_premiums",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.update_covered_call_settings",
        lambda **_kwargs: None,
    )

    ctx = get_covered_call_context({"underlying": "GGBR4"}, market_data_client=object())

    assert ctx["underlying_quote"]["market_status_label"] == "Snapshot"
    assert ctx["underlying_quote"]["market_source_label"] == "Snapshot"
    assert ctx["covered_real"][0]["market_status_label"] == "Snapshot"
    assert ctx["covered_real"][0]["underlying_market_status_label"] == "Snapshot"
    assert ctx["covered_real"][0]["underlying_market_time_display"] == "15/04/2026"


def test_covered_call_route_renders_htmx_live_block(monkeypatch) -> None:
    monkeypatch.setattr(
        "opcoes.web._build_covered_call_shell_page_context",
        lambda **_kwargs: {
            "underlying": "PETR4",
            "filters": {
                "min_extrinsic": "0.0",
                "min_days": "1",
                "max_days": "30",
                "min_dist_strike": "0.0",
                "target_upside_pct": "0.0",
                "only_target_hits": False,
            },
            "holding_notice": "",
            "holding_error": "",
            "stock_real": {
                "shares_total": 100,
                "shares_covered": 100,
                "shares_free": 0,
                "free_avg_price": 45.0,
                "free_min_price": 45.0,
                "free_max_price": 45.0,
            },
            "stock_sim": {
                "shares_total": 0,
                "shares_covered": 0,
                "shares_free": 0,
                "free_avg_price": None,
                "free_min_price": None,
                "free_max_price": None,
            },
            "underlying_quick_filter": [
                {
                    "ticker": "PETR4",
                    "qty_total": 100,
                    "has_open_calls": True,
                }
            ],
            "monthly_premiums": [{"month": "2026-01", "total": 42.46}],
            "monthly_operational_result": [{"month": "2026-01", "total": 40.00}],
            "simulated_monthly_premiums": [],
            "simulated_monthly_operational_result": [],
        },
    )

    app = create_app()
    app.testing = True
    client = app.test_client()

    response = client.get("/covered-call?underlying=PETR4")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'id="covered-call-live"' in html
    assert 'hx-get="/covered-call/partial/live?' in html
    assert "live_market.js?v=" not in html
    assert 'data-live-scope="covered-call"' not in html
    assert "data-live-symbols=" not in html
    assert 'id="covered-call-audit"' in html
    assert 'hx-get="/covered-call/partial/audit?' in html
    assert "Cadastro do estoque consolidado" in html
    assert 'action="/holdings/upsert"' in html
    assert "Carregando painel por snapshot, cotacoes e sugestoes..." in html
    assert "Carregando auditoria e detalhes operacionais..." in html
    assert "Prêmios líquidos (Real)" in html
    assert "Resultado líquido (Real)" in html
    assert "2026-01" in html
    assert "Aberta" in html
    assert "every 15s" not in html
    assert "Painel de covered call por snapshot" not in html
    assert "Auditoria e detalhes operacionais" not in html


def test_covered_call_partial_live_renders_quote_and_suggestions(monkeypatch) -> None:
    monkeypatch.setattr(
        "opcoes.web._build_covered_call_page_context",
        lambda **_kwargs: {
            "underlying": "PETR4",
            "filters": {
                "min_extrinsic": "0.0",
                "min_days": "1",
                "max_days": "30",
                "min_dist_strike": "0.0",
                "target_upside_pct": "0.0",
                "only_target_hits": False,
            },
            "holding_notice": "",
            "holding_error": "",
            "stock_real": {
                "shares_total": 100,
                "shares_covered": 100,
                "shares_free": 0,
                "free_avg_price": 45.0,
                "free_min_price": 45.0,
                "free_max_price": 45.0,
            },
            "stock_sim": {
                "shares_total": 0,
                "shares_covered": 0,
                "shares_free": 0,
                "free_avg_price": None,
                "free_min_price": None,
                "free_max_price": None,
            },
            "inventory_summary": [
                {
                    "ticker": "PETR4",
                    "is_simulated": False,
                    "shares_total": 100,
                    "shares_reserved": 100,
                    "shares_free": 0,
                    "avg_price": 45.0,
                    "coverage_status": "ok",
                    "price_status": "ok",
                }
            ],
                "underlying_quote": {
                    "price": 48.9,
                    "price_date": "2026-04-14",
                    "market_status_label": "Snapshot",
                    "market_source_label": "Snapshot",
                    "market_time_display": "14/04 10:00:00",
                },
            "covered_real": [],
            "covered_sim": [],
            "suggestions": [
                {
                    "ticker": "PETRD999",
                    "vencimento": "17/04/2026",
                    "strike": 49.0,
                    "underlying_price": 48.9,
                    "underlying_market_status_label": "Snapshot",
                    "dist_perc_strike": 0.2,
                    "extrinsic_pct_spot": 0.1,
                    "premium_ref": 0.12,
                    "market_status_label": "Snapshot",
                    "market_source_label": "Snapshot",
                    "target_hit": True,
                    "strike_target_hit": True,
                }
            ],
            "buyback_target_pct": 70.0,
            "lots_real": [],
            "lots_sim": [],
            "call_summary_real": [],
            "call_summary_sim": [],
            "monthly_premiums": [],
            "monthly_operational_result": [],
            "simulated_monthly_premiums": [],
            "simulated_monthly_operational_result": [],
            "buyback_candidates_real": [],
            "buyback_candidates_simulated": [],
            "sell_target": {"base_price": None, "target_price": None},
            "underlying_quick_filter": [],
        },
    )

    app = create_app()
    app.testing = True
    client = app.test_client()

    response = client.get("/covered-call/partial/live?underlying=PETR4")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Painel de covered call por snapshot" in html
    assert "Resumo didático da cobertura atual" in html
    assert "Cotação PETR4" in html
    assert "PETRD999" in html
    assert "Cadastro do estoque consolidado" not in html
    assert "Auditoria e detalhes operacionais" not in html
    assert "Recompra" not in html
    assert "Atualizado em" in html
    assert 'data-local-datetime="2026-04-14"' in html
    assert "14/04 10:00:00" in html
    assert "(America/Sao_Paulo)" in html
    assert "Timestamp bruto do snapshot" in html
    assert "Ao vivo" not in html
    assert "data-live-symbols=" not in html
    assert "Conectando" not in html
    assert "Snapshot" in html


def test_covered_call_partial_audit_renders_operational_details(monkeypatch) -> None:
    monkeypatch.setattr(
        "opcoes.web._build_covered_call_page_context",
        lambda **_kwargs: {
            "underlying": "PETR4",
            "filters": {
                "min_extrinsic": "0.0",
                "min_days": "1",
                "max_days": "30",
                "min_dist_strike": "0.0",
                "target_upside_pct": "0.0",
                "only_target_hits": False,
            },
            "holding_notice": "",
            "holding_error": "",
            "stock_real": {"shares_total": 100, "shares_covered": 100, "shares_free": 0, "free_avg_price": 45.0},
            "stock_sim": {"shares_total": 0, "shares_covered": 0, "shares_free": 0, "free_avg_price": None},
            "inventory_summary": [],
            "underlying_quote": {"price": 48.9, "price_date": "2026-04-14"},
            "covered_real": [
                {
                    "id": 1,
                    "ticker": "PETRD999",
                    "vencimento": "17/04/2026",
                    "dias_uteis": 2,
                    "open_qty": 100,
                    "last_price": 0.1,
                    "market_status_label": "Snapshot",
                    "market_source_label": "Snapshot",
                    "market_time_display": "15/04/2026",
                    "buyback_profit_per_share": -0.05,
                    "buyback_profit_pct": -100.0,
                    "buyback_target_hit": False,
                    "underlying_price": 48.9,
                    "underlying_market_status_label": "Snapshot",
                    "underlying_market_time_display": "15/04/2026",
                    "extrinsic_pct_spot": 0.46,
                    "pct_2x": 1.0,
                    "pl": -40.04,
                    "pl_pct": -100.10,
                    "strike": 49.0,
                }
            ],
            "covered_sim": [],
            "suggestions": [],
            "buyback_target_pct": 70.0,
            "lots_real": [],
            "lots_sim": [],
            "call_summary_real": [],
            "call_summary_sim": [],
            "monthly_premiums": [],
            "monthly_operational_result": [],
            "simulated_monthly_premiums": [],
            "simulated_monthly_operational_result": [],
            "buyback_candidates_real": [],
            "buyback_candidates_simulated": [],
            "sell_target": {"base_price": None, "target_price": None},
            "underlying_quick_filter": [],
        },
    )

    app = create_app()
    app.testing = True
    client = app.test_client()

    response = client.get("/covered-call/partial/audit?underlying=PETR4")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Auditoria e detalhes operacionais" in html
    assert "Recompra" in html
    assert "Atenção operacional" in html
    assert "PETRD999" in html


def test_covered_call_partial_live_does_not_persist_settings(monkeypatch) -> None:
    update_calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_positions",
        lambda include_closed=False: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_holding_snapshots",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_options",
        lambda underlying: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.fetch_latest_underlying_quote",
        lambda underlying: {"underlying": underlying, "price": 47.0, "price_date": "2026-04-14"},
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.get_covered_call_settings",
        lambda: type(
            "Settings",
            (),
            {
                "underlying": "PETR4",
                "min_extrinsic": 0.0,
                "min_days": 1,
                "max_days": 30,
                "min_dist_strike": 0.0,
                "buyback_target_pct": 70.0,
                "only_target_hits": False,
            },
        )(),
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.finance.get_monthly_premiums",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.update_covered_call_settings",
        lambda **kwargs: update_calls.append(kwargs),
    )
    monkeypatch.setattr("opcoes.web.list_positions", lambda include_closed=False: [])

    app = create_app()
    app.testing = True
    client = app.test_client()

    response = client.get("/covered-call/partial/live?underlying=PETR4&min_days=5")

    assert response.status_code == 200
    assert update_calls == []


def test_covered_call_shell_context_persists_settings(monkeypatch) -> None:
    update_calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_positions",
        lambda include_closed=False: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.list_holding_snapshots",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.get_covered_call_settings",
        lambda: type(
            "Settings",
            (),
            {
                "underlying": "PETR4",
                "min_extrinsic": 0.0,
                "min_days": 1,
                "max_days": 30,
                "min_dist_strike": 0.0,
                "buyback_target_pct": 70.0,
                "only_target_hits": False,
            },
        )(),
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.update_covered_call_settings",
        lambda **kwargs: update_calls.append(kwargs),
    )
    monkeypatch.setattr(
        "opcoes.strategies.covered_call.finance.get_monthly_premiums",
        lambda **_kwargs: [],
    )

    ctx = get_covered_call_shell_context(
        {
            "underlying": "VALE3",
            "min_extrinsic": "2.5",
            "min_days": "7",
            "max_days": "40",
            "min_dist_strike": "3.0",
            "only_target_hits": "1",
        },
        persist_settings=True,
    )

    assert ctx["underlying"] == "VALE3"
    assert len(update_calls) == 1
    assert update_calls[0]["underlying"] == "VALE3"
    assert update_calls[0]["min_extrinsic"] == 2.5
    assert update_calls[0]["min_days"] == 7
    assert update_calls[0]["max_days"] == 40
    assert update_calls[0]["min_dist_strike"] == 3.0
    assert update_calls[0]["only_target_hits"] is True

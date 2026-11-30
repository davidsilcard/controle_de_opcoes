import pytest

from opcoes import finance, option_sale_note, option_sale_reconciliation
from opcoes.audit_reconciliation import build_audit_reconciliation
from opcoes.db import db_transaction
from opcoes.portfolio import add_position, get_position, summarize_realized_positions
from opcoes.ranking_guard import audit_ranking_positions
from opcoes.tax import build_position_tax_events


@pytest.mark.requires_postgres
def test_note_preserves_original_buy_on_adjusted_sale(monkeypatch):
    position_id = add_position(
        ticker="ITSAK1", underlying="ITSA4", trade_date="2025-11-25", qty=100,
        entry_price=0.64, fees=0.07, strategy_tag="ranking", contract_expiry="2026-11-19",
    )
    finance.sync_long_option_entry_buy(
        position_id=position_id, ticker="ITSAK1", trade_date="2025-11-25", qty=100,
        entry_price=0.64, fees=0.07, strategy_tag="ranking", side="long", is_simulated=False,
    )
    note = dict(
        position_id=position_id, ticker="ITSAK1", quantity=102, price="0.70", fees="0.07",
        trade_date="2026-11-13", settlement_date="2026-11-16", note_ref="Clear 149013350",
        net_credit="71.33", adjustment_date="2025-12-19",
    )
    preview = option_sale_note.register_option_sale(**note, apply=False)
    assert preview["resultado"] == "7.26"

    def fail_realized(**kwargs):
        raise RuntimeError("falha ao registrar resultado")

    with monkeypatch.context() as patch:
        patch.setattr(option_sale_note, "sync_position_realized_pnl", fail_realized)
        with pytest.raises(RuntimeError, match="falha ao registrar resultado"):
            option_sale_note.register_option_sale(**note, apply=True)
    assert get_position(position_id)["status"] == "open"

    applied = option_sale_note.register_option_sale(**note, apply=True)
    replayed = option_sale_note.register_option_sale(**note, apply=True)
    assert replayed["status"] == "já registrada"
    assert replayed["recibo"] == applied["recibo"]
    finance.sync_position_closure_effects(position_id=position_id)

    position = get_position(position_id)
    assert position["qty"] == 100
    assert position["option_sale_qty"] == 102
    assert position["pl"] == pytest.approx(7.26)
    assert build_position_tax_events(position)[0].amount == 7.26
    summary = summarize_realized_positions(selected_year=2026, selected_month=11)
    row = summary["period_positions"][0]
    assert (row["qty"], row["fees"], row["net_result"]) == (102, 0.14, 7.26)
    with db_transaction() as conn:
        rows = conn.execute("SELECT type, amount, date FROM ledger ORDER BY date").fetchall()
    assert [(r["type"], r["amount"], r["date"]) for r in rows] == [
        ("BUY", -64.07, "2025-11-25"), ("REALIZED", 7.26, "2026-11-13"), ("SELL", 71.33, "2026-11-16"),
    ]
    movements = option_sale_reconciliation.load_movements([position])
    assert len(movements[position_id]) == 3
    sums = finance.get_ledger_sums_by_position()
    assert audit_ranking_positions([position], ledger_sums=sums, option_sale_movements=movements) == []
    assert build_audit_reconciliation(
        [position], ledger_sums=sums, option_sale_movements=movements, include_closed=True,
    )["audit_issues"] == []


@pytest.mark.parametrize(
    ("bad_event", "changes", "expected_text"),
    [
        ("BUY", [], "nenhum lançamento"),
        ("BUY", [{"amount": -64.00}], "R$ -64.00"),
        ("SELL", [{"date": "2026-11-13"}], "em 2026-11-13"),
        ("SELL", [{"amount": 35.66}, {"amount": 35.67, "id": 99}], "#99"),
        ("REALIZED", [{"is_simulated": True}], "nenhum lançamento"),
    ],
)
def test_documented_sale_guards_agree_on_real_divergences(bad_event, changes, expected_text):
    position = {
        "id": 9, "ticker": "ITSAK1", "underlying": "ITSA4", "strategy_tag": "ranking",
        "side": "long", "status": "closed", "trade_date": "2025-11-25", "qty": 100,
        "entry_price": 0.64, "fees": 0.07, "exit_price": 0.70, "exit_date": "2026-11-13",
        "option_sale_qty": 102, "option_sale_fees": 0.07, "option_sale_note_ref": "Clear 149013350",
        "option_sale_settlement_date": "2026-11-16",
    }
    correct = [
        {"id": 1, "type": "BUY", "date": "2025-11-25", "amount": -64.07, "is_simulated": False},
        {"id": 2, "type": "SELL", "date": "2026-11-16", "amount": 71.33, "is_simulated": False},
        {"id": 3, "type": "REALIZED", "date": "2026-11-13", "amount": 7.26, "is_simulated": False},
    ]
    movements = {9: [row for row in correct if row["type"] != bad_event]}
    original = next(row for row in correct if row["type"] == bad_event)
    movements[9].extend(original | change for change in changes)
    sums = {9: {row["type"]: row["amount"] for row in correct}}
    ranking = audit_ranking_positions([position], ledger_sums=sums, option_sale_movements=movements)
    audit = build_audit_reconciliation(
        [position], ledger_sums=sums, option_sale_movements=movements, include_closed=True,
    )["audit_issues"]
    assert [issue.code for issue in ranking] == [f"OPCAO_COMPRADA_{bad_event}_DIVERGENTE"]
    assert [issue.message for issue in audit] == [ranking[0].message]
    assert expected_text in ranking[0].message

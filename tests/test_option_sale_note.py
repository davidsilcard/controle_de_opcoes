import pytest

from opcoes import finance, option_sale_note
from opcoes.db import db_transaction
from opcoes.portfolio import add_position, get_position, summarize_realized_positions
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

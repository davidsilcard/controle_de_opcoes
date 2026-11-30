import pytest

from opcoes import finance, put_assignment_note
from opcoes.db import db_transaction
from opcoes.holdings import upsert_holding
from opcoes.portfolio import add_position, get_position
from opcoes.put_assignment_note import PutExerciseLeg, register_put_assignment_note
from opcoes.shared_note_links import change_shared_note_link, list_shared_note_links


def test_put_note_rejects_incorrect_document_total() -> None:
    with pytest.raises(ValueError, match="débito líquido"):
        register_put_assignment_note(
            broker="BTG", note_number="123", exercise_date="2026-11-19",
            settlement_date="2026-11-24", shared_fees="2.00", net_debit="1000.00",
            legs=[PutExerciseLeg.parse("1:BBASW160:100:15.54"),
                  PutExerciseLeg.parse("2:BBDCW189:100:18.20")], apply=False,
        )


@pytest.mark.requires_postgres
def test_put_note_rolls_back_and_replays_without_duplicate_expense(monkeypatch) -> None:
    bbas = add_position(
        ticker="BBASW160", underlying="BBAS3", qty=1000, trade_date="2026-11-03",
        entry_price=0.31, fees=0.40, side="short", strategy_tag="cash_put",
        contract_strike=15.54, contract_expiry="2026-11-19",
    )
    bbdc = add_position(
        ticker="BBDCW189", underlying="BBDC4", qty=5100, trade_date="2026-10-21",
        entry_price=0.56, side="short", strategy_tag="cash_put",
        contract_strike=18.22, contract_expiry="2026-11-19",
    )
    upsert_holding(ticker="BBAS3", quantity=2300, avg_price=23.3, is_simulated=False,
                   event_date="2026-10-01")
    finance.recalc_position_premium_and_darf(
        position_id=bbas, trade_date="2026-11-03", ticker="BBASW160", qty=1000,
        premium_amount=309.60, trade_type="swing", is_simulated=False,
    )
    finance.recalc_position_premium_and_darf(
        position_id=bbdc, trade_date="2026-10-21", ticker="BBDCW189", qty=5100,
        premium_amount=2856.00, trade_type="swing", is_simulated=False,
    )
    note = dict(broker="BTG", note_number="123", exercise_date="2026-11-19",
                settlement_date="2026-11-24", shared_fees="152.40", net_debit="108512.40",
                legs=[PutExerciseLeg.parse(f"{bbas}:BBASW160:1000:15.54"),
                      PutExerciseLeg.parse(f"{bbdc}:BBDCW189:5100:18.20")])
    assert register_put_assignment_note(**note, apply=False)["status"] == "prévia"

    def fail_shared_expense(**kwargs):
        raise RuntimeError("falha ao gravar despesa")

    with monkeypatch.context() as patch:
        patch.setattr(put_assignment_note, "add_transaction", fail_shared_expense)
        with pytest.raises(RuntimeError, match="falha ao gravar despesa"):
            register_put_assignment_note(**note, apply=True)
    assert get_position(bbas)["status"] == get_position(bbdc)["status"] == "open"

    applied = register_put_assignment_note(**note, apply=True)
    replayed = register_put_assignment_note(**note, apply=True)
    assert applied["status"] == "registrada"
    assert replayed["status"] == "já registrada"
    assert applied["recibo"] == replayed["recibo"]
    assert get_position(bbdc)["contract_strike"] == 18.22
    assert get_position(bbdc)["contract_exercise_strike"] == 18.20
    [link] = list_shared_note_links(is_simulated=False)
    assert link["position_ids"] == [bbas, bbdc]
    assert link["ledger_id"] == applied["despesa_id"]
    assert link["ledger_amount"] == -152.40
    assert len(link["stock_event_ids"]) == 2
    with db_transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM ledger WHERE type='PREMIUM'").fetchone()["n"] == 2
        assert conn.execute("SELECT count(*) AS n FROM ledger WHERE type='SHARED_NOTE_FEE'").fetchone()["n"] == 1
        settlement = conn.execute("SELECT sum(amount) AS total FROM ledger WHERE date='2026-11-24'").fetchone()
        assert round(settlement["total"], 2) == -108512.40
        holdings = conn.execute("SELECT quantity, needs_review FROM equity_holdings ORDER BY ticker").fetchall()
        assert [(row["quantity"], row["needs_review"]) for row in holdings] == [(3300, 1), (5100, 1)]

    arguments = dict(ledger_id=link["ledger_id"], broker="BTG", note_number="123",
                     trade_date="2026-11-19", position_ids=[bbas, bbdc], amount="152.40",
                     source="Nota BTG 123")
    with db_transaction() as conn:
        matched = change_shared_note_link(conn, **arguments)
        assert not matched["changed"] and not matched["applied"]
        missing = change_shared_note_link(conn, **(arguments | {"ledger_id": link["ledger_id"] + 1000}))
        assert missing["status"] == "lançamento ausente"
    with pytest.raises(RuntimeError, match="rollback"):
        with db_transaction() as conn:
            assert change_shared_note_link(conn, **arguments, apply=True, revert=True)["applied"]
            raise RuntimeError("rollback")
    assert len(list_shared_note_links(is_simulated=False)) == 1
    with db_transaction() as conn:
        assert change_shared_note_link(conn, **arguments, apply=True, revert=True)["applied"]
        assert conn.execute("SELECT count(*) AS n FROM ledger WHERE type='SHARED_NOTE_FEE'").fetchone()["n"] == 1
        assert change_shared_note_link(conn, **arguments, apply=True)["applied"]
        assert not change_shared_note_link(conn, **arguments, apply=True)["applied"]

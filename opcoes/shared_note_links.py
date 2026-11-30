"""Vínculos auditáveis para despesas registradas uma única vez no caixa."""

import re
from datetime import date
from decimal import Decimal

from .db import db_transaction


def _exists(conn):
    return conn.execute("SELECT to_regclass('shared_note_links') AS relation").fetchone()["relation"] is not None


def ensure_shared_note_links(conn):
    if _exists(conn):
        return
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(current_schema() || '.shared_note_links'))")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shared_note_links (
            ledger_id BIGINT PRIMARY KEY,
            broker TEXT NOT NULL,
            note_number TEXT NOT NULL,
            trade_date DATE NOT NULL,
            recorded_date TEXT NOT NULL,
            account_ref TEXT NOT NULL DEFAULT '',
            position_ids BIGINT[] NOT NULL CHECK (cardinality(position_ids) > 1),
            expected_amount NUMERIC(14, 2) NOT NULL CHECK (expected_amount > 0),
            source TEXT NOT NULL,
            is_simulated INTEGER NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (broker, note_number, trade_date, account_ref, is_simulated)
        )
    """)


def change_shared_note_link(
    conn, *, ledger_id, broker, note_number, trade_date, position_ids, amount, source,
    account_ref="", is_simulated=False, apply=False, revert=False,
):
    broker = broker.strip().upper()
    note_number = note_number.strip()
    source = source.strip()
    account_ref = account_ref.strip()
    trade_date = date.fromisoformat(str(trade_date))
    position_ids = sorted(position_ids)
    expected_amount = Decimal(str(amount))
    if (not broker or not note_number.isascii() or not note_number.isdigit() or not source
            or len(position_ids) < 2 or len(set(position_ids)) != len(position_ids)
            or not expected_amount.is_finite() or expected_amount <= 0
            or expected_amount != expected_amount.quantize(Decimal("0.01"))):
        raise ValueError("Informe a identidade, a fonte e pelo menos duas posições distintas da nota.")
    available = _exists(conn)
    if apply and not available:
        ensure_shared_note_links(conn)
        available = True
    if apply:
        identity = f"{broker}/{note_number}/{trade_date}/{account_ref}/{int(is_simulated)}"
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(current_schema()), hashtext(%s))", (identity,))
    lock = " FOR UPDATE OF l" if apply else ""
    movement = conn.execute("""
        SELECT l.*, EXISTS (SELECT 1 FROM ledger r WHERE r.reversal_of_id = l.id) AS reversed
        FROM ledger l WHERE l.id = %s
    """ + lock, (ledger_id,)).fetchone()
    if not movement:
        return {"status": "lançamento ausente", "ledger_id": ledger_id, "applied": False}
    note_pattern = rf"\b{re.escape(broker)}\s+#?{re.escape(note_number)}\b"
    if (
        movement["type"] != "SHARED_NOTE_FEE" or movement["position_id"] is not None
        or movement["reversal_of_id"] is not None or movement["reversed"]
        or bool(movement["is_simulated"]) != is_simulated
        or Decimal(str(movement["amount"])) != -expected_amount or str(trade_date) > movement["date"]
        or not re.search(note_pattern, movement["description"] or "", re.IGNORECASE)
    ):
        raise ValueError("O lançamento não confirma a despesa ativa, o valor, o modo e a identidade da nota.")
    duplicates = conn.execute("""
        SELECT l.id FROM ledger l WHERE l.id <> %s AND l.date = %s AND l.type = 'SHARED_NOTE_FEE'
          AND COALESCE(l.is_simulated, 0) = %s AND l.description ~* %s
          AND l.reversal_of_id IS NULL
          AND NOT EXISTS (SELECT 1 FROM ledger r WHERE r.reversal_of_id = l.id)
        ORDER BY l.id
    """, (ledger_id, movement["date"], int(is_simulated), note_pattern.replace(r"\b", r"\y"))).fetchall()
    if duplicates and not revert:
        return {"status": "vínculo ambíguo", "ledger_id": ledger_id, "applied": False,
                "candidates": [ledger_id, *[row["id"] for row in duplicates]]}

    rows = conn.execute("""
        SELECT id FROM positions WHERE id = ANY(%s) AND COALESCE(is_simulated, 0) = %s
          AND status <> 'voided' AND trade_date <= %s ORDER BY id
    """, (position_ids, int(is_simulated), str(trade_date))).fetchall()
    if [row["id"] for row in rows] != position_ids:
        raise ValueError("A nota inclui posição ausente ou incompatível com o modo ou pregão.")
    payload = {
        "ledger_id": ledger_id, "broker": broker, "note_number": note_number,
        "trade_date": trade_date, "recorded_date": movement["date"],
        "account_ref": account_ref, "position_ids": position_ids,
        "source": source, "is_simulated": int(is_simulated), "expected_amount": expected_amount,
    }
    existing = conn.execute("""
        SELECT ledger_id, broker, note_number, trade_date, recorded_date, account_ref, position_ids,
               source, is_simulated, expected_amount FROM shared_note_links WHERE ledger_id = %s OR
        (broker, note_number, trade_date, account_ref, is_simulated) = (%s, %s, %s, %s, %s)
    """, (ledger_id, broker, note_number, trade_date, account_ref, int(is_simulated))).fetchall() if available else []
    if existing and existing != [payload]:
        return {"status": "vínculo ambíguo", "ledger_id": ledger_id, "applied": False}

    changed = bool(existing) if revert else not existing
    if apply and changed:
        if revert:
            conn.execute("DELETE FROM shared_note_links WHERE ledger_id = %s", (ledger_id,))
        else:
            conn.execute("""
                INSERT INTO shared_note_links
                    (ledger_id, broker, note_number, trade_date, recorded_date, account_ref,
                     position_ids, source, is_simulated, expected_amount)
                VALUES (%(ledger_id)s, %(broker)s, %(note_number)s, %(trade_date)s, %(recorded_date)s, %(account_ref)s,
                        %(position_ids)s, %(source)s, %(is_simulated)s, %(expected_amount)s)
            """, payload)
    return {**payload, "status": "vínculo confirmado", "amount": str(amount),
            "changed": changed, "applied": apply and changed, "revert": revert}


def list_shared_note_links(*, is_simulated):
    with db_transaction() as conn:
        if not _exists(conn):
            return []
        notes = conn.execute("""
            SELECT n.*, l.date AS ledger_date, l.amount AS ledger_amount, l.id IS NULL AS missing_in_ledger,
                   EXISTS (SELECT 1 FROM ledger r WHERE r.reversal_of_id = l.id) AS reversed,
                   (l.type <> 'SHARED_NOTE_FEE' OR l.position_id IS NOT NULL OR l.date <> n.recorded_date OR
                    COALESCE(l.is_simulated, 0) <> n.is_simulated OR l.amount <> -n.expected_amount::double precision) AS changed_in_ledger
            FROM shared_note_links n LEFT JOIN ledger l ON l.id = n.ledger_id
            WHERE n.is_simulated = %s ORDER BY n.trade_date DESC, n.ledger_id DESC
        """, (int(is_simulated),)).fetchall()
        if notes and conn.execute("SELECT to_regclass('equity_holding_events') AS relation").fetchone()["relation"]:
            stock_events = conn.execute("""
                SELECT n.ledger_id, array_agg(e.id ORDER BY e.id) AS event_ids
                FROM shared_note_links n JOIN equity_holding_events e
                  ON e.related_position_id = ANY(n.position_ids) AND e.event_date = n.trade_date::text
                  AND COALESCE(e.is_simulated, 0) = n.is_simulated
                  AND e.event_type IN ('PUT_ASSIGNMENT', 'CALL_EXERCISE')
                WHERE n.is_simulated = %s GROUP BY n.ledger_id
            """, (int(is_simulated),)).fetchall()
            events_by_ledger = {row["ledger_id"]: row["event_ids"] for row in stock_events}
            for note in notes:
                note["stock_event_ids"] = events_by_ledger.get(note["ledger_id"], [])
        return notes

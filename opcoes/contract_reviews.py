"""Registra a conclusão documental de cada campo sem alterar seu valor."""

from datetime import date

from psycopg.types.json import Jsonb

from .change_history import set_change_context
from .db import db_transaction


FIELDS = {
    "contract_strike": "Strike original",
    "contract_adjusted_strike": "Strike ajustado",
    "contract_expiry": "Vencimento",
}
STATES = {"requires_review": "Em conferência", "confirmed": "Comprovado"}


def review_entries(position):
    entries = []
    for field, review in (position.get("contract_field_reviews") or {}).items():
        if field in FIELDS and review["state"] in STATES:
            stale = review.get("value") != position.get(field)
            state = "requires_review" if stale else review["state"]
            entries.append({**review, "label": FIELDS[field], "state": state,
                            "state_label": STATES[state], "stale": stale})
    return entries


def review_contract_field(
    *, position_id, ticker, field, state, source, reviewed_on, reason,
    is_simulated=False, expected_value=None, actor="cli", apply=False,
):
    source = source.strip()
    reason = reason.strip()
    reviewed_on = date.fromisoformat(reviewed_on).isoformat()
    if field not in FIELDS or state not in STATES or not source or not reason:
        raise ValueError("Informe campo, estado, fonte, data da revisão e motivo.")

    review = {"state": state, "source": source, "date": reviewed_on, "reason": reason}
    with db_transaction() as conn:
        if apply and not conn.execute(
            "SELECT 1 FROM pg_attribute WHERE attrelid = 'positions'::regclass "
            "AND attname = 'contract_field_reviews' AND NOT attisdropped"
        ).fetchone():
            conn.execute("ALTER TABLE positions ADD COLUMN IF NOT EXISTS contract_field_reviews JSONB")
        lock = " FOR UPDATE" if apply else ""
        position = conn.execute(
            "SELECT * FROM positions WHERE id = %s" + lock, (position_id,)
        ).fetchone()
        if (
            position is None or position["ticker"] != ticker.strip().upper()
            or bool(position["is_simulated"]) != is_simulated
            or position["status"] not in {"open", "closed"}
            or position["side"] != "short" or position["strategy_tag"] not in {"cash_put", "covered_call"}
            or position["ticker"] == position["underlying"]
        ):
            raise ValueError("Confira a posição vendida, o ticker e o modo.")
        value = position.get(field)
        if expected_value is not None and str(value) != expected_value.strip():
            raise ValueError("O valor cadastrado mudou desde a conferência. Gere uma nova prévia.")
        if state == "confirmed" and not value:
            raise ValueError("Preencha o campo com a fonte apropriada antes de comprovar seu valor.")

        review["value"] = value
        reviews = position.get("contract_field_reviews") or {}
        previous = reviews.get(field)
        changed = previous != review
        if changed and apply:
            set_change_context(conn, actor=actor, reason=f"Revisão de {FIELDS[field]} · {source}")
            conn.execute(
                "UPDATE positions SET contract_field_reviews = %s WHERE id = %s",
                (Jsonb(reviews | {field: review}), position_id),
            )
        return {
            "position_id": position_id, "ticker": position["ticker"], "field": field,
            "previous": previous, "review": review, "changed": changed, "applied": changed and apply,
        }

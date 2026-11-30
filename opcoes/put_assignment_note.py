"""Registration of documented PUT exercises with one shared note expense."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
from uuid import NAMESPACE_URL, uuid5

from .change_history import set_change_context
from .db import db_transaction
from .finance import TransactionType, add_transaction
from .flows import assign_put
from .operation_receipts import claim_operation_receipt, complete_operation_receipt
from .portfolio import get_position
from .shared_note_links import change_shared_note_link, ensure_shared_note_links
from .utils import infer_option_type


def parse_note_money(value: str) -> Decimal:
    try:
        number = Decimal(value.replace(",", "."))
        if number.is_finite() and number >= 0 and number == number.quantize(Decimal("0.01")):
            return number.quantize(Decimal("0.01"))
    except InvalidOperation:
        pass
    raise ValueError("Informe valores finitos em reais, com até duas casas decimais.")


@dataclass(frozen=True)
class PutExerciseLeg:
    position_id: int
    ticker: str
    quantity: int
    strike: Decimal

    @classmethod
    def parse(cls, raw: str) -> "PutExerciseLeg":
        try:
            position_id, ticker, quantity, strike = raw.split(":")
            leg = cls(int(position_id), ticker.strip().upper(), int(quantity), parse_note_money(strike))
        except ValueError as exc:
            raise ValueError("Use ID:TICKER:QUANTIDADE:STRIKE para cada exercício.") from exc
        if leg.position_id < 1 or leg.quantity < 1 or leg.strike <= 0 or infer_option_type(leg.ticker) != "PUT":
            raise ValueError("O exercício precisa de ID, ticker de PUT, quantidade e strike válidos.")
        return leg


def register_put_assignment_note(
    *, broker: str, note_number: str, exercise_date: str, settlement_date: str,
    legs: list[PutExerciseLeg], shared_fees: str, net_debit: str, apply: bool,
) -> dict:
    """Validate a note before applying all exercises and fees in one transaction."""
    broker = broker.strip().upper()
    note_number = note_number.strip()
    if not broker or not note_number.isascii() or not note_number.isdigit():
        raise ValueError("Informe a corretora e o número da nota.")
    exercise = date.fromisoformat(exercise_date)
    settlement = date.fromisoformat(settlement_date)
    expenses = parse_note_money(shared_fees)
    debit = parse_note_money(net_debit)
    legs = sorted(legs, key=lambda leg: leg.position_id)
    position_ids = {leg.position_id for leg in legs}
    if len(legs) < 2 or len(position_ids) != len(legs) or settlement < exercise:
        raise ValueError("A nota exige duas ou mais posições distintas e liquidação após ou no exercício.")
    gross = sum(leg.strike * leg.quantity for leg in legs)
    if expenses <= 0 or debit != gross + expenses:
        raise ValueError("Compras e despesa compartilhada devem somar o débito líquido da nota.")

    reference = f"Nota {broker} {note_number}"
    key = str(uuid5(NAMESPACE_URL, f"opcoes:put-exercise:{broker}:{note_number}:{exercise}"))
    fingerprint = hashlib.sha256(json.dumps({
        "exercise": str(exercise), "settlement": str(settlement), "fees": str(expenses),
        "legs": [(leg.position_id, leg.ticker, leg.quantity, str(leg.strike)) for leg in legs],
    }, sort_keys=True).encode()).hexdigest()
    report = {"nota": reference, "exercicio": str(exercise), "liquidacao": str(settlement),
              "bruto": str(gross), "despesa_compartilhada": str(expenses), "debito": str(debit),
              "exercicios": [(leg.position_id, leg.ticker, leg.quantity, str(leg.strike)) for leg in legs]}

    with db_transaction() as conn:
        if apply:
            receipt = claim_operation_receipt(
                conn, command_name="finance.assign_put_note", idempotency_key=key,
                payload_hash=fingerprint, actor="cli",
            )
            if receipt.replayed:
                return {**report, "status": "já registrada", "recibo": receipt.id}
            ensure_shared_note_links(conn)

        for leg in legs:
            pos = get_position(leg.position_id, conn=conn, for_update=apply)
            if (
                not pos or pos["ticker"] != leg.ticker or pos["status"] != "open"
                or pos["side"] != "short" or pos["strategy_tag"] != "cash_put"
                or pos["is_simulated"] or pos["open_qty"] != leg.quantity
                or pos["contract_expiry"] != str(exercise)
            ):
                raise ValueError(f"Posição #{leg.position_id} incompatível com o exercício da nota.")
            if conn.execute(
                "SELECT 1 FROM equity_holding_events WHERE ticker = %s AND is_simulated = 0 "
                "AND event_date > %s LIMIT 1", (pos["underlying"], str(exercise)),
            ).fetchone():
                raise ValueError(f"Há eventos posteriores de {pos['underlying']}; concilie o estoque antes.")

        if not apply:
            return {**report, "status": "prévia"}

        set_change_context(conn, actor="cli", reason=f"Exercícios documentados em {reference}")
        for leg in legs:
            assign_put(position_id=leg.position_id, strike=float(leg.strike), qty=leg.quantity,
                       date=str(exercise), settlement_date=str(settlement), purchase_fees="0",
                       shared_note_ref=reference, conn=conn)
        fee_id = add_transaction(
            date=str(settlement), type=TransactionType.SHARED_NOTE_FEE, amount=-float(expenses),
            description=f"{reference}; despesas dos exercícios, sem rateio; posições "
                        + ", ".join(f"#{leg.position_id}" for leg in legs), conn=conn,
        )
        link = change_shared_note_link(
            conn, ledger_id=fee_id, broker=broker, note_number=note_number, trade_date=exercise,
            position_ids=sorted(position_ids), amount=expenses, source=reference, apply=True,
        )
        if not link["applied"]:
            raise ValueError(f"A despesa da nota não pôde ser vinculada: {link['status']}.")
        complete_operation_receipt(conn, receipt_id=receipt.id, result_entity_type="ledger", result_entity_id=fee_id)
        return {**report, "status": "registrada", "recibo": receipt.id, "despesa_id": fee_id}

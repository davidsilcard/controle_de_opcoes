"""Full close of a bought option from a confirmed brokerage note."""

from datetime import date
from decimal import Decimal
import hashlib
import json
from uuid import NAMESPACE_URL, uuid5

from .change_history import set_change_context
from .db import db_transaction
from .finance import TransactionType, add_transaction, sync_position_realized_pnl
from .operation_receipts import claim_operation_receipt, complete_operation_receipt
from .portfolio import get_position, record_option_sale
from .put_assignment_note import parse_note_money
from .utils import infer_option_type


def register_option_sale(
    *, position_id: int, ticker: str, quantity: int, price: str, fees: str,
    trade_date: str, settlement_date: str, note_ref: str, net_credit: str,
    adjustment_date: str | None, apply: bool,
) -> dict:
    ticker = ticker.strip().upper()
    note_ref = note_ref.strip().upper()
    sale_date = date.fromisoformat(trade_date)
    settlement = date.fromisoformat(settlement_date)
    adjustment = date.fromisoformat(adjustment_date) if adjustment_date else None
    unit_price = parse_note_money(price)
    expense = parse_note_money(fees)
    credit = parse_note_money(net_credit)
    if (
        position_id <= 0 or not infer_option_type(ticker) or not note_ref or quantity <= 0
        or settlement < sale_date or (adjustment and adjustment > sale_date)
        or credit <= 0 or unit_price * quantity - expense != credit
    ):
        raise ValueError("Confira posição, nota, datas, quantidade e crédito líquido da venda.")

    report = {
        "posição": position_id, "ticker": ticker, "nota": note_ref, "pregão": str(sale_date),
        "liquidação": str(settlement), "quantidade_vendida": quantity, "preço": str(unit_price),
        "despesa": str(expense), "crédito": str(credit),
        "data_ajuste": str(adjustment) if adjustment else None,
    }
    key = str(uuid5(NAMESPACE_URL, f"opcoes:long-option-sale:{note_ref}:{position_id}"))
    fingerprint = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    with db_transaction() as conn:
        if apply:
            receipt = claim_operation_receipt(
                conn, command_name="finance.sell_bought_option", idempotency_key=key,
                payload_hash=fingerprint, actor="cli",
            )
            if receipt.replayed:
                return {**report, "status": "já registrada", "recibo": receipt.id}

        pos = get_position(position_id, conn=conn, for_update=apply)
        if (
            not pos or pos["ticker"] != ticker or pos["side"] != "long" or pos["is_simulated"]
            or pos["strategy_tag"] != "ranking" or pos["status"] != "open" or pos["partial_qty"]
        ):
            raise ValueError("A nota exige uma posição real comprada, aberta e sem baixas parciais.")
        opened = date.fromisoformat(pos["trade_date"])
        if sale_date < opened or (pos["contract_expiry"] and trade_date > pos["contract_expiry"]):
            raise ValueError("A data da venda precisa estar entre a abertura e o vencimento cadastrado.")
        if quantity != pos["qty"] and (not adjustment or adjustment <= opened):
            raise ValueError("A quantidade divergente exige a data do ajuste contratual após a compra.")

        original_cost = (Decimal(str(pos["entry_price"])) * pos["qty"] + Decimal(str(pos["fees"]))).quantize(
            Decimal("0.01")
        )
        rows = conn.execute(
            "SELECT type, amount FROM ledger WHERE position_id = %s ORDER BY id", (position_id,)
        ).fetchall()
        if len(rows) != 1 or rows[0]["type"] != "BUY" or Decimal(str(rows[0]["amount"])) != -original_cost:
            raise ValueError("O caixa deve conter somente o débito original da compra, com a despesa de entrada.")
        report["quantidade_original"] = pos["qty"]
        report["custo_original"] = str(original_cost)
        report["resultado"] = str(credit - original_cost)
        if not apply:
            return {**report, "status": "prévia"}

        set_change_context(conn, actor="cli", reason=f"Venda para encerrar documentada em {note_ref}")
        record_option_sale(
            position_id=position_id, date=str(sale_date), price=float(unit_price), quantity=quantity,
            fees=float(expense), settlement_date=str(settlement), note_ref=note_ref,
            adjustment_date=str(adjustment) if adjustment else None, conn=conn,
        )
        movement = add_transaction(
            date=str(settlement), type=TransactionType.SELL, amount=float(credit),
            description=f"Venda opção {ticker} ({quantity}x), {note_ref}",
            position_id=position_id, conn=conn,
        )
        sync_position_realized_pnl(position_id=position_id, conn=conn)
        complete_operation_receipt(conn, receipt_id=receipt.id, result_entity_type="ledger", result_entity_id=movement)
        return {**report, "status": "registrada", "recibo": receipt.id}

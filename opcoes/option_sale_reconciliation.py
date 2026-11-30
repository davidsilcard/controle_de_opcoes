"""Conferência de caixa e resultado de uma venda documentada de opção comprada."""

from collections import defaultdict
from decimal import Decimal
from typing import Any, Mapping, Sequence

from . import finance


def expected_movements(position: Mapping[str, Any]) -> dict[str, tuple[str, float]]:
    if not position.get("option_sale_note_ref"):
        return {}

    buy = Decimal(str(position["entry_price"])) * int(position["qty"])
    buy += Decimal(str(position.get("fees") or 0))
    sell = Decimal(str(position["exit_price"])) * int(position["option_sale_qty"])
    sell -= Decimal(str(position.get("option_sale_fees") or 0))
    cent = Decimal("0.01")
    buy = buy.quantize(cent)
    sell = sell.quantize(cent)
    return {
        "BUY": (str(position["trade_date"]), float(-buy)),
        "SELL": (str(position["option_sale_settlement_date"]), float(sell)),
        "REALIZED": (str(position["exit_date"]), float(sell - buy)),
    }


def load_movements(positions: Sequence[Mapping[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    ids = [int(p["id"]) for p in positions if p.get("option_sale_note_ref")]
    return finance.get_option_sale_movements(ids)


def compare_movements(
    position: Mapping[str, Any],
    expected: Mapping[str, tuple[str, float]],
    sums: Mapping[str, float],
    movements: Sequence[Mapping[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    labels = {"BUY": "Compra da opção", "SELL": "Venda da opção comprada", "REALIZED": "Resultado da venda"}
    by_type: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    simulated = bool(position.get("is_simulated"))
    for movement in movements or ():
        if bool(movement["is_simulated"]) == simulated:
            by_type[movement["type"]].append(movement)

    checks = {}
    for kind, (date, amount) in expected.items():
        rows = by_type[kind]
        if movements is None:
            actual = sums.get(kind)
            matches = actual is not None and round(float(actual), 2) == amount
            recorded = "nenhum lançamento" if actual is None else f"R$ {actual:.2f}"
        else:
            matches = len(rows) == 1 and rows[0]["date"] == date and round(float(rows[0]["amount"]), 2) == amount
            recorded = ", ".join(
                f"#{row['id']} R$ {row['amount']:.2f} em {row['date']}" for row in rows
            ) or "nenhum lançamento"
        checks[kind] = {
            "rule": f"OPCAO_COMPRADA_{kind}_DIVERGENTE",
            "expected": {"date": date, "amount": amount},
            "recorded": rows if movements is not None else sums.get(kind),
            "status": ("confirmed" if movements is not None else "sum_only") if matches else "divergent",
            "source": position["option_sale_note_ref"],
            "message": f"{labels[kind]} ({kind}) — esperado R$ {amount:.2f} em {date}. Registrado: {recorded}.",
        }
    return checks

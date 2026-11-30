import datetime as dt
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from .config import (
    get_postgres_schema,
)
from .change_history import ensure_change_history, set_change_context
from .operation_receipts import ensure_operation_receipts
from .db_health import resolve_postgres_target
from .utils import infer_option_type


class TransactionType(str, Enum):
    DEPOSIT = "DEPOSIT"  # Aporte novo
    WITHDRAWAL = "WITHDRAW"  # Retirada
    PREMIUM = "PREMIUM"  # Prêmio recebido de venda de opção
    ASSIGNMENT = "ASSIGN"  # Custo de exercício (compra da ação)
    BUY = "BUY"  # Compra direta de ativo
    SELL = "SELL"  # Venda direta de ativo
    DARF = "DARF"  # Provisão/pagamento de IR (DARF)
    DIVIDEND = "DIVIDEND"  # Dividendos recebidos
    REALIZED = "REALIZED"  # Resultado realizado da baixa/parcial
    SHARED_NOTE_FEE = "SHARED_NOTE_FEE"  # Despesa de nota sem rateio por posição


@dataclass
class Transaction:
    id: int
    date: str
    type: TransactionType
    amount: float
    description: Optional[str] = None
    position_id: Optional[int] = None  # Link opcional com uma posição específica
    is_simulated: bool = False
    position_strategy_tag: Optional[str] = None
    reversal_of_id: Optional[int] = None
    reversal_id: Optional[int] = None


class _PgResult:
    def __init__(
        self,
        rows: Optional[list[Mapping[str, Any]]] = None,
        *,
        rowcount: int = 0,
        lastrowid: Optional[int] = None,
    ) -> None:
        self._rows = list(rows or [])
        self.rowcount = int(rowcount or 0)
        self.lastrowid = lastrowid

    def fetchone(self):
        if not self._rows:
            return None
        return self._rows[0]

    def fetchall(self):
        return list(self._rows)


class _DbConn:
    def __init__(
        self,
        *,
        backend: str,
        raw_conn: Any,
        pg_row_factory: Any = None,
    ) -> None:
        self.backend = backend
        self._raw_conn = raw_conn
        self._pg_row_factory = pg_row_factory

    def execute(self, query: str, params: Sequence[object] = ()):
        query_pg = query.replace("%", "%%").replace("?", "%s")
        with self._raw_conn.cursor(row_factory=self._pg_row_factory) as cur:
            cur.execute(query_pg, tuple(params))
            rowcount = int(cur.rowcount or 0)
            if cur.description is None:
                return _PgResult([], rowcount=rowcount)
            rows = cur.fetchall()
            return _PgResult(rows, rowcount=rowcount)

    def commit(self) -> None:
        self._raw_conn.commit()

    def rollback(self) -> None:
        self._raw_conn.rollback()

    def close(self) -> None:
        self._raw_conn.close()

    @property
    def in_transaction(self) -> bool:
        info = getattr(self._raw_conn, "info", None)
        status = getattr(info, "transaction_status", None)
        if status is None:
            return False
        status_name = str(getattr(status, "name", status)).upper()
        return status_name not in {"IDLE", "UNKNOWN"}


def _quote_ident(value: str) -> str:
    return '"' + str(value).replace('"', '""') + '"'


def _first_col(row: Any) -> Any:
    if row is None:
        return None
    if isinstance(row, Mapping):
        values = list(row.values())
        return values[0] if values else None
    try:
        return row[0]
    except Exception:
        return None


def _connect_postgres(*, ensure_schema: bool = False) -> _DbConn:
    target, errors = resolve_postgres_target()
    if target is None:
        reasons = "; ".join(errors) if errors else "configuração ausente"
        raise RuntimeError(f"PostgreSQL não configurado: {reasons}")
    try:
        import psycopg
        from psycopg.rows import dict_row
    except Exception as exc:
        raise RuntimeError(
            "Driver psycopg não encontrado. Instale com: uv add psycopg[binary]"
        ) from exc

    schema = get_postgres_schema()
    raw_conn = psycopg.connect(target.dsn, row_factory=dict_row)
    with raw_conn.cursor() as cur:
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {_quote_ident(schema)}")
        cur.execute(f"SET search_path TO {_quote_ident(schema)}")
    conn = _DbConn(backend="postgres", raw_conn=raw_conn, pg_row_factory=dict_row)
    if ensure_schema:
        _ensure_table(conn, commit=True)
    return conn


def _get_conn(*, ensure_schema: bool = False) -> _DbConn:
    return _connect_postgres(ensure_schema=ensure_schema)


def _wrap_existing_conn(conn: Any) -> _DbConn:
    if isinstance(conn, _DbConn):
        return conn
    return _DbConn(backend="postgres", raw_conn=conn)


def _resolve_conn(
    conn: Optional[Any],
    *,
    ensure_schema: bool = False,
) -> tuple[_DbConn, bool]:
    if conn is None:
        return _get_conn(ensure_schema=ensure_schema), True
    db = _wrap_existing_conn(conn)
    if ensure_schema:
        _ensure_table(db, commit=not db.in_transaction)
    return db, False


def _ensure_table(conn: _DbConn, *, commit: bool) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ledger (
            id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
            date TEXT NOT NULL,
            type TEXT NOT NULL,
            amount DOUBLE PRECISION NOT NULL,
            description TEXT,
            position_id BIGINT,
            reversal_of_id BIGINT
        )
        """
    )
    # Garantir colunas extras em versões antigas do banco
    existing = {
        str(row["column_name"])
        for row in conn.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'ledger'
            """
        ).fetchall()
    }
    if "is_simulated" not in existing:
        conn.execute(
            'ALTER TABLE ledger ADD COLUMN IF NOT EXISTS "is_simulated" INTEGER DEFAULT 0'
        )
    if "reversal_of_id" not in existing:
        conn.execute('ALTER TABLE ledger ADD COLUMN IF NOT EXISTS "reversal_of_id" BIGINT')
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_ledger_type_position_id ON ledger (type, position_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_ledger_position_id ON ledger (position_id)"
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ledger_date ON ledger (date DESC)")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_ledger_reversal_once "
        "ON ledger (reversal_of_id) WHERE reversal_of_id IS NOT NULL"
    )
    ensure_change_history(conn)
    ensure_operation_receipts(conn)
    if commit:
        conn.commit()


def _normalize_strategy_tag(value: Optional[str]) -> Optional[str]:
    text = (value or "").strip().lower()
    return text or None


def _table_exists(conn: _DbConn, table_name: str) -> bool:
    row = conn.execute("SELECT to_regclass(?)", (table_name,)).fetchone()
    return _first_col(row) is not None


def _has_positions_table(conn: _DbConn) -> bool:
    return _table_exists(conn, "positions")


def _has_ledger_table(conn: _DbConn) -> bool:
    return _table_exists(conn, "ledger")


def option_tax_rate(trade_type: str) -> float:
    """Retorna alíquota de IR para opções: 20% day trade, 15% swing."""
    return 0.20 if "day" in (trade_type or "").lower() else 0.15


def calculate_option_premium(
    *, entry_price: float, qty: int, fees: float = 0.0
) -> float:
    """Calcula prêmio líquido de taxas para venda de opção."""
    return (float(entry_price) * int(qty)) - float(fees or 0.0)


def calculate_option_purchase(
    *, entry_price: float, qty: int, fees: float = 0.0
) -> float:
    """Calcula desembolso total para compra de opção."""
    return -((float(entry_price) * int(qty)) + float(fees or 0.0))


def calculate_darf_provision(*, premium_amount: float, trade_type: str) -> float:
    """Calcula provisão de DARF (valor negativo), arredondada a centavos."""
    base_ir = max(0.0, float(premium_amount))
    if base_ir <= 0:
        return 0.0
    return -round(base_ir * option_tax_rate(trade_type), 2)


def add_transaction(
    date: str,
    type: TransactionType,
    amount: float,
    description: str = None,
    position_id: int = None,
    is_simulated: bool = False,
    reversal_of_id: int = None,
    conn: Optional[Any] = None,
) -> int:
    """Registra uma transação financeira."""
    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        type_value = type.value if isinstance(type, TransactionType) else str(type)
        params = (
            date,
            type_value,
            amount,
            description,
            position_id,
            1 if is_simulated else 0,
            int(reversal_of_id) if reversal_of_id is not None else None,
        )
        if db.backend == "postgres":
            row = db.execute(
                """
                INSERT INTO ledger (
                    date, type, amount, description, position_id, is_simulated, reversal_of_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                params,
            ).fetchone()
            tx_id = _first_col(row)
        else:
            cur = db.execute(
                """
                INSERT INTO ledger (
                    date, type, amount, description, position_id, is_simulated, reversal_of_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                params,
            )
            tx_id = getattr(cur, "lastrowid", None)
        if tx_id is None:
            raise RuntimeError("Falha ao obter id da transação inserida.")
        if owns_conn:
            db.commit()
        return int(tx_id)
    finally:
        if owns_conn:
            db.close()


def get_balance(mode: str = "all") -> float:
    """
    Retorna o saldo atual.
    mode: "all" (padrão), "real" (apenas não simuladas), "simulated" (apenas fictícias).
    """
    mode = (mode or "all").lower()
    conn = _get_conn()
    try:
        if not _has_ledger_table(conn):
            return 0.0
        where_parts = ["type <> ?"]
        params: list[object] = [TransactionType.REALIZED.value]
        if mode == "real":
            where_parts.append("is_simulated = 0")
        elif mode == "simulated":
            where_parts.append("is_simulated = 1")
        where = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""
        row = conn.execute(
            f"SELECT SUM(amount) as total FROM ledger {where}", params
        ).fetchone()
        if not row:
            return 0.0
        if isinstance(row, Mapping):
            total = row.get("total")
        else:
            total = row[0]
        return float(total) if total is not None else 0.0
    finally:
        conn.close()


def get_monthly_premiums(
    limit_months: int = 12,
    *,
    is_simulated: Optional[bool] = False,
    include_darf: bool = False,
    include_buyback: bool = False,
    strategy_tag: Optional[str] = None,
) -> List[dict]:
    """Retorna soma de prêmios agrupados por mês (YYYY-MM).

    - is_simulated: False (padrão) -> somente real; True -> somente simulado; None -> ambos.
    - include_darf: soma também DARF (negativo) para exibir líquido fiscal (PREMIUM - DARF).
    - include_buyback: soma também recompras (`BUY`) vinculadas à opção
      (descrição iniciando em `Recompra opção`), para visão operacional de caixa.
    """
    conn = _get_conn()
    try:
        if not _has_ledger_table(conn):
            return []
        strategy = _normalize_strategy_tag(strategy_tag)
        where: list[str] = []
        params: list[object] = []
        use_strategy_filter = strategy is not None
        if use_strategy_filter and not _has_positions_table(conn):
            return []
        type_filters = ["l.type = ?"]
        params.append(TransactionType.PREMIUM.value)
        if include_darf:
            # DARF de provisão é lançado com position_id; evita misturar com DARF "pago" (manual).
            type_filters.append("(l.type = ? AND l.position_id IS NOT NULL)")
            params.append(TransactionType.DARF.value)
        if include_buyback:
            # Recompra registrada automaticamente no encerramento de opção vendida.
            type_filters.append(
                "(l.type = ? AND l.position_id IS NOT NULL AND COALESCE(l.description, '') LIKE 'Recompra opção %')"
            )
            params.append(TransactionType.BUY.value)
        where.append(f"({' OR '.join(type_filters)})")
        if is_simulated is not None:
            where.append("COALESCE(l.is_simulated, 0) = ?")
            params.append(1 if is_simulated else 0)
        if use_strategy_filter:
            where.append("l.position_id IS NOT NULL")
            where.append("COALESCE(LOWER(p.strategy_tag), '') = ?")
            params.append(strategy)
            from_clause = "FROM ledger l LEFT JOIN positions p ON p.id = l.position_id"
        else:
            from_clause = "FROM ledger l"

        query = f"""
            SELECT l.date AS raw_date, l.amount AS amount
            {from_clause}
            WHERE {' AND '.join(where)}
            ORDER BY l.date ASC
        """
        rows = conn.execute(query, params).fetchall()
        monthly_totals: dict[str, float] = {}
        for row in rows:
            month = normalize_month_label(row["raw_date"])
            if not month:
                continue
            monthly_totals[month] = float(monthly_totals.get(month, 0.0)) + float(
                row["amount"] or 0.0
            )
        ordered_months = sorted(monthly_totals.keys())
        if limit_months > 0:
            ordered_months = ordered_months[-int(limit_months) :]
        return [
            {"month": month, "total": monthly_totals[month]} for month in ordered_months
        ]
    finally:
        conn.close()


def normalize_month_label(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text
    match = re.search(r"(?P<year>\d{3,4})\D+(?P<month>\d{0,2})", text)
    if not match:
        return text
    year_text = match.group("year")
    month_text = match.group("month") or ""
    year = int(year_text)
    if len(year_text) == 3:
        # Algumas datas antigas ficaram truncadas como "026-04-".
        year = 2000 + year
    if month_text == "0":
        # Quando o mês veio truncado como "2026-0", tratamos como janeiro.
        month = 1
    elif month_text.isdigit():
        month = int(month_text)
    else:
        return text
    if month < 1 or month > 12:
        return text
    return f"{year:04d}-{month:02d}"


def get_transactions(
    limit: int = 50,
    *,
    is_simulated: Optional[bool] = None,
    strategy_tag: Optional[str] = None,
    include_unlinked: bool = True,
) -> List[Transaction]:
    conn = _get_conn(ensure_schema=True)
    try:
        if not _has_ledger_table(conn):
            return []
        where: list[str] = []
        params: list[object] = []
        strategy = _normalize_strategy_tag(strategy_tag)
        has_positions = _has_positions_table(conn)

        if is_simulated is not None:
            where.append("COALESCE(l.is_simulated, 0) = ?")
            params.append(1 if is_simulated else 0)

        if strategy:
            if has_positions:
                if include_unlinked:
                    where.append(
                        "(l.position_id IS NULL OR COALESCE(LOWER(p.strategy_tag), '') = ?)"
                    )
                else:
                    where.append("COALESCE(LOWER(p.strategy_tag), '') = ?")
                params.append(strategy)
            elif include_unlinked:
                where.append("l.position_id IS NULL")
            else:
                return []

        where_clause = f"WHERE {' AND '.join(where)}" if where else ""
        if has_positions:
            query = f"""
                SELECT l.*, p.strategy_tag AS position_strategy_tag,
                       reversal.id AS reversal_id
                FROM ledger l
                LEFT JOIN positions p ON p.id = l.position_id
                LEFT JOIN ledger reversal ON reversal.reversal_of_id = l.id
                {where_clause}
                ORDER BY l.date DESC, l.id DESC
                LIMIT ?
            """
        else:
            query = f"""
                SELECT l.*, reversal.id AS reversal_id
                FROM ledger l
                LEFT JOIN ledger reversal ON reversal.reversal_of_id = l.id
                {where_clause}
                ORDER BY l.date DESC, l.id DESC
                LIMIT ?
            """
        rows = conn.execute(query, (*params, int(limit))).fetchall()
        return [
            Transaction(
                id=r["id"],
                date=r["date"],
                type=TransactionType(r["type"]),
                amount=r["amount"],
                description=r["description"],
                position_id=r["position_id"],
                is_simulated=(
                    bool(r["is_simulated"] or 0)
                    if "is_simulated" in r.keys()
                    else False
                ),
                position_strategy_tag=(
                    r["position_strategy_tag"]
                    if "position_strategy_tag" in r.keys()
                    else None
                ),
                reversal_of_id=(
                    int(r["reversal_of_id"])
                    if "reversal_of_id" in r.keys() and r["reversal_of_id"] is not None
                    else None
                ),
                reversal_id=(
                    int(r["reversal_id"])
                    if "reversal_id" in r.keys() and r["reversal_id"] is not None
                    else None
                ),
            )
            for r in rows
        ]
    finally:
        conn.close()


def get_ledger_sums_by_position(
    *,
    types: Optional[List[TransactionType]] = None,
    is_simulated: Optional[bool] = None,
    conn: Optional[Any] = None,
) -> Dict[int, Dict[str, float]]:
    db, owns_conn = _resolve_conn(conn)
    try:
        if not _has_ledger_table(db):
            return {}
        where: list[str] = ["position_id IS NOT NULL"]
        params: list[object] = []
        if types:
            placeholders = ",".join("?" for _ in types)
            where.append(f"type IN ({placeholders})")
            params.extend(
                [t.value if isinstance(t, TransactionType) else str(t) for t in types]
            )
        if is_simulated is not None:
            where.append("COALESCE(is_simulated, 0) = ?")
            params.append(1 if is_simulated else 0)

        query = f"""
            SELECT position_id, type, SUM(amount) AS total
            FROM ledger
            WHERE {' AND '.join(where)}
            GROUP BY position_id, type
        """
        rows = db.execute(query, params).fetchall()
        result: Dict[int, Dict[str, float]] = {}
        for r in rows:
            pid = int(r["position_id"])
            if pid not in result:
                result[pid] = {}
            result[pid][str(r["type"])] = float(r["total"] or 0.0)
        return result
    finally:
        if owns_conn:
            db.close()


def get_option_sale_movements(position_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    """Lê os movimentos ativos por ID, preservando as datas e a multiplicidade."""
    movements: dict[int, list[dict[str, Any]]] = {}
    if not position_ids:
        return movements
    db, owns_conn = _resolve_conn(None)
    try:
        if not _has_ledger_table(db):
            return movements
        rows = db.execute(
            """
            SELECT l.id, l.position_id, l.type, l.date, l.amount, l.is_simulated
            FROM ledger l
            WHERE l.position_id = ANY(?) AND l.type IN ('BUY', 'SELL', 'REALIZED')
              AND l.reversal_of_id IS NULL
              AND NOT EXISTS (SELECT 1 FROM ledger r WHERE r.reversal_of_id = l.id)
            ORDER BY l.id
            """,
            (position_ids,),
        ).fetchall()
        for row in rows:
            movements.setdefault(int(row["position_id"]), []).append(dict(row))
        return movements
    finally:
        if owns_conn:
            db.close()


def recalc_position_premium_and_darf(
    *,
    position_id: int,
    trade_date: str,
    ticker: str,
    qty: int,
    premium_amount: float,
    trade_type: str,
    is_simulated: bool,
    conn: Optional[Any] = None,
) -> Dict[str, float]:
    """Recalcula (upsert) prêmio e DARF vinculados a uma posição."""
    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        cur = db.execute(
            """
            SELECT id, type
            FROM ledger
            WHERE position_id = ? AND type IN (?, ?)
            ORDER BY id ASC
            """,
            (
                int(position_id),
                TransactionType.PREMIUM.value,
                TransactionType.DARF.value,
            ),
        )
        rows = cur.fetchall()
        by_type: Dict[str, List[int]] = {
            TransactionType.PREMIUM.value: [],
            TransactionType.DARF.value: [],
        }
        for r in rows:
            by_type[str(r["type"])].append(int(r["id"]))

        # PREMIUM
        if premium_amount > 0:
            if by_type[TransactionType.PREMIUM.value]:
                tx_id = by_type[TransactionType.PREMIUM.value][0]
                db.execute(
                    """
                    UPDATE ledger
                    SET date = ?, amount = ?, description = ?, is_simulated = ?
                    WHERE id = ?
                    """,
                    (
                        trade_date,
                        float(premium_amount),
                        f"Prêmio {ticker} ({int(qty)}x)",
                        1 if is_simulated else 0,
                        tx_id,
                    ),
                )
                extra_ids = by_type[TransactionType.PREMIUM.value][1:]
                if extra_ids:
                    db.execute(
                        f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in extra_ids)})",
                        extra_ids,
                    )
            else:
                add_transaction(
                    date=trade_date,
                    type=TransactionType.PREMIUM,
                    amount=float(premium_amount),
                    description=f"Prêmio {ticker} ({int(qty)}x)",
                    position_id=position_id,
                    is_simulated=is_simulated,
                    conn=db,
                )
        else:
            ids = by_type[TransactionType.PREMIUM.value]
            if ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in ids)})",
                    ids,
                )

        # DARF
        aliquota_opts = option_tax_rate(trade_type)
        darf_amount = calculate_darf_provision(
            premium_amount=premium_amount,
            trade_type=trade_type,
        )

        if darf_amount != 0.0:
            if by_type[TransactionType.DARF.value]:
                tx_id = by_type[TransactionType.DARF.value][0]
                db.execute(
                    """
                    UPDATE ledger
                    SET date = ?, amount = ?, description = ?, is_simulated = ?
                    WHERE id = ?
                    """,
                    (
                        trade_date,
                        float(darf_amount),
                        f"Provisão DARF {ticker} ({int(aliquota_opts*100)}%)",
                        1 if is_simulated else 0,
                        tx_id,
                    ),
                )
                extra_ids = by_type[TransactionType.DARF.value][1:]
                if extra_ids:
                    db.execute(
                        f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in extra_ids)})",
                        extra_ids,
                    )
            else:
                add_transaction(
                    date=trade_date,
                    type=TransactionType.DARF,
                    amount=float(darf_amount),
                    description=f"Provisão DARF {ticker} ({int(aliquota_opts*100)}%)",
                    position_id=position_id,
                    is_simulated=is_simulated,
                    conn=db,
                )
        else:
            ids = by_type[TransactionType.DARF.value]
            if ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in ids)})",
                    ids,
                )

        if owns_conn:
            db.commit()

        return {
            "premium": float(premium_amount),
            "darf": float(darf_amount),
        }
    finally:
        if owns_conn:
            db.close()


def sync_short_option_buyback(
    *,
    position_id: int,
    ticker: str,
    qty: int,
    partial_qty: Optional[int],
    status: Optional[str],
    exit_date: Optional[str],
    exit_price: Optional[float],
    is_simulated: bool,
    buyback_fees: float = 0.0,
    conn: Optional[Any] = None,
) -> float:
    """Sincroniza a recompra de encerramento (BUY) para opção vendida."""

    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        cur = db.execute(
            """
            SELECT id
            FROM ledger
            WHERE position_id = ?
              AND type = ?
              AND COALESCE(description, '') LIKE 'Recompra opção %'
            ORDER BY id ASC
            """,
            (int(position_id), TransactionType.BUY.value),
        )
        existing_ids = [int(r["id"]) for r in cur.fetchall()]

        is_closed = (status or "").strip().lower() == "closed"
        close_qty = max(int(qty or 0) - int(partial_qty or 0), 0)
        close_date = (exit_date or "").strip()
        close_price = float(exit_price or 0.0)
        should_have = (
            is_closed and bool(close_date) and close_qty > 0 and close_price > 0.0
        )

        if not should_have:
            if existing_ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in existing_ids)})",
                    existing_ids,
                )
            if owns_conn:
                db.commit()
            return 0.0

        amount = -round(close_price * close_qty + float(buyback_fees or 0.0), 2)
        description = f"Recompra opção {ticker} ({close_qty}x)"

        if existing_ids:
            db.execute(
                """
                UPDATE ledger
                SET date = ?, amount = ?, description = ?, is_simulated = ?
                WHERE id = ?
                """,
                (
                    close_date,
                    amount,
                    description,
                    1 if is_simulated else 0,
                    existing_ids[0],
                ),
            )
            extra_ids = existing_ids[1:]
            if extra_ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in extra_ids)})",
                    extra_ids,
                )
        else:
            add_transaction(
                date=close_date,
                type=TransactionType.BUY,
                amount=amount,
                description=description,
                position_id=position_id,
                is_simulated=is_simulated,
                conn=db,
            )

        if owns_conn:
            db.commit()
        return amount
    finally:
        if owns_conn:
            db.close()


def sync_long_option_entry_buy(
    *,
    position_id: int,
    ticker: str,
    trade_date: str,
    qty: int,
    entry_price: float,
    fees: float,
    side: str,
    strategy_tag: str | None,
    is_simulated: bool,
    conn: Optional[Any] = None,
) -> float:
    """Mantem o BUY de entrada para opcao comprada de ranking."""

    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        ticker_norm = str(ticker or "").strip().upper()
        applies = (
            infer_option_type(ticker_norm) in {"CALL", "PUT"}
            and str(side or "").strip().lower() == "long"
            and str(strategy_tag or "").strip().lower() == "ranking"
            and int(qty or 0) > 0
            and float(entry_price or 0.0) > 0
            and str(trade_date or "").strip()
        )
        rows = db.execute(
            """
            SELECT id
            FROM ledger
            WHERE position_id = ? AND type = ? AND description LIKE ?
            ORDER BY id
            """,
            (int(position_id), TransactionType.BUY.value, "Compra opção %"),
        ).fetchall()
        ids = [int(row["id"] if isinstance(row, Mapping) else row[0]) for row in rows]

        if not applies:
            if ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in ids)})",
                    ids,
                )
            if owns_conn:
                db.commit()
            return 0.0

        amount = round(
            calculate_option_purchase(entry_price=entry_price, qty=qty, fees=fees),
            2,
        )
        description = f"Compra opção {ticker_norm} ({int(qty)}x)"
        if ids:
            first_id, *extra_ids = ids
            db.execute(
                """
                UPDATE ledger
                SET date = ?, amount = ?, description = ?, is_simulated = ?
                WHERE id = ?
                """,
                (
                    str(trade_date),
                    amount,
                    description,
                    1 if is_simulated else 0,
                    first_id,
                ),
            )
            if extra_ids:
                db.execute(
                    f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in extra_ids)})",
                    extra_ids,
                )
        else:
            add_transaction(
                date=str(trade_date),
                type=TransactionType.BUY,
                amount=amount,
                description=description,
                position_id=int(position_id),
                is_simulated=is_simulated,
                conn=db,
            )

        if owns_conn:
            db.commit()
        return amount
    finally:
        if owns_conn:
            db.close()


def long_option_entry_buy_fees(position: Mapping[str, Any]) -> float:
    """Retorna a taxa que pertence ao BUY de entrada de uma opcao comprada."""

    status = str(position.get("status") or "").strip().lower()
    has_close = (
        bool(str(position.get("exit_date") or "").strip())
        and position.get("exit_price") is not None
    )
    if status == "closed" and has_close:
        return 0.0
    return float(position.get("fees") or 0.0)


def sync_position_realized_pnl(
    *,
    position_id: Optional[int] = None,
    position: Optional[Mapping[str, Any]] = None,
    conn: Optional[Any] = None,
) -> Dict[str, float]:
    """Sincroniza eventos de resultado realizado vinculados à posição."""

    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        pos = position
        if pos is None:
            if position_id is None:
                raise ValueError("Informe position_id ou position.")
            from .portfolio import get_position

            raw_conn = getattr(db, "_raw_conn", db)
            pos = get_position(int(position_id), conn=raw_conn)

        if not pos:
            return {}

        from .tax import build_position_tax_events

        pid = int(pos.get("id") or position_id or 0)
        ticker = str(pos.get("ticker") or "").strip().upper() or "POS"
        expected_events = {
            event.phase: event
            for event in build_position_tax_events(pos)
            if event.position_id is not None
        }

        rows = db.execute(
            """
            SELECT id, description
            FROM ledger
            WHERE position_id = ? AND type = ?
            ORDER BY id ASC
            """,
            (pid, TransactionType.REALIZED.value),
        ).fetchall()

        rows_by_phase: Dict[str, List[int]] = {"partial": [], "close": [], "other": []}
        for row in rows:
            description = str(row.get("description") or "").strip().lower()
            if description.startswith("resultado parcial "):
                rows_by_phase["partial"].append(int(row["id"]))
            elif description.startswith("resultado encerramento "):
                rows_by_phase["close"].append(int(row["id"]))
            else:
                rows_by_phase["other"].append(int(row["id"]))

        synced: Dict[str, float] = {}
        for phase, phase_label in (("partial", "parcial"), ("close", "encerramento")):
            event = expected_events.get(phase)
            current_ids = rows_by_phase[phase]
            if event is None:
                if current_ids:
                    db.execute(
                        f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in current_ids)})",
                        current_ids,
                    )
                continue

            description = f"Resultado {phase_label} {ticker} ({int(event.qty)}x, {event.trade_type})"
            if current_ids:
                db.execute(
                    """
                    UPDATE ledger
                    SET date = ?, amount = ?, description = ?, is_simulated = ?
                    WHERE id = ?
                    """,
                    (
                        event.date,
                        float(event.amount),
                        description,
                        1 if event.is_simulated else 0,
                        current_ids[0],
                    ),
                )
                extra_ids = current_ids[1:]
                if extra_ids:
                    db.execute(
                        f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in extra_ids)})",
                        extra_ids,
                    )
            else:
                add_transaction(
                    date=event.date,
                    type=TransactionType.REALIZED,
                    amount=float(event.amount),
                    description=description,
                    position_id=pid,
                    is_simulated=event.is_simulated,
                    conn=db,
                )
            synced[phase] = float(event.amount)

        other_ids = rows_by_phase["other"]
        if other_ids:
            db.execute(
                f"DELETE FROM ledger WHERE id IN ({','.join('?' for _ in other_ids)})",
                other_ids,
            )

        if owns_conn:
            db.commit()
        return synced
    finally:
        if owns_conn:
            db.close()


def sync_position_closure_effects(
    *,
    position_id: int,
    position: Optional[Mapping[str, Any]] = None,
    conn: Optional[Any] = None,
) -> Dict[str, Any]:
    """Mantém ledger alinhado após parcial, encerramento ou reabertura."""

    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        pos = position
        if pos is None:
            from .portfolio import get_position

            raw_conn = getattr(db, "_raw_conn", db)
            pos = get_position(int(position_id), conn=raw_conn)
        if not pos:
            return {"buyback": 0.0, "realized": {}}

        ticker = str(pos.get("ticker") or "").strip().upper()
        side = str(pos.get("side") or "").strip().lower()
        buyback_amount = 0.0
        if infer_option_type(ticker) in {"CALL", "PUT"} and side == "short":
            buyback_amount = sync_short_option_buyback(
                position_id=int(position_id),
                ticker=ticker,
                qty=int(pos.get("qty") or 0),
                partial_qty=int(pos.get("partial_qty") or 0),
                status=str(pos.get("status") or ""),
                exit_date=str(pos.get("exit_date") or "") or None,
                exit_price=(
                    float(pos.get("exit_price"))
                    if pos.get("exit_price") is not None
                    else None
                ),
                is_simulated=bool(pos.get("is_simulated") or 0),
                buyback_fees=float(pos.get("buyback_fees") or 0.0),
                conn=db,
            )
        if infer_option_type(ticker) in {"CALL", "PUT"} and side == "long" and not pos.get("option_sale_note_ref"):
            sync_long_option_entry_buy(
                position_id=int(position_id),
                ticker=ticker,
                trade_date=str(pos.get("trade_date") or ""),
                qty=int(pos.get("qty") or 0),
                entry_price=float(pos.get("entry_price") or 0.0),
                fees=long_option_entry_buy_fees(pos),
                side=side,
                strategy_tag=str(pos.get("strategy_tag") or ""),
                is_simulated=bool(pos.get("is_simulated") or 0),
                conn=db,
            )

        realized = sync_position_realized_pnl(position=pos, conn=db)
        if owns_conn:
            db.commit()
        return {"buyback": buyback_amount, "realized": realized}
    finally:
        if owns_conn:
            db.close()


def get_premium_position_ids(position_ids: Optional[List[int]] = None) -> set[int]:
    if position_ids is not None and not position_ids:
        return set()
    conn = _get_conn()
    try:
        if not _has_ledger_table(conn):
            return set()
        params: list[object] = [TransactionType.PREMIUM.value]
        query = "SELECT DISTINCT position_id FROM ledger WHERE type = ? AND position_id IS NOT NULL"
        if position_ids:
            placeholders = ",".join("?" for _ in position_ids)
            query += f" AND position_id IN ({placeholders})"
            params.extend([int(pid) for pid in position_ids])
        rows = conn.execute(query, params).fetchall()
        return {int(r["position_id"]) for r in rows if r["position_id"] is not None}
    finally:
        conn.close()


def has_position_premium(position_id: int) -> bool:
    conn = _get_conn()
    try:
        if not _has_ledger_table(conn):
            return False
        row = conn.execute(
            "SELECT 1 FROM ledger WHERE type = ? AND position_id = ? LIMIT 1",
            (TransactionType.PREMIUM.value, int(position_id)),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def update_transaction(
    tx_id: int,
    *,
    date: Optional[str] = None,
    type: Optional[TransactionType] = None,
    amount: Optional[float] = None,
    description: Optional[str] = None,
    is_simulated: Optional[bool] = None,
    reason: str = "",
    actor: str | None = None,
) -> None:
    """Corrige uma movimentação manual, preservando a versão anterior."""
    normalized_reason = (reason or "").strip()
    if not normalized_reason:
        raise ValueError("Informe o motivo da correção da movimentação.")
    fields = []
    params: list[object] = []
    if date is not None:
        fields.append("date = ?")
        params.append(date)
    if type is not None:
        if isinstance(type, TransactionType):
            type_val = type.value
        else:
            type_val = str(type)
        fields.append("type = ?")
        params.append(type_val)
    if amount is not None:
        fields.append("amount = ?")
        params.append(float(amount))
    if description is not None:
        fields.append("description = ?")
        params.append(description)
    if is_simulated is not None:
        fields.append("is_simulated = ?")
        params.append(1 if is_simulated else 0)
    if not fields:
        return

    params.append(int(tx_id))
    conn = _get_conn(ensure_schema=True)
    try:
        existing = conn.execute(
            "SELECT * FROM ledger WHERE id = ? FOR UPDATE",
            (int(tx_id),),
        ).fetchone()
        if not existing:
            raise ValueError(f"Transação {tx_id} não encontrada.")
        if existing["position_id"] is not None:
            raise ValueError(
                "Movimentação vinculada a uma posição não pode ser corrigida isoladamente. "
                "Use a correção da estratégia."
            )
        if existing.get("reversal_of_id") is not None:
            raise ValueError("Um estorno não pode ser corrigido por esta tela.")
        reversal = conn.execute(
            "SELECT id FROM ledger WHERE reversal_of_id = ? LIMIT 1",
            (int(tx_id),),
        ).fetchone()
        if reversal:
            raise ValueError(
                "Movimentação já estornada não pode ser corrigida por esta tela."
            )
        set_change_context(conn, actor=actor, reason=normalized_reason)
        cur = conn.execute(
            f"UPDATE ledger SET {', '.join(fields)} WHERE id = ?",
            params,
        )
        conn.commit()
        if cur.rowcount == 0:
            raise ValueError(f"Transação {tx_id} não encontrada.")
    finally:
        conn.close()


def delete_transaction(
    tx_id: int,
    *,
    reason: str,
    actor: str | None = None,
    reversal_date: str,
    conn: Optional[Any] = None,
) -> int:
    """Estorna uma movimentação manual sem apagar o lançamento original."""

    normalized_reason = (reason or "").strip()
    if not normalized_reason:
        raise ValueError("Informe o motivo para anular a movimentação.")
    try:
        normalized_date = dt.date.fromisoformat(str(reversal_date or "").strip()).isoformat()
    except ValueError as exc:
        raise ValueError("Informe a data do estorno no formato YYYY-MM-DD.") from exc

    db, owns_conn = _resolve_conn(conn, ensure_schema=True)
    try:
        original = db.execute(
            "SELECT * FROM ledger WHERE id = ? FOR UPDATE",
            (int(tx_id),),
        ).fetchone()
        if not original:
            raise ValueError(f"Movimentação {tx_id} não encontrada.")
        if original["position_id"] is not None:
            raise ValueError(
                "Movimentação vinculada a uma posição não pode ser anulada isoladamente. "
                "Use a correção da estratégia para preservar caixa, estoque e resultado."
            )
        if original.get("reversal_of_id") is not None:
            raise ValueError("Um estorno não pode ser anulado novamente por esta tela.")
        existing_reversal = db.execute(
            "SELECT id FROM ledger WHERE reversal_of_id = ? LIMIT 1",
            (int(tx_id),),
        ).fetchone()
        if existing_reversal:
            raise ValueError(
                f"A movimentação {tx_id} já possui o estorno #{_first_col(existing_reversal)}."
            )
        set_change_context(db, actor=actor, reason=normalized_reason)
        original_type = TransactionType(str(original["type"]))
        reversal_id = add_transaction(
            date=normalized_date,
            type=original_type,
            amount=-float(original["amount"]),
            description=(
                f"Estorno da movimentação #{int(tx_id)}: {normalized_reason}"
            ),
            is_simulated=bool(original.get("is_simulated") or 0),
            reversal_of_id=int(tx_id),
            conn=db,
        )
        if owns_conn:
            db.commit()
        return reversal_id
    finally:
        if owns_conn:
            db.close()

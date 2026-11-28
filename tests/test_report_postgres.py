import psycopg
import pytest
from psycopg import sql
from psycopg.rows import dict_row

from opcoes.db_health import resolve_postgres_target
from opcoes.report import (
    _ReportConnection,
    _fetch_opportunities,
    _fetch_recurring_opportunities,
)
from opcoes.scraper.storage import CSV_FIELDS


@pytest.mark.requires_postgres
def test_ranking_queries_handle_missing_snapshot_numbers():
    target, _ = resolve_postgres_target()
    with psycopg.connect(target.dsn) as db:
        columns = sql.SQL(", ").join(
            sql.SQL("{} text").format(sql.Identifier(field)) for field in CSV_FIELDS
        )
        db.execute(
            sql.SQL("CREATE TEMP TABLE option_snapshots (snapshot_date text, {})").format(columns)
        )
        with db.cursor() as cursor:
            cursor.executemany(
                '''INSERT INTO option_snapshots
                   (snapshot_date, ticker, score_total, "%%_Alta_p_2x", trend_flag,
                    distorcao_flag, distorcao_preco_pct)
                   VALUES ('2026-11-26', %s, %s, %s, '1', %s, %s)''',
                [
                    ("VALID", "6,00", "10,0", "1", "49,50"),
                    ("MISSING_TARGET", "6,00", "", "", ""),
                    ("MISSING_SCORE", "", "9,0", "", ""),
                    ("MISSING_DISTORTION", "6,00", "8,0", "1", ""),
                    ("HIGH_DISTORTION", "6,00", "7,0", "1", "50,50"),
                ],
            )
        report = _ReportConnection(backend="postgres", conn=db, pg_row_factory=dict_row)

        opportunities = _fetch_opportunities(report, "2026-11-26", 3, 10)
        recurring, _, _ = _fetch_recurring_opportunities(report, "2026-11-26", 3, 30, 10)

        assert [row["ticker"] for row in opportunities] == ["VALID", "MISSING_TARGET"]
        assert opportunities[1]["%_Alta_p_2x"] is None
        assert {row["ticker"] for row in recurring} == {
            "VALID",
            "MISSING_TARGET",
            "MISSING_DISTORTION",
            "HIGH_DISTORTION",
        }

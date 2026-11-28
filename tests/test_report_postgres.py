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
            sql.SQL(
                "CREATE TEMP TABLE option_snapshots (snapshot_date text, {}, "
                "PRIMARY KEY (snapshot_date, ticker))"
            ).format(columns)
        )
        with db.cursor() as cursor:
            cursor.executemany(
                '''INSERT INTO option_snapshots
                   (snapshot_date, ticker, score_total, "%%_Alta_p_2x", trend_flag,
                    distorcao_flag, distorcao_preco_pct)
                   VALUES (%s, %s, %s, %s, '1', %s, %s)''',
                [
                    ("2026-11-24", "VALID", "9,00", "20,0", "1", "49,50"),
                    ("2026-11-24", "HISTORICAL", "6,00", "9,0", "", ""),
                    ("2026-11-25", "MISSING_SCORE", "", "9,0", "", ""),
                    ("2026-11-26", "VALID", "6,00", "10,0", "1", "49,50"),
                    ("2026-11-26", "MISSING_TARGET", "6,00", "", "", ""),
                    ("2026-11-26", "MISSING_DISTORTION", "6,00", "8,0", "1", ""),
                    ("2026-11-26", "HIGH_DISTORTION", "6,00", "7,0", "1", "50,50"),
                    ("2026-11-26", "HISTORICAL", "7,00", "9,0", "1", "50,50"),
                ],
            )
        report = _ReportConnection(backend="postgres", conn=db, pg_row_factory=dict_row)

        opportunities = _fetch_opportunities(report, "2026-11-26", 3, 10)
        recurring, _, snapshot_days = _fetch_recurring_opportunities(report, "2026-11-26", 3, 30, 10)
        top_recurring, _, _ = _fetch_recurring_opportunities(report, "2026-11-26", 3, 30, 1)

        assert [row["ticker"] for row in opportunities] == ["VALID", "MISSING_TARGET"]
        assert opportunities[1]["%_Alta_p_2x"] is None
        assert snapshot_days == 3
        assert [row["ticker"] for row in recurring[:2]] == ["HISTORICAL", "VALID"]
        assert recurring[1]["hits"] == 2
        assert recurring[1]["score_total"] == 6.0
        assert recurring[1]["%_Alta_p_2x"] == 10.0
        assert top_recurring == recurring[:1]
        assert {row["ticker"] for row in recurring} == {
            "HISTORICAL",
            "VALID",
            "MISSING_TARGET",
            "MISSING_DISTORTION",
            "HIGH_DISTORTION",
        }

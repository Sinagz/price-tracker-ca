"""SQLite persistence layer."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Generator, Optional

DB_PATH = Path(__file__).parent.parent / "data" / "prices.db"


@contextmanager
def _conn() -> Generator[sqlite3.Connection, None, None]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    with _conn() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS price_logs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT    NOT NULL,
                site         TEXT    NOT NULL,
                price        REAL    NOT NULL,
                url          TEXT    NOT NULL,
                date         TEXT    NOT NULL
            )
        """)
        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_product_date
            ON price_logs (product_name, date)
        """)


def log_price(product_name: str, site: str, price: float, url: str) -> None:
    today = date.today().isoformat()
    with _conn() as con:
        con.execute(
            "INSERT INTO price_logs (product_name, site, price, url, date) "
            "VALUES (?, ?, ?, ?, ?)",
            (product_name, site, price, url, today),
        )


def get_previous_day_lowest(product_name: str) -> Optional[float]:
    """Minimum price recorded on the most recent day before today."""
    today = date.today().isoformat()
    with _conn() as con:
        row = con.execute(
            """
            SELECT MIN(price) AS min_price
            FROM   price_logs
            WHERE  product_name = ?
              AND  date = (
                       SELECT MAX(date)
                       FROM   price_logs
                       WHERE  product_name = ? AND date < ?
                   )
            """,
            (product_name, product_name, today),
        ).fetchone()
    return float(row["min_price"]) if row and row["min_price"] is not None else None


def get_price_history(product_name: str, limit: int = 30) -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            """
            SELECT date, site, MIN(price) AS price, url
            FROM   price_logs
            WHERE  product_name = ?
            GROUP  BY date, site
            ORDER  BY date DESC
            LIMIT  ?
            """,
            (product_name, limit),
        ).fetchall()
    return [dict(r) for r in rows]

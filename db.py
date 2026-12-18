from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row

from config import DATABASE_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS prices (
    id          SERIAL PRIMARY KEY,
    code        TEXT NOT NULL,
    name        TEXT NOT NULL,
    price       NUMERIC(14, 4) NOT NULL,
    change      NUMERIC(14, 4),
    change_pct  NUMERIC(8, 4),
    currency    TEXT,
    unit        TEXT,
    source_url  TEXT,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_prices_code_time ON prices (code, fetched_at DESC);
"""


def get_conn():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set. Check your .env file.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    with get_conn() as conn:
        conn.execute(SCHEMA)


def save_price(row):
    sql = """
        INSERT INTO prices (code, name, price, change, change_pct, currency, unit, source_url)
        VALUES (%(code)s, %(name)s, %(price)s, %(change)s, %(change_pct)s,
                %(currency)s, %(unit)s, %(source_url)s)
    """
    with get_conn() as conn:
        conn.execute(sql, row)


def latest_prices():
    sql = """
        SELECT DISTINCT ON (code)
               code, name, price, change, change_pct, currency, unit, source_url, fetched_at
        FROM prices
        ORDER BY code, fetched_at DESC
    """
    with get_conn() as conn:
        return conn.execute(sql).fetchall()


def price_history(days=None):
    sql = """
        SELECT name, price, change, change_pct, currency, unit, fetched_at
        FROM prices
        WHERE fetched_at >= %s
        ORDER BY fetched_at DESC, name
    """
    since = datetime(2000, 1, 1, tzinfo=timezone.utc)
    if days:
        since = datetime.now(timezone.utc) - timedelta(days=days)
    with get_conn() as conn:
        return conn.execute(sql, (since,)).fetchall()

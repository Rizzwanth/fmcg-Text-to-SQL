"""
src/db.py
=========
Thin Postgres/Supabase connection layer.

Responsibilities:
  - Open a connection using the DATABASE_URL from the environment.
  - Expose the canonical schema description used to ground the LLM's prompt.
  - Execute SQL with a hard safety gate: only SELECT / WITH (read-only)
    statements are allowed to run. Anything else is rejected before it
    reaches Postgres.

This module deliberately knows nothing about LangChain or LLMs — it is the
boring, deterministic layer the rest of the system leans on for correctness.
"""

from __future__ import annotations

import os
import re
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

_ENGINE: Engine | None = None

# Statements we will never execute, regardless of who/what generated the SQL.
_FORBIDDEN_PATTERN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create)\b",
    re.IGNORECASE,
)


class UnsafeSQLError(Exception):
    """Raised when generated SQL is anything other than a read-only query."""


def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            raise RuntimeError(
                "DATABASE_URL is not set. Copy .env.example to .env and fill "
                "in your Supabase connection string."
            )
        _ENGINE = create_engine(database_url, pool_pre_ping=True)
    return _ENGINE


def assert_read_only(sql: str) -> None:
    """Raise UnsafeSQLError if the SQL contains anything beyond a read query."""
    stripped = sql.strip().rstrip(";")
    if not re.match(r"^\s*(select|with)\b", stripped, re.IGNORECASE):
        raise UnsafeSQLError(
            "Generated query does not start with SELECT/WITH — rejected."
        )
    if _FORBIDDEN_PATTERN.search(stripped):
        raise UnsafeSQLError(
            "Generated query contains a write/DDL keyword — rejected."
        )
    if ";" in stripped:
        raise UnsafeSQLError(
            "Generated query contains multiple statements — rejected."
        )


def run_query(sql: str) -> pd.DataFrame:
    """Validate, then execute a read-only SQL query. Returns a DataFrame."""
    assert_read_only(sql)
    engine = get_engine()
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


# ---------------------------------------------------------------------------
# Schema context injected into the LLM prompt. Kept here (not auto-introspected)
# so the agent always sees the same, deliberately-curated description —
# including the join warning that the assessment's bug report flagged.
# ---------------------------------------------------------------------------
SCHEMA_DESCRIPTION = """
TABLE product_master (one row per beverage SKU)
  product_id      text PRIMARY KEY      e.g. 'BEV-001'
  product_name    text                  e.g. 'ZenithCo Lemon Soda 500ml'
  brand           text
  category        text                  Carbonated | Juice | Water | Energy | Dairy
  sub_category    text
  pack_size_ml    integer
  unit_price      numeric

TABLE store_master (one row per retail location)
  store_id        text PRIMARY KEY      e.g. 'STR-001'
  store_name      text
  region          text                  North | South | East | West
  city            text
  store_format    text                  Supermarket | Hypermarket | Convenience | Wholesale

TABLE sales_promotions (one row per product/store/week)
  week_start_date  date
  product_id       text REFERENCES product_master
  store_id         text REFERENCES store_master
  region           text
  units_sold       integer
  revenue          numeric
  promotion_flag   boolean
  promotion_type   text       Price Cut | BOGO | Display Feature | Bundle | NULL
  discount_pct     numeric    0 when no promotion is active
  PRIMARY KEY (week_start_date, product_id, store_id)

TABLE inventory (one row per product/store/week — SAME key as sales_promotions)
  week_start_date  date
  product_id       text REFERENCES product_master
  store_id         text REFERENCES store_master
  opening_stock    integer
  units_received   integer
  units_sold       integer    identical to sales_promotions.units_sold for this key
  closing_stock    integer    = opening_stock + units_received - units_sold
  stockout_flag    boolean    true if closing_stock reached 0
  PRIMARY KEY (week_start_date, product_id, store_id)

CRITICAL JOIN RULE:
  sales_promotions and inventory share the same primary key, but a naive
  INNER JOIN between them can silently drop rows that matter most — e.g. a
  fully stocked-out product. When a question spans both tables (e.g.
  "did the promotion cause a stockout?"), use a LEFT JOIN anchored on the
  table the question is actually about, and never assume row counts match
  after a join without checking.
"""

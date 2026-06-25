"""Tests for src/validator.py — specifically the join-risk check that
directly encodes the "silent hallucination" bug from the assessment
writeup: an INNER JOIN between sales_promotions and inventory silently
drops fully stocked-out rows.
"""

import pandas as pd

from src.validator import (
    check_join_risk,
    check_negative_values,
    check_empty_result,
    validate,
)


def test_flags_inner_join_between_sales_and_inventory():
    sql = """
        SELECT s.product_id, s.units_sold, i.closing_stock
        FROM sales_promotions s
        JOIN inventory i
          ON s.product_id = i.product_id AND s.store_id = i.store_id
    """
    warnings = check_join_risk(sql)
    assert any("LEFT JOIN" in w for w in warnings)


def test_does_not_flag_explicit_left_join():
    sql = """
        SELECT s.product_id, s.units_sold, i.closing_stock
        FROM sales_promotions s
        LEFT JOIN inventory i
          ON s.product_id = i.product_id AND s.store_id = i.store_id
    """
    warnings = check_join_risk(sql)
    assert warnings == []


def test_does_not_flag_single_table_query():
    sql = "SELECT * FROM sales_promotions WHERE promotion_flag = true"
    assert check_join_risk(sql) == []


def test_flags_negative_closing_stock():
    df = pd.DataFrame({"closing_stock": [10, -5, 3]})
    errors = check_negative_values(df)
    assert any("closing_stock" in e for e in errors)


def test_flags_empty_result():
    df = pd.DataFrame()
    warnings = check_empty_result(df)
    assert len(warnings) == 1


def test_validate_end_to_end_clean_query():
    sql = "SELECT region, SUM(units_sold) AS total FROM sales_promotions GROUP BY region"
    df = pd.DataFrame({"region": ["North", "South"], "total": [100, 200]})
    result = validate(sql, df)
    assert result.ok
    assert result.errors == []


def test_validate_end_to_end_risky_join_still_executes_but_warns():
    sql = "SELECT * FROM sales_promotions s JOIN inventory i ON s.product_id = i.product_id"
    df = pd.DataFrame({"product_id": ["BEV-001"], "closing_stock": [50]})
    result = validate(sql, df)
    assert result.ok  # a warning, not a hard error — it still returns data
    assert len(result.warnings) > 0

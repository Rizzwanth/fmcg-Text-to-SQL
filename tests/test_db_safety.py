"""Tests for src/db.py's read-only SQL safety gate.

These run with no database connection and no API keys — they exercise
pure string-validation logic only.
"""

import pytest

from src.db import assert_read_only, UnsafeSQLError


def test_allows_simple_select():
    assert_read_only("SELECT * FROM product_master")


def test_allows_with_cte():
    assert_read_only("WITH x AS (SELECT 1) SELECT * FROM x")


def test_rejects_insert():
    with pytest.raises(UnsafeSQLError):
        assert_read_only("INSERT INTO product_master VALUES (1)")


def test_rejects_drop():
    with pytest.raises(UnsafeSQLError):
        assert_read_only("DROP TABLE inventory")


def test_rejects_update_disguised_in_cte():
    with pytest.raises(UnsafeSQLError):
        assert_read_only("WITH x AS (UPDATE inventory SET closing_stock = 0) SELECT * FROM x")


def test_rejects_multiple_statements():
    with pytest.raises(UnsafeSQLError):
        assert_read_only("SELECT 1; SELECT 2;")


def test_rejects_non_select_start():
    with pytest.raises(UnsafeSQLError):
        assert_read_only("EXPLAIN SELECT * FROM product_master")

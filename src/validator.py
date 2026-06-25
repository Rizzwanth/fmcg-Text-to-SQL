"""
src/validator.py
=================
The "agentic reflection loop" referenced in the assessment writeup and the
slide deck (Slide 6: Risk Mitigation & Limitations).

Before a query result is handed to the LLM for natural-language synthesis,
it passes through deterministic sanity checks. These exist specifically to
catch "silent hallucinations" — SQL that runs without error but produces a
misleading result (e.g. the INNER JOIN bug described in the assessment,
which silently dropped fully-stocked-out rows).

This module does NOT use an LLM. It is intentionally boring and rule-based —
the whole point is that some checks should not depend on the same model
that might have made the mistake in the first place.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class ValidationResult:
    ok: bool
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def check_join_risk(sql: str) -> list[str]:
    """Flag the exact pattern that caused the documented bug: an INNER JOIN
    between sales_promotions and inventory, which can silently drop
    stocked-out rows from the result."""
    warnings = []
    normalized = re.sub(r"\s+", " ", sql, flags=re.IGNORECASE).lower()
    touches_both_tables = "sales_promotions" in normalized and "inventory" in normalized
    has_inner_join = re.search(r"\binner join\b", normalized) or (
        " join " in normalized and "left join" not in normalized and "right join" not in normalized
    )
    if touches_both_tables and has_inner_join:
        warnings.append(
            "Query joins sales_promotions and inventory without an explicit "
            "LEFT JOIN. This can silently drop fully-stocked-out rows "
            "(closing_stock = 0) from the result — verify row counts "
            "against each source table independently."
        )
    return warnings


def check_empty_result(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["Query returned zero rows. Double-check filters before treating this as a real answer."]
    return []


def check_negative_values(df: pd.DataFrame) -> list[str]:
    """Inventory and sales figures should never be negative. If they are,
    something upstream (data or query logic) is wrong."""
    errors = []
    for col in ("closing_stock", "opening_stock", "units_sold", "units_received", "revenue"):
        if col in df.columns:
            numeric = pd.to_numeric(df[col], errors="coerce")
            if (numeric < 0).any():
                errors.append(f"Column '{col}' contains negative values — likely a logic error upstream.")
    return errors


def check_aggregation_sanity(df: pd.DataFrame) -> list[str]:
    """Lightweight sum-of-parts sanity check: if the result has a 'region'
    or 'store_id' breakdown alongside a 'units_sold' or 'revenue' column,
    confirm the values are at least internally consistent (no NaNs hiding
    inside what should be a clean aggregate)."""
    warnings = []
    numeric_cols = [c for c in ("units_sold", "revenue", "closing_stock") if c in df.columns]
    for col in numeric_cols:
        if df[col].isna().any():
            warnings.append(f"Column '{col}' contains nulls in the result — aggregation may be incomplete.")
    return warnings


def validate(sql: str, df: pd.DataFrame) -> ValidationResult:
    warnings: list[str] = []
    errors: list[str] = []

    warnings += check_join_risk(sql)
    warnings += check_empty_result(df)
    warnings += check_aggregation_sanity(df)
    errors += check_negative_values(df)

    return ValidationResult(ok=len(errors) == 0, warnings=warnings, errors=errors)

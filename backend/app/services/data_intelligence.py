<<<<<<< HEAD
"""
Advanced dataset intelligence for The Sweep.

Provides:
- data quality score
- PII risk signals
- outlier signals
- high-cardinality detection
- constant-column detection
- schema intelligence
"""

from __future__ import annotations

import hashlib
import re
import warnings

import numpy as np
import pandas as pd


_DATE_SAMPLE_SIZE = 256
_DATE_SHAPE_RE = re.compile(r"\d.*[-/:T]|[-/:T].*\d", re.IGNORECASE)
_FORMULA_RE = re.compile(r"^\s*[=+\-@]")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_PII_COMPILED = [
    (pii_type, re.compile(pattern), "high" if pii_type in {"aadhaar_like", "pan_like"} else "medium")
    for pii_type, pattern in {
        "email": r"email|e-mail|mail",
        "phone": r"phone|mobile|telephone|contact",
        "aadhaar_like": r"aadhaar|aadhar|uid",
        "pan_like": r"\bpan\b",
        "address": r"address|addr|street|locality",
        "person_name": r"full.?name|person.?name|employee.?name|student.?name",
        "date_of_birth": r"dob|date.?of.?birth|birth.?date",
    }.items()
]


def _json_number(value):
    if value is None:
        return None
    try:
        value = float(value)
        return value if np.isfinite(value) else None
    except Exception:
        return None


def _column_type(series: pd.Series, name: str, known_dates: set[str] | None = None) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    # Reuse already-detected date columns from profile() instead of re-parsing.
    if known_dates is not None:
        return "datetime_candidate" if name in known_dates else "categorical/text"

    sample = series.dropna().astype(str).head(_DATE_SAMPLE_SIZE)
    if sample.empty:
        return "categorical/text"
    # Fast shape gate avoids running dateutil across arbitrary text columns.
    if float(sample.head(100).str.contains(_DATE_SHAPE_RE, na=False).mean()) < 0.8:
        return "categorical/text"

    unique_sample = pd.unique(sample)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        converted = pd.to_datetime(unique_sample, errors="coerce", format="mixed")
    valid_set = {val for val, ok in zip(unique_sample, pd.notna(converted)) if ok}
    if valid_set and float(sample.isin(valid_set).mean()) >= 0.90:
        return "datetime_candidate"
    return "categorical/text"


def _detect_pii(columns) -> list[dict]:
    results = []
    for column in columns:
        normalized = _NON_ALNUM_RE.sub(" ", str(column).lower())
        for pii_type, pattern, risk in _PII_COMPILED:
            if pattern.search(normalized):
                results.append(
                    {
                        "column": str(column),
                        "type": pii_type,
                        "risk": risk,
                    }
                )
                break
    return results


def _numeric_outliers(frame: pd.DataFrame) -> list[dict]:
    results = []
    for column in frame.select_dtypes(include=["number"]).columns:
        series = frame[column]
        if pd.api.types.is_bool_dtype(series):
            continue
        arr = series.to_numpy(dtype=np.float64, na_value=np.nan)
        valid = arr[np.isfinite(arr)]
        if valid.size < 8:
            continue

        # Single percentile call computes both Q1 and Q3 in one pass.
        q1, q3 = np.percentile(valid, [25, 75])
        iqr = q3 - q1
        if iqr == 0:
            continue

        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        count = int(((valid < lower) | (valid > upper)).sum())
        if count:
            results.append(
                {
                    "column": str(column),
                    "outlier_count": count,
                    "outlier_percent": round(count / valid.size * 100, 2),
                    "method": "IQR",
                    "lower_bound": _json_number(lower),
                    "upper_bound": _json_number(upper),
                }
            )
    return results


def _schema_quality(
    frame: pd.DataFrame,
    analysis: dict | None = None,
) -> list[dict]:
    result = []
    total = len(frame)
    missing_map = analysis.get("missing_values") if analysis else None
    unique_map = analysis.get("unique_values") if analysis else None
    known_dates = (
        set(analysis.get("potential_date_columns", []))
        if analysis is not None
        else None
    )

    for column in frame.columns:
        name = str(column)
        series = frame[column]
        missing = (
            int(missing_map[name])
            if missing_map is not None and name in missing_map
            else int(series.isna().sum())
        )
        missing_percent = round(missing / total * 100, 2) if total else 0
        unique = (
            int(unique_map[name])
            if unique_map is not None and name in unique_map
            else int(series.nunique(dropna=True))
        )

        result.append(
            {
                "column": name,
                "dtype": str(series.dtype),
                "semantic_type": _column_type(series, name, known_dates),
                "missing": missing,
                "missing_percent": missing_percent,
                "unique": unique,
                "unique_percent": round(unique / total * 100, 2) if total else 0,
                "constant": unique <= 1,
                "high_cardinality": total > 0 and unique / total >= 0.95,
            }
        )
    return result


def build_data_intelligence(
    frame: pd.DataFrame,
    filename: str | None = None,
    analysis: dict | None = None,
) -> dict:
    rows = len(frame)
    columns = len(frame.columns)
    total_cells = rows * columns

    if analysis is not None and "missing_values" in analysis:
        missing_cells = int(sum(analysis["missing_values"].values()))
    else:
        missing_cells = int(frame.isna().sum().sum())

    completeness = (
        100 if total_cells == 0 else round((1 - missing_cells / total_cells) * 100, 2)
    )

    if analysis is not None and "duplicate_rows" in analysis:
        duplicate_rows = int(analysis["duplicate_rows"])
    else:
        duplicate_rows = int(frame.duplicated().sum()) if rows > 1 else 0

    duplicate_percent = round(duplicate_rows / rows * 100, 2) if rows else 0
    duplicate_score = max(0, 100 - duplicate_percent)

    schema = _schema_quality(frame, analysis=analysis)
    constant_columns = [item["column"] for item in schema if item["constant"]]
    high_cardinality_columns = [item["column"] for item in schema if item["high_cardinality"]]
    pii_findings = _detect_pii(frame.columns)
    outliers = _numeric_outliers(frame)

    validity_score = 100
    formula_like = 0
    for column in frame.select_dtypes(include=["object", "string"]).columns:
        values = frame[column].astype("string")
        formula_like += int(values.str.match(_FORMULA_RE, na=False).sum())

    if formula_like:
        validity_score -= min(30, formula_like / max(rows, 1) * 100)

    quality_score = round(
        (
            completeness * 0.40
            + duplicate_score * 0.20
            + validity_score * 0.20
            + max(0, 100 - len(constant_columns) * 5) * 0.10
            + max(0, 100 - len(outliers) * 5) * 0.10
        ),
        2,
    )

    schema_signature = "|".join(f"{item['column']}:{item['dtype']}" for item in schema)
    fingerprint_source = f"{rows}|{columns}|{schema_signature}"
    fingerprint = hashlib.sha256(fingerprint_source.encode("utf-8")).hexdigest()

    return {
        "quality_score": quality_score,
        "quality_grade": (
            "Excellent"
            if quality_score >= 90
            else "Good"
            if quality_score >= 75
            else "Needs attention"
            if quality_score >= 60
            else "Poor"
        ),
        "completeness_score": completeness,
        "duplicate_score": round(duplicate_score, 2),
        "validity_score": round(validity_score, 2),
        "rows": rows,
        "columns": columns,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "duplicate_percent": duplicate_percent,
        "schema": schema,
        "constant_columns": constant_columns,
        "high_cardinality_columns": high_cardinality_columns,
        "pii_findings": pii_findings,
        "outliers": outliers,
        "formula_like_cells": formula_like,
        "dataset_fingerprint": fingerprint,
    }
=======
"""
Advanced dataset intelligence for The Sweep.

Provides:
- data quality score
- PII risk signals
- outlier signals
- high-cardinality detection
- constant-column detection
- schema intelligence
"""

from __future__ import annotations

import hashlib
import re

import numpy as np
import pandas as pd


PII_PATTERNS = {
    "email": r"email|e-mail|mail",
    "phone": r"phone|mobile|telephone|contact",
    "aadhaar_like": r"aadhaar|aadhar|uid",
    "pan_like": r"\bpan\b",
    "address": r"address|addr|street|locality",
    "person_name": r"full.?name|person.?name|employee.?name|student.?name",
    "date_of_birth": r"dob|date.?of.?birth|birth.?date",
}


def _json_number(value):
    if value is None:
        return None

    try:
        value = float(value)

        if not np.isfinite(value):
            return None

        return value

    except Exception:
        return None


def _column_type(series: pd.Series) -> str:

    if pd.api.types.is_bool_dtype(series):
        return "boolean"

    if pd.api.types.is_numeric_dtype(series):
        return "numeric"

    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna()

    if len(non_null) > 0:

        converted = pd.to_datetime(
            non_null,
            errors="coerce",
            format="mixed",
        )

        if converted.notna().mean() >= 0.90:
            return "datetime_candidate"

    return "categorical/text"


def _detect_pii(columns) -> list[dict]:

    results = []

    for column in columns:

        normalized = re.sub(
            r"[^a-z0-9]+",
            " ",
            str(column).lower(),
        )

        for pii_type, pattern in PII_PATTERNS.items():

            if re.search(pattern, normalized):

                results.append(
                    {
                        "column": str(column),
                        "type": pii_type,
                        "risk": (
                            "high"
                            if pii_type
                            in {
                                "aadhaar_like",
                                "pan_like",
                            }
                            else "medium"
                        ),
                    }
                )

                break

    return results


def _numeric_outliers(frame: pd.DataFrame) -> list[dict]:

    results = []

    for column in frame.select_dtypes(
        include=["number"]
    ).columns:

        series = pd.to_numeric(
            frame[column],
            errors="coerce",
        ).dropna()

        if len(series) < 8:
            continue

        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)

        iqr = q3 - q1

        if iqr == 0:
            continue

        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr

        count = int(
            ((series < lower) | (series > upper)).sum()
        )

        if count:

            results.append(
                {
                    "column": str(column),
                    "outlier_count": count,
                    "outlier_percent": round(
                        count / len(series) * 100,
                        2,
                    ),
                    "method": "IQR",
                    "lower_bound": _json_number(lower),
                    "upper_bound": _json_number(upper),
                }
            )

    return results


def _schema_quality(frame: pd.DataFrame) -> list[dict]:

    result = []

    for column in frame.columns:

        series = frame[column]

        missing = int(series.isna().sum())
        total = len(series)

        missing_percent = (
            round(missing / total * 100, 2)
            if total
            else 0
        )

        unique = int(series.nunique(dropna=True))

        result.append(
            {
                "column": str(column),
                "dtype": str(series.dtype),
                "semantic_type": _column_type(series),
                "missing": missing,
                "missing_percent": missing_percent,
                "unique": unique,
                "unique_percent": (
                    round(unique / total * 100, 2)
                    if total
                    else 0
                ),
                "constant": unique <= 1,
                "high_cardinality": (
                    total > 0
                    and unique / total >= 0.95
                ),
            }
        )

    return result


def build_data_intelligence(
    frame: pd.DataFrame,
    filename: str | None = None,
) -> dict:

    rows = len(frame)
    columns = len(frame.columns)

    total_cells = rows * columns

    missing_cells = int(frame.isna().sum().sum())

    completeness = (
        100
        if total_cells == 0
        else round(
            (1 - missing_cells / total_cells) * 100,
            2,
        )
    )

    duplicate_rows = int(
        frame.duplicated().sum()
    )

    duplicate_percent = (
        round(
            duplicate_rows / rows * 100,
            2,
        )
        if rows
        else 0
    )

    duplicate_score = max(
        0,
        100 - duplicate_percent,
    )

    schema = _schema_quality(frame)

    constant_columns = [
        item["column"]
        for item in schema
        if item["constant"]
    ]

    high_cardinality_columns = [
        item["column"]
        for item in schema
        if item["high_cardinality"]
    ]

    pii_findings = _detect_pii(frame.columns)

    outliers = _numeric_outliers(frame)

    validity_score = 100

    formula_like = 0

    for column in frame.select_dtypes(
        include=["object", "string"]
    ).columns:

        values = frame[column].astype("string")

        formula_like += int(
            values.str.match(
                r"^\s*[=+\-@]",
                na=False,
            ).sum()
        )

    if formula_like:
        validity_score -= min(
            30,
            formula_like / max(rows, 1) * 100,
        )

    quality_score = round(
        (
            completeness * 0.40
            + duplicate_score * 0.20
            + validity_score * 0.20
            + max(
                0,
                100 - len(constant_columns) * 5,
            )
            * 0.10
            + max(
                0,
                100 - len(outliers) * 5,
            )
            * 0.10
        ),
        2,
    )

    # -----------------------------------------------------
    # Reproducible dataset fingerprint
    # -----------------------------------------------------

    schema_signature = "|".join(
        f"{item['column']}:{item['dtype']}"
        for item in schema
    )

    fingerprint_source = (
        f"{rows}|{columns}|{schema_signature}"
    )

    fingerprint = hashlib.sha256(
        fingerprint_source.encode("utf-8")
    ).hexdigest()

    return {
        "quality_score": quality_score,
        "quality_grade": (
            "Excellent"
            if quality_score >= 90
            else "Good"
            if quality_score >= 75
            else "Needs attention"
            if quality_score >= 60
            else "Poor"
        ),
        "completeness_score": completeness,
        "duplicate_score": round(
            duplicate_score,
            2,
        ),
        "validity_score": round(
            validity_score,
            2,
        ),
        "rows": rows,
        "columns": columns,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "duplicate_percent": duplicate_percent,
        "schema": schema,
        "constant_columns": constant_columns,
        "high_cardinality_columns": high_cardinality_columns,
        "pii_findings": pii_findings,
        "outliers": outliers,
        "formula_like_cells": formula_like,
        "dataset_fingerprint": fingerprint,
    }
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

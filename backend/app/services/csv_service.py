<<<<<<< HEAD
"""Fast single-pass CSV reading and profiling for The Sweep."""

from __future__ import annotations

import re
import warnings

import numpy as np
import pandas as pd


_DATE_SAMPLE_SIZE = 512
_BOOL_SAMPLE_SIZE = 256
_BOOL_TOKENS = frozenset({"true", "false", "yes", "no", "0", "1"})
_DATE_NAME_TOKENS = ("date", "time", "timestamp")
_ID_HINT_TOKENS = (
    "_id",
    "id_",
    "identifier",
    "postal",
    "zip",
    "postcode",
    "phone",
    "account_number",
)
_LEAKAGE_HINT_TOKENS = ("target", "outcome", "result", "label", "future", "next_day")
_DATE_SHAPE_RE = re.compile(r"\d.*[-/:T]|[-/:T].*\d", re.IGNORECASE)
=======
import pandas as pd
import numpy as np
import re
>>>>>>> b4abb6a86acae37450323819053de10423ea1772


def read_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path, dtype_backend="numpy_nullable", keep_default_na=True)


def profile(df: pd.DataFrame) -> dict:
<<<<<<< HEAD
    row_count, col_count = int(df.shape[0]), int(df.shape[1])
    numeric: dict[str, dict] = {}
    dates: list[str] = []
    booleans: list[str] = []
    empty_columns: list[str] = []
    missing_counts: dict[str, int] = {}
    unique_counts: dict[str, int] = {}
=======
    numeric: dict = {}
    dates: list[str] = []
    booleans: list[str] = []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            raw_values = pd.to_numeric(series, errors="coerce")
            non_finite_count = int(np.isinf(raw_values.to_numpy(dtype=float, na_value=np.nan)).sum())
            values = raw_values.replace([np.inf, -np.inf], pd.NA)
            valid_values = values.dropna()
            numeric[str(col)] = {"count": int(values.count()), "missing_count": int(series.isna().sum()), "non_finite_count": non_finite_count,
                                 "min": _scalar(valid_values.min()) if not valid_values.empty else None,
                                 "max": _scalar(valid_values.max()) if not valid_values.empty else None,
                                 "mean": _scalar(valid_values.mean()) if not valid_values.empty else None,
                                 "median": _scalar(valid_values.median()) if not valid_values.empty else None,
                                 "std": _scalar(valid_values.std()) if not valid_values.empty else None}
        if series.dropna().astype(str).str.lower().isin(["true", "false", "yes", "no", "0", "1"]).all() and series.notna().any():
            booleans.append(str(col))
        if not pd.api.types.is_numeric_dtype(series) and series.notna().any() and _date_parse_candidate(series):
            parsed = pd.to_datetime(series.dropna().astype(str), errors="coerce")
            if len(parsed) and parsed.notna().mean() >= 0.8:
                dates.append(str(col))
    empty_columns = [str(c) for c in df.columns if df[c].isna().all() or df[c].astype(str).str.strip().eq("").all()]
    empty_rows = df.isna().all(axis=1) | df.astype("string").apply(lambda c: c.str.strip().eq("")).all(axis=1)
    missing_counts = {str(c): int(df[c].isna().sum()) for c in df.columns}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    column_quality: dict[str, dict] = {}
    identifier_columns: list[str] = []
    constant_columns: list[str] = []
    suspicious_columns: list[dict] = []
<<<<<<< HEAD

    # Track rows where every inspected column is empty without converting the entire
    # DataFrame to StringDtype (avoids O(R * C) string allocations for numeric columns).
    all_empty_rows = np.ones(row_count, dtype=bool) if row_count else np.zeros(0, dtype=bool)
    check_empty_rows = row_count > 0 and col_count > 0

    for col in df.columns:
        name = str(col)
        series = df[col]
        is_na_mask = series.isna().to_numpy(dtype=bool, na_value=True)
        missing_count = int(is_na_mask.sum())
        non_null_count = row_count - missing_count
        missing_counts[name] = missing_count

        is_bool = pd.api.types.is_bool_dtype(series)
        is_num = pd.api.types.is_numeric_dtype(series) and not is_bool
        is_dt = pd.api.types.is_datetime64_any_dtype(series)

        # Determine blank-whitespace cells only for text/object columns.
        if non_null_count == 0:
            col_empty_mask = is_na_mask
            empty_columns.append(name)
        elif is_num or is_bool or is_dt:
            col_empty_mask = is_na_mask
        else:
            blank_mask = (
                series.astype("string").str.strip().eq("").to_numpy(dtype=bool, na_value=False)
            )
            col_empty_mask = is_na_mask | blank_mask
            if bool(col_empty_mask.all()):
                empty_columns.append(name)

        if check_empty_rows:
            all_empty_rows &= col_empty_mask
            if not all_empty_rows.any():
                check_empty_rows = False

        # Compute unique count once per column and reuse everywhere.
        unique_count = int(series.nunique(dropna=True))
        unique_counts[name] = unique_count
        unique_ratio = unique_count / max(1, non_null_count)

        # Numeric statistics computed directly on finite NumPy values (single allocation).
        if is_num:
            arr = series.to_numpy(dtype=np.float64, na_value=np.nan)
            finite_mask = np.isfinite(arr)
            non_finite_count = int(np.isinf(arr).sum())
            valid = arr[finite_mask]
            if valid.size:
                mean_val = _scalar(valid.mean())
                median_val = _scalar(np.median(valid))
                std_val = _scalar(valid.std(ddof=1)) if valid.size > 1 else None
                min_val = _scalar(valid.min())
                max_val = _scalar(valid.max())
            else:
                mean_val = median_val = std_val = min_val = max_val = None
            numeric[name] = {
                "count": int(valid.size),
                "missing_count": missing_count,
                "non_finite_count": non_finite_count,
                "min": min_val,
                "max": max_val,
                "mean": mean_val,
                "median": median_val,
                "std": std_val,
            }

        # Boolean detection: fast short-circuit using dtype and unique_count <= 6.
        if is_bool and non_null_count > 0:
            booleans.append(name)
        elif non_null_count > 0 and unique_count <= len(_BOOL_TOKENS):
            if _looks_boolean(series):
                booleans.append(name)

        # Date detection & type confidence in a single bounded sample parse.
        inferred_type = _logical_type(name, is_bool, is_num, is_dt)
        type_conf = 0.0
        if non_null_count == 0:
            type_conf = 0.0
        elif is_bool or is_num or is_dt:
            type_conf = 1.0
            if is_dt:
                dates.append(name)
        else:
            date_conf = _sample_date_confidence(series, name)
            if date_conf is not None:
                type_conf = round(date_conf, 2)
                if date_conf >= 0.8:
                    dates.append(name)
            else:
                type_conf = 0.75

        missing_percent = 100.0 * missing_count / max(1, row_count)
        column_quality[name] = {
            "missing_count": missing_count,
            "missing_percent": round(missing_percent, 1),
            "unique_values": unique_count,
            "unique_ratio": round(unique_ratio, 3),
            "inferred_type": inferred_type,
            "type_confidence": type_conf,
        }

        normalized = name.lower().replace(" ", "_")
        identifier_hint = any(token in normalized for token in _ID_HINT_TOKENS)
        if identifier_hint or (
            not is_num
            and not is_bool
            and row_count > 1
            and unique_ratio >= 0.98
            and unique_count > 1
        ):
            identifier_columns.append(name)
        if unique_count <= 1 and row_count > 0:
            constant_columns.append(name)
        if any(token in normalized for token in _LEAKAGE_HINT_TOKENS):
            suspicious_columns.append(
                {
                    "column": name,
                    "reason": (
                        "The column name may indicate an outcome or future-derived value. "
                        "Verify it is available at prediction time before using it as a feature."
                    ),
                }
            )

    # Single duplicate scan reused in both top-level and data_quality blocks.
    duplicate_rows = int(df.duplicated().sum()) if row_count > 1 else 0
    empty_row_count = int(all_empty_rows.sum()) if row_count > 0 and col_count > 0 else 0
    total_cells = max(1, row_count * col_count)
    total_missing = sum(missing_counts.values())

    return {
        "rows": row_count,
        "columns": col_count,
        "column_names": [str(c) for c in df.columns],
        "data_types": {str(c): str(t) for c, t in df.dtypes.items()},
        "missing_values": missing_counts,
        "duplicate_rows": duplicate_rows,
        "empty_rows": empty_row_count,
        "empty_columns": empty_columns,
        "unique_values": unique_counts,
        "numeric_statistics": numeric,
        "potential_date_columns": dates,
        "potential_boolean_columns": booleans,
        "column_quality": column_quality,
        "identifier_candidates": identifier_columns,
        "constant_columns": constant_columns,
        "possible_leakage_columns": suspicious_columns,
        "data_quality": {
            "completeness_percent": round(100.0 * (total_cells - total_missing) / total_cells, 1),
            "duplicate_row_percent": round(100.0 * duplicate_rows / max(1, row_count), 1),
            "high_missing_columns": [
                name for name, item in column_quality.items() if item["missing_percent"] >= 50
            ],
        },
        "notes": [
            "Type inference is heuristic; verify identifier-like and ambiguous columns before modeling."
        ],
    }
=======
    for col in df.columns:
        name = str(col)
        series = df[col]
        missing_count = missing_counts[name]
        missing_percent = 100 * missing_count / max(1, len(df))
        unique_count = int(series.nunique(dropna=True))
        unique_ratio = unique_count / max(1, int(series.notna().sum()))
        dtype = str(series.dtype)
        column_quality[name] = {"missing_count": missing_count, "missing_percent": round(missing_percent, 1),
                                "unique_values": unique_count, "unique_ratio": round(unique_ratio, 3),
                                "inferred_type": _logical_type(series), "type_confidence": _type_confidence(series)}
        normalized = name.lower().replace(" ", "_")
        identifier_hint = any(token in normalized for token in ("_id", "id_", "identifier", "postal", "zip", "postcode", "phone", "account_number"))
        if identifier_hint or (not pd.api.types.is_numeric_dtype(series) and len(df) > 1 and unique_ratio >= 0.98 and unique_count > 1):
            identifier_columns.append(name)
        if unique_count <= 1 and len(df) > 0:
            constant_columns.append(name)
        if any(token in normalized for token in ("target", "outcome", "result", "label", "future", "next_day")):
            suspicious_columns.append({"column": name, "reason": "The column name may indicate an outcome or future-derived value. Verify it is available at prediction time before using it as a feature."})
    total_cells = max(1, int(df.shape[0] * df.shape[1]))
    total_missing = sum(missing_counts.values())
    return {"rows": int(len(df)), "columns": int(len(df.columns)), "column_names": [str(c) for c in df.columns],
            "data_types": {str(c): str(t) for c, t in df.dtypes.items()},
            "missing_values": missing_counts,
            "duplicate_rows": int(df.duplicated().sum()), "empty_rows": int(empty_rows.sum()),
            "empty_columns": empty_columns, "unique_values": {str(c): int(df[c].nunique(dropna=True)) for c in df.columns},
            "numeric_statistics": numeric, "potential_date_columns": dates, "potential_boolean_columns": booleans,
            "column_quality": column_quality, "identifier_candidates": identifier_columns,
            "constant_columns": constant_columns, "possible_leakage_columns": suspicious_columns,
            "data_quality": {"completeness_percent": round(100 * (total_cells - total_missing) / total_cells, 1),
                             "duplicate_row_percent": round(100 * int(df.duplicated().sum()) / max(1, len(df)), 1),
                             "high_missing_columns": [name for name, item in column_quality.items() if item["missing_percent"] >= 50]},
            "notes": ["Type inference is heuristic; verify identifier-like and ambiguous columns before modeling."]}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772


def _scalar(value):
    if pd.isna(value):
        return None
    result = float(value)
    return result if np.isfinite(result) else None


<<<<<<< HEAD
def _logical_type(name: str, is_bool: bool, is_num: bool, is_dt: bool) -> str:
    if is_bool:
        return "boolean"
    if is_num:
        return "numeric"
    if is_dt:
        return "date_candidate"
    lowered = name.lower()
    if any(word in lowered for word in _DATE_NAME_TOKENS):
        return "date_candidate"
    return "categorical_or_text"


def _looks_boolean(series: pd.Series) -> bool:
    sample = series.dropna().head(_BOOL_SAMPLE_SIZE)
    if sample.empty:
        return False
    # Fast reject using head sample before inspecting unique values across full column.
    if not sample.astype(str).str.strip().str.lower().isin(_BOOL_TOKENS).all():
        return False
    unique_vals = pd.unique(series.dropna())
    return all(str(val).strip().lower() in _BOOL_TOKENS for val in unique_vals)


def _sample_date_confidence(series: pd.Series, name: str) -> float | None:
    name_hint = any(word in name.lower() for word in _DATE_NAME_TOKENS)
    sample = series.dropna().astype(str).head(_DATE_SAMPLE_SIZE)
    if sample.empty:
        return None
    shape_sample = sample.head(100)
    has_date_shape = float(shape_sample.str.contains(_DATE_SHAPE_RE, na=False).mean()) >= 0.8
    if not name_hint and not has_date_shape:
        return None
    # Deduplicate sample values to avoid repeated dateutil parsing for identical strings.
    unique_sample = pd.unique(sample)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        parsed = pd.to_datetime(unique_sample, errors="coerce", format="mixed")
    valid_set = {
        value for value, is_ok in zip(unique_sample, pd.notna(parsed)) if is_ok
    }
    if not valid_set:
        return 0.0
    return float(sample.isin(valid_set).mean())


def _type_confidence(series: pd.Series) -> float:
    """Compatibility helper retained for external callers."""
    if series.isna().all():
        return 0.0
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return 1.0
    conf = _sample_date_confidence(series, str(series.name or ""))
    return round(conf, 2) if conf is not None else 0.75


def _date_parse_candidate(series: pd.Series) -> bool:
    """Compatibility helper retained for external callers."""
    name_hint = bool(
        series.name and any(word in str(series.name).lower() for word in _DATE_NAME_TOKENS)
    )
=======
def _logical_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series): return "boolean"
    if pd.api.types.is_numeric_dtype(series): return "numeric"
    if series.name and any(word in str(series.name).lower() for word in ("date", "time", "timestamp")): return "date_candidate"
    return "categorical_or_text"


def _type_confidence(series: pd.Series) -> float:
    if series.isna().all(): return 0.0
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series): return 1.0
    nonmissing = series.dropna().astype(str)
    if not len(nonmissing): return 0.0
    if _date_parse_candidate(series):
        parsed = pd.to_datetime(nonmissing, errors="coerce")
        return round(float(parsed.notna().mean()), 2)
    return 0.75


def _date_parse_candidate(series: pd.Series) -> bool:
    name_hint = series.name and any(word in str(series.name).lower() for word in ("date", "time", "timestamp"))
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    if name_hint:
        return True
    sample = series.dropna().astype(str).head(100)
    if sample.empty:
        return False
<<<<<<< HEAD
    return float(sample.str.contains(_DATE_SHAPE_RE, na=False).mean()) >= 0.8
=======
    return float(sample.str.contains(r"\d.*[-/:T]|[-/:T].*\d", case=False, regex=True).mean()) >= 0.8
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

import pandas as pd
import numpy as np
import re


def read_csv(path: str) -> pd.DataFrame:
    return pd.read_csv(path, dtype_backend="numpy_nullable", keep_default_na=True)


def profile(df: pd.DataFrame) -> dict:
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
    column_quality: dict[str, dict] = {}
    identifier_columns: list[str] = []
    constant_columns: list[str] = []
    suspicious_columns: list[dict] = []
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


def _scalar(value):
    if pd.isna(value):
        return None
    result = float(value)
    return result if np.isfinite(result) else None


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
    if name_hint:
        return True
    sample = series.dropna().astype(str).head(100)
    if sample.empty:
        return False
    return float(sample.str.contains(r"\d.*[-/:T]|[-/:T].*\d", case=False, regex=True).mean()) >= 0.8

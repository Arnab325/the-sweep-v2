import re
import math

import pandas as pd


def clean_dataframe(df: pd.DataFrame, options: dict) -> tuple[pd.DataFrame, dict, list[str]]:
    changes: dict = {}
    warnings: list[str] = []
    audit: list[dict] = []
    audit_total = 0

    def record(event: dict) -> None:
        nonlocal audit_total
        audit_total += 1
        if len(audit) < 500:
            audit.append(event)

    if options.get("remove_empty_rows", True):
        mask = df.isna().all(axis=1) | df.astype("string").apply(lambda c: c.str.strip().eq("")).all(axis=1)
        changes["rows_removed"] = int(mask.sum())
        for index in df.index[mask]: record({"action": "remove_empty_row", "source_row": _safe_value(index)})
        df = df.loc[~mask].copy()
    if options.get("remove_empty_columns", False):
        empty = df.columns[df.isna().all() | df.astype("string").apply(lambda c: c.str.strip().eq("")).all()]
        changes["columns_removed"] = len(empty)
        for column in empty: record({"action": "remove_empty_column", "column": str(column)})
        df = df.drop(columns=list(empty))
    if options.get("trim_whitespace", True):
        count = 0
        for col in df.select_dtypes(include=["object", "string"]).columns:
            vals = df[col].astype("string"); changed = vals.ne(vals.str.strip()).fillna(False)
            count += int(changed.sum())
            for index in df.index[changed]:
                record({"action": "trim_whitespace", "source_row": _safe_value(index), "column": str(col), "before": _safe_value(vals.loc[index]), "after": _safe_value(vals.loc[index].strip())})
            df[col] = vals.str.strip()
        changes["values_trimmed"] = count
    if options.get("normalize_column_names", True):
        names = []
        for name in df.columns:
            normalized = re.sub(r"[^a-zA-Z0-9]+", "_", str(name).strip()).strip("_").lower() or "column"
            candidate, suffix = normalized, 2
            while candidate in names:
                candidate = f"{normalized}_{suffix}"; suffix += 1
            names.append(candidate)
            if candidate != str(name): record({"action": "rename_column", "before": str(name), "after": candidate})
        df.columns = names
    if options.get("remove_duplicates", True):
        duplicate_mask = df.duplicated()
        count = int(duplicate_mask.sum()); changes["duplicates_removed"] = count
        for index in df.index[duplicate_mask]: record({"action": "remove_duplicate_row", "source_row": _safe_value(index)})
        df = df.loc[~duplicate_mask].copy()
    # Convert selected columns before imputing so numeric strategies operate on numbers.
    for col in options.get("numeric_columns", []):
        if col in df:
            before_missing = int(df[col].isna().sum())
            raw = df[col].astype("string").str.replace(r"[$,]", "", regex=True)
            converted = pd.to_numeric(raw, errors="coerce")
            changes.setdefault("numeric_values_converted", {})[col] = int(converted.notna().sum())
            changes.setdefault("conversion_values_became_missing", {})[col] = max(0, int(converted.isna().sum()) - before_missing)
            df[col] = converted
        else:
            warnings.append(f"Numeric conversion ignored: column '{col}' was not found.")
    for col in options.get("date_columns", []):
        if col in df:
            before_missing = int(df[col].isna().sum())
            converted = pd.to_datetime(df[col], errors="coerce", utc=True)
            changes.setdefault("dates_normalized", {})[col] = int(converted.notna().sum())
            changes.setdefault("conversion_values_became_missing", {})[col] = max(0, int(converted.isna().sum()) - before_missing)
            df[col] = converted.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            warnings.append(f"Date conversion ignored: column '{col}' was not found.")
    missing = options.get("missing_values", {})
    missing_handling: dict = {}
    filled = 0
    rows_dropped_for_missing = 0
    for col, strategy in missing.items():
        if col not in df.columns: warnings.append(f"Missing-value rule ignored: column '{col}' was not found."); continue
        before = int(df[col].isna().sum())
        if strategy == "keep":
            missing_handling[col] = {"strategy": "keep", "values_filled": 0}
            continue
        elif strategy == "drop_rows":
            for index in df.index[df[col].isna()]: record({"action": "drop_row_for_missing_value", "source_row": _safe_value(index), "column": str(col)})
            df = df.dropna(subset=[col]); rows_dropped_for_missing += before; missing_handling[col] = {"strategy": strategy, "values_filled": 0, "rows_removed": before}
        elif strategy == "mean" and pd.api.types.is_numeric_dtype(df[col]):
            finite_values = pd.to_numeric(df[col], errors="coerce").replace([float("inf"), float("-inf")], pd.NA)
            value = finite_values.mean() if finite_values.notna().any() else pd.NA
            if pd.notna(value):
                for index in df.index[df[col].isna()]: record({"action": "fill_missing", "source_row": _safe_value(index), "column": str(col), "before": None, "after": _safe_value(value), "strategy": strategy})
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Float64").fillna(float(value))
                missing_handling[col] = {"strategy": strategy, "values_filled": before, "fill_value": _safe_value(value)}
            else:
                warnings.append(f"Mean fill skipped for '{col}': no finite numeric values are available.")
                continue
        elif strategy == "median" and pd.api.types.is_numeric_dtype(df[col]):
            finite_values = pd.to_numeric(df[col], errors="coerce").replace([float("inf"), float("-inf")], pd.NA)
            value = finite_values.median() if finite_values.notna().any() else pd.NA
            if pd.notna(value):
                for index in df.index[df[col].isna()]: record({"action": "fill_missing", "source_row": _safe_value(index), "column": str(col), "before": None, "after": _safe_value(value), "strategy": strategy})
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Float64").fillna(float(value))
                missing_handling[col] = {"strategy": strategy, "values_filled": before, "fill_value": _safe_value(value)}
            else:
                warnings.append(f"Median fill skipped for '{col}': no finite numeric values are available.")
                continue
        elif strategy == "mode" and not df[col].mode().empty:
            value = df[col].mode().iloc[0]
            for index in df.index[df[col].isna()]: record({"action": "fill_missing", "source_row": _safe_value(index), "column": str(col), "before": None, "after": _safe_value(value), "strategy": strategy})
            df[col] = df[col].fillna(value); missing_handling[col] = {"strategy": strategy, "values_filled": before, "fill_value": _safe_value(value)}
        elif strategy.startswith("fill:"):
            value = strategy[5:]
            for index in df.index[df[col].isna()]: record({"action": "fill_missing", "source_row": _safe_value(index), "column": str(col), "before": None, "after": value, "strategy": "constant"})
            df[col] = df[col].fillna(value); missing_handling[col] = {"strategy": "constant", "values_filled": before, "fill_value": value}
        else: warnings.append(f"Unsupported or inapplicable missing-value strategy '{strategy}' for '{col}'."); continue
        if strategy != "drop_rows":
            filled += before
    changes["missing_values_filled"] = filled
    changes["rows_removed_for_missing_values"] = rows_dropped_for_missing
    changes["missing_values_handling"] = missing_handling
    if options.get("protect_formula_injection", True):
        count = 0
        for col in df.select_dtypes(include=["object", "string"]).columns:
            mask = df[col].astype("string").str.match(r"^[\s]*[=+@\-]", na=False)
            count += int(mask.sum())
            for index in df.index[mask]:
                value = str(df.loc[index, col]); record({"action": "protect_formula_text", "source_row": _safe_value(index), "column": str(col), "before": value, "after": "'" + value})
            df.loc[mask, col] = "'" + df.loc[mask, col].astype(str)
        changes["formula_cells_protected"] = count
    changes["audit_trail"] = audit
    changes["audit_events_total"] = audit_total
    changes["audit_events_truncated"] = max(0, audit_total - len(audit))
    return df, changes, warnings


def _safe_value(value):
    if pd.isna(value):
        return None
    value = value.item() if hasattr(value, "item") else value
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def automatic_missing_value_rules(df: pd.DataFrame) -> dict[str, str]:
    """Choose conservative, explainable per-column imputations for automatic cleaning."""
    rules: dict[str, str] = {}
    normalized_names = []
    for column in df.columns:
        normalized = re.sub(r"[^a-zA-Z0-9]+", "_", str(column).strip()).strip("_").lower() or "column"
        candidate, suffix = normalized, 2
        while candidate in normalized_names:
            candidate = f"{normalized}_{suffix}"; suffix += 1
        normalized_names.append(candidate)

    for column, clean_name in zip(df.columns, normalized_names):
        if not df[column].isna().any():
            continue
        series = df[column].dropna()
        if series.empty:
            continue
        if pd.api.types.is_numeric_dtype(series):
            finite = pd.to_numeric(series, errors="coerce").replace([float("inf"), float("-inf")], pd.NA)
            rules[clean_name] = "median" if int(finite.count()) >= 2 and df[column].isna().mean() <= 0.5 else "keep"
        else:
            rules[clean_name] = "mode" if len(series) >= 2 and df[column].isna().mean() <= 0.5 else "keep"
    return rules

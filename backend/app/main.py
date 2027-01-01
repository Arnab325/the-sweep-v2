from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

import json
import logging
import math
import uuid
from typing import Literal

import pandas as pd
from fastapi import FastAPI, File, Form, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select

from app.core.errors import api_error
from app.core.logging import configure_logging
from app.services.cleaner import automatic_missing_value_rules, clean_dataframe
from app.services.csv_service import profile, read_csv
from app.services.registry import FileRecord, JobRecord, files, jobs
from app.services.visualizations import build_charts
<<<<<<< HEAD
from app.services.government_sources import verify_csv_source, verify_csv_source_from_frame
=======
from app.services.government_sources import verify_csv_source
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
from app.services.data_intelligence import build_data_intelligence
from app.services.report_generator import generate_pdf_report
from app.services.askllm import answer_csv_question
from app.services.supabase_storage import upload_file as upload_to_supabase
from app.services.supabase_storage import delete_files as delete_supabase_files
from app.services.supabase_storage import download_file as download_from_supabase
from app.api.auth import router as auth_router
from app.api.dependencies import CurrentUser, DbDep
from app.core.settings import get_settings
<<<<<<< HEAD
from app.core.database import Base, engine, ensure_email_verification_schema
from app.models.user import User
from app.models.auth_session import AuthSession
from app.models.email_verification import EmailVerificationToken
from app.models.password_reset import PasswordResetOTP
=======
from app.core.database import Base, engine
from app.models.user import User
from app.models.auth_session import AuthSession
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
from app.models.file_asset import FileAsset, ProcessingJob

configure_logging()
logger = logging.getLogger("the_sweep")
settings = get_settings()
for directory in (settings.upload_dir, settings.processed_dir, settings.report_dir): directory.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="The Sweep API", description="CSV profiling, cleaning, validation, reporting, and download API.", version="1.0.0")

Base.metadata.create_all(bind=engine)
<<<<<<< HEAD
ensure_email_verification_schema()
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)

app.include_router(auth_router)


class CleaningRequest(BaseModel):
    """Explicit user approval and optional overrides for the proposed cleaning plan."""
    model_config = ConfigDict(extra="forbid")
    consent: bool = Field(description="Must be true to start modifying/cleaning the uploaded data.")
    operations: dict[str, bool] | None = Field(default=None, description="Optional per-operation approvals. Omitted operations use the proposed plan.")
    missing_values: dict[str, str] | None = Field(default=None, description="Optional per-column overrides, keyed by normalized column name. Strategies: median, mean, mode, keep, drop_rows, or fill:<value>.")
    numeric_columns: list[str] = Field(default_factory=list, description="Optional normalized column names to parse as numbers.")
    date_columns: list[str] = Field(default_factory=list, description="Optional normalized column names to parse as UTC dates.")


class ModelPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_column: str = Field(description="The dependent variable Y selected by the user.")
    feature_columns: list[str] = Field(description="Independent variables X selected by the user.")
    task_type: Literal["auto", "classification", "regression"] = "auto"


class AskLLMMessage(BaseModel):
    role: Literal["user", "assistant"]
    # The service trims history before sending; permit longer prior answers here.
    content: str = Field(max_length=12000)


class AskLLMRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[AskLLMMessage] = Field(default_factory=list, max_length=8)


@app.exception_handler(Exception)
async def internal_error_handler(request, exc):
    logger.exception("Unhandled request error")
    return JSONResponse(status_code=500, content={"success": False, "error": {"code": "INTERNAL_ERROR", "message": "An internal error occurred."}})


def _materialize_storage(object_path: str | None, local_path: Path) -> Path | None:
    if not object_path:
        return None
    if not local_path.exists():
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(download_from_supabase(object_path))
    return local_path


def get_file(file_id: str, db, user: User) -> FileRecord:
    try:
        row = db.get(FileAsset, uuid.UUID(file_id))
    except (ValueError, TypeError):
        row = None
    if row is None or row.user_id != user.id:
        raise api_error(404, "FILE_NOT_FOUND", "The requested file was not found.")
    path = settings.upload_dir / f"{row.id}.csv"
    _materialize_storage(row.storage_path, path)
    record = FileRecord(
        str(row.id), row.filename, row.size, path,
        storage_path=row.storage_path,
        latest_job_id=str(row.latest_job_id) if row.latest_job_id else None,
        analysis=row.analysis or {},
        cleaning_plan=row.cleaning_plan or {},
        workflow_mode=row.workflow_mode,
        model_plan=row.model_plan or {},
    )
    if row.latest_job_id:
        latest_job = db.get(ProcessingJob, row.latest_job_id)
        if latest_job and latest_job.user_id == user.id:
            record.cleaned_path = _materialize_storage(
                latest_job.output_storage_path,
                settings.processed_dir / f"{latest_job.id}.csv",
            )
    files[file_id] = record
    return record


def get_job(job_id: str, db, user: User) -> JobRecord:
    try:
        row = db.get(ProcessingJob, uuid.UUID(job_id))
    except (ValueError, TypeError):
        row = None
    if row is None or row.user_id != user.id:
        raise api_error(404, "JOB_NOT_FOUND", "The requested job was not found.")
    output_path = None
    if row.output_storage_path:
        output_path = _materialize_storage(
            row.output_storage_path,
            settings.processed_dir / f"{row.id}.csv",
        )
    job = JobRecord(
        str(row.id), str(row.file_id), row.status,
        report=row.report or {}, error=row.error,
        output_path=output_path,
        output_storage_path=row.output_storage_path,
        report_json_path=row.report_json_path,
        report_pdf_path=row.report_pdf_path,
        source_row_indices=row.source_row_indices or [],
    )
    jobs[job_id] = job
    return job


def _retain_latest_files(db, user_id: uuid.UUID) -> None:
    rows = list(db.scalars(
        select(FileAsset)
        .where(FileAsset.user_id == user_id)
        .order_by(FileAsset.created_at.desc())
    ))
    old_rows = rows[settings.max_files_per_user:]
    if not old_rows:
        return
    old_ids = [row.id for row in old_rows]
    old_jobs = list(db.scalars(select(ProcessingJob).where(ProcessingJob.file_id.in_(old_ids))))
    paths = [row.storage_path for row in old_rows]
    for job_row in old_jobs:
        paths.extend(path for path in (
            job_row.output_storage_path,
            job_row.report_json_path,
            job_row.report_pdf_path,
        ) if path)
    try:
        delete_supabase_files(paths)
    except Exception:
        logger.exception("file_retention_storage_delete_failed user_id=%s", user_id)
        return
    for row in old_rows:
        files.pop(str(row.id), None)
        (settings.upload_dir / f"{row.id}.csv").unlink(missing_ok=True)
        db.delete(row)
    for job_row in old_jobs:
        jobs.pop(str(job_row.id), None)
        (settings.processed_dir / f"{job_row.id}.csv").unlink(missing_ok=True)
        (settings.report_dir / f"{job_row.id}.json").unlink(missing_ok=True)
        (settings.report_dir / f"{job_row.id}.pdf").unlink(missing_ok=True)
    db.commit()


def _model_guidance(analysis: dict) -> dict:
    numeric = list(analysis["numeric_statistics"])
    categorical = [name for name in analysis["column_names"] if name not in numeric]
    candidates = (numeric + categorical)[:12]
    return {
        "status": "target_required",
        "message": "No prediction model was run. Choose a target column and define the question to identify a suitable model.",
        "target_column_candidates": candidates,
        "recommendations": [
            {"problem": "numeric target (regression)", "starting_algorithms": ["Linear/Elastic Net Regression", "Random Forest Regressor", "Gradient Boosting"], "when_to_use": "Predict a continuous value; compare a simple baseline with tree-based models."},
            {"problem": "categorical target (classification)", "starting_algorithms": ["Logistic Regression", "Random Forest Classifier", "Gradient Boosting"], "when_to_use": "Predict a category; evaluate with a class-aware metric if classes are imbalanced."},
            {"problem": "no target column", "starting_algorithms": ["PCA", "K-means clustering"], "when_to_use": "Explore structure without known labels; scale numeric features and validate whether the groups are useful."},
        ],
        "limitations": "Recommendations are general starting points based on common tabular-data tasks, not a model selection result. Exclude identifiers and data leakage, define the prediction time horizon, and validate on held-out data before use."
    }


<<<<<<< HEAD
def _propose_cleaning_plan(
    frame: pd.DataFrame,
    analysis: dict,
    intelligence: dict | None = None,
) -> dict:
    normalized_names = _normalized_column_names([str(column) for column in frame.columns])
    numeric_stats = analysis.get("numeric_statistics", {})
    empty_col_set = set(analysis.get("empty_columns", []))
    row_count = len(frame)
    missing_recommendations = []
    for source_name, clean_name in zip(frame.columns, normalized_names):
        name_str = str(source_name)
        count = int(analysis["missing_values"].get(name_str, 0))
        if not count or name_str in empty_col_set:
            continue
        series = frame[source_name]
        missing_percent = round(100 * count / max(1, row_count), 1)
        non_null_count = row_count - count
        if count / max(1, row_count) > 0.5 or non_null_count < 2:
            strategy, fill_value = "keep", None
            why = "More than half the rows are missing or fewer than two values are observed; imputing could invent too much data."
        elif pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            # Reuse precomputed median from profile() instead of re-sorting the column.
            cached_median = numeric_stats.get(name_str, {}).get("median")
            strategy, fill_value = "median", _json_safe(cached_median)
            why = "Median is less affected by extreme numeric values than the mean."
        else:
            mode_values = series.mode()
            strategy = "mode"
            fill_value = _json_safe(mode_values.iloc[0]) if not mode_values.empty else None
            why = "Mode preserves the most common observed category; check that it does not distort a rare class."
        missing_recommendations.append({
            "column": clean_name, "source_column": name_str, "missing_count": count,
=======
def _propose_cleaning_plan(frame: pd.DataFrame, analysis: dict) -> dict:
    normalized_names = _normalized_column_names([str(column) for column in frame.columns])
    missing_recommendations = []
    for source_name, clean_name in zip(frame.columns, normalized_names):
        count = int(analysis["missing_values"].get(str(source_name), 0))
        if not count or str(source_name) in analysis.get("empty_columns", []):
            continue
        series = frame[source_name]
        missing_percent = round(100 * count / max(1, len(frame)), 1)
        valid = series.dropna()
        if count / max(1, len(frame)) > 0.5 or len(valid) < 2:
            strategy, fill_value = "keep", None
            why = "More than half the rows are missing or fewer than two values are observed; imputing could invent too much data."
        elif pd.api.types.is_numeric_dtype(series):
            finite = pd.to_numeric(series, errors="coerce").replace([float("inf"), float("-inf")], pd.NA)
            strategy, fill_value = "median", _json_safe(finite.median() if finite.notna().any() else None)
            why = "Median is less affected by extreme numeric values than the mean."
        else:
            strategy, fill_value = "mode", _json_safe(series.mode().iloc[0]) if not series.mode().empty else None
            why = "Mode preserves the most common observed category; check that it does not distort a rare class."
        missing_recommendations.append({
            "column": clean_name, "source_column": str(source_name), "missing_count": count,
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
            "missing_percent": missing_percent, "recommended_strategy": strategy,
            "proposed_fill_value": fill_value, "why": why,
            "risk": "high" if missing_percent > 50 else ("medium" if missing_percent >= 20 else "low"),
            "choices": ["median", "mean", "mode", "keep", "drop_rows", "fill:<value>"],
        })
<<<<<<< HEAD
    formula_affected = (
        int(intelligence["formula_like_cells"])
        if intelligence is not None and "formula_like_cells" in intelligence
        else _formula_like_count(frame)
    )
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
    return {
        "requires_consent": True,
        "operations": [
            {"id": "remove_empty_rows", "recommended": True, "affected": analysis["empty_rows"], "description": "Remove rows where every cell is blank."},
            {"id": "remove_empty_columns", "recommended": True, "affected": len(analysis["empty_columns"]), "description": "Remove columns where every cell is blank."},
            {"id": "remove_duplicates", "recommended": True, "affected": analysis["duplicate_rows"], "description": "Keep the first copy of each fully duplicated row."},
            {"id": "trim_whitespace", "recommended": True, "affected": _whitespace_count(frame), "description": "Trim leading and trailing whitespace from text values."},
            {"id": "normalize_column_names", "recommended": True, "affected": len(frame.columns), "description": "Convert headers to lowercase snake_case; add suffixes to preserve duplicate headers."},
<<<<<<< HEAD
            {"id": "protect_formula_injection", "recommended": True, "affected": formula_affected, "description": "Prefix spreadsheet-formula-like text with an apostrophe to prevent execution when opened in spreadsheet software."},
        ],
        "missing_values": missing_recommendations,
        "type_conversions": _propose_type_conversions(frame, normalized_names, analysis=analysis),
=======
            {"id": "protect_formula_injection", "recommended": True, "affected": _formula_like_count(frame), "description": "Prefix spreadsheet-formula-like text with an apostrophe to prevent execution when opened in spreadsheet software."},
        ],
        "missing_values": missing_recommendations,
        "type_conversions": _propose_type_conversions(frame, normalized_names),
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        "confirmation_text": "Review the proposed changes and missing-value strategies. Send consent=true to proceed; you may override any operation or strategy in the request.",
    }


<<<<<<< HEAD
def _propose_type_conversions(
    frame: pd.DataFrame,
    normalized_names: list[str],
    analysis: dict | None = None,
) -> dict:
    import re
    import warnings

    numeric_candidates = []
    date_candidates = []
    currency_re = re.compile(r"[$,]")
    date_shape_re = re.compile(r"\d.*[-/:T]|[-/:T].*\d", re.IGNORECASE)
    sample_size = 512
    known_dates = set(analysis.get("potential_date_columns", [])) if analysis else set()

    for source_name, clean_name in zip(frame.columns, normalized_names):
        col = frame[source_name]
        if pd.api.types.is_numeric_dtype(col) or pd.api.types.is_bool_dtype(col):
            continue
        non_null = col.dropna()
        if non_null.empty:
            continue

        sample = non_null.head(sample_size).astype("string")
        numeric_sample = pd.to_numeric(sample.str.replace(currency_re, "", regex=True), errors="coerce")
        sample_numeric_conf = float(numeric_sample.notna().mean())
        if sample_numeric_conf >= 0.8:
            full_series = non_null.astype("string")
            numeric_values = pd.to_numeric(full_series.str.replace(currency_re, "", regex=True), errors="coerce")
            numeric_confidence = float(numeric_values.notna().mean())
            if numeric_confidence >= 0.9:
                numeric_candidates.append({
                    "column": clean_name,
                    "source_column": str(source_name),
                    "confidence": round(numeric_confidence, 2),
                    "converted_count": int(numeric_values.notna().sum()),
                    "action_requires_consent": True,
                })
                continue

        name_str = str(source_name)
        date_name_hint = any(token in name_str.lower() for token in ("date", "time", "timestamp"))
        if name_str in known_dates or date_name_hint or float(sample.head(100).str.contains(date_shape_re, na=False).mean()) >= 0.8:
            unique_sample = pd.unique(sample)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                parsed = pd.to_datetime(unique_sample, errors="coerce", format="mixed", utc=True)
            valid_set = {val for val, ok in zip(unique_sample, pd.notna(parsed)) if ok}
            sample_date_conf = float(sample.isin(valid_set).mean()) if valid_set else 0.0
            if sample_date_conf >= 0.8:
                date_candidates.append({
                    "column": clean_name,
                    "source_column": name_str,
                    "confidence": round(sample_date_conf, 2),
                    "converted_count": int(round(sample_date_conf * len(non_null))),
                    "action_requires_consent": True,
                })

    return {
        "numeric_candidates": numeric_candidates,
        "date_candidates": date_candidates,
        "note": "These are heuristic suggestions. Select columns explicitly; conversion can turn unparseable values into missing values.",
    }
=======
def _propose_type_conversions(frame: pd.DataFrame, normalized_names: list[str]) -> dict:
    numeric_candidates = []
    date_candidates = []
    for source_name, clean_name in zip(frame.columns, normalized_names):
        series = frame[source_name].dropna().astype("string")
        if series.empty or pd.api.types.is_numeric_dtype(frame[source_name]):
            continue
        numeric_values = pd.to_numeric(series.str.replace(r"[$,]", "", regex=True), errors="coerce")
        numeric_confidence = float(numeric_values.notna().mean())
        if numeric_confidence >= 0.9:
            numeric_candidates.append({"column": clean_name, "source_column": str(source_name), "confidence": round(numeric_confidence, 2), "converted_count": int(numeric_values.notna().sum()), "action_requires_consent": True})
        # Pure numeric text should not also be advertised as a date candidate.
        date_name_hint = any(token in str(source_name).lower() for token in ("date", "time", "timestamp"))
        date_shape_confidence = float(series.str.contains(r"\d.*[-/:T]|[-/:T].*\d", case=False, regex=True).mean())
        if numeric_confidence < 0.9 and (date_name_hint or date_shape_confidence >= 0.8):
            date_values = pd.to_datetime(series, errors="coerce", utc=True)
            date_confidence = float(date_values.notna().mean())
            if date_confidence >= 0.8:
                date_candidates.append({"column": clean_name, "source_column": str(source_name), "confidence": round(date_confidence, 2), "converted_count": int(date_values.notna().sum()), "action_requires_consent": True})
    return {"numeric_candidates": numeric_candidates, "date_candidates": date_candidates,
            "note": "These are heuristic suggestions. Select columns explicitly; conversion can turn unparseable values into missing values."}
>>>>>>> b4abb6a86acae37450323819053de10423ea1772


def _normalized_column_name(value: str) -> str:
    import re
    return re.sub(r"[^a-zA-Z0-9]+", "_", str(value).strip()).strip("_").lower() or "column"


def _normalized_column_names(values: list[str]) -> list[str]:
    names: list[str] = []
<<<<<<< HEAD
    seen: set[str] = set()
    for value in values:
        base = _normalized_column_name(value)
        candidate, suffix = base, 2
        while candidate in seen:
            candidate = f"{base}_{suffix}"
            suffix += 1
        seen.add(candidate)
=======
    for value in values:
        base = _normalized_column_name(value)
        candidate, suffix = base, 2
        while candidate in names:
            candidate = f"{base}_{suffix}"; suffix += 1
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        names.append(candidate)
    return names


def _json_safe(value):
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(value, "item"):
        return _json_safe(value.item())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value
    return str(value)


def _json_compatible(value):
    if isinstance(value, dict):
        return {str(key): _json_compatible(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_compatible(item) for item in value]
    return _json_safe(value)


def _whitespace_count(frame: pd.DataFrame) -> int:
<<<<<<< HEAD
    total = 0
    for _, series in frame.select_dtypes(include=["object", "string"]).items():
        text = series.astype("string")
        total += int(text.ne(text.str.strip()).fillna(False).sum())
    return total
=======
    return sum(int(series.astype("string").ne(series.astype("string").str.strip()).sum()) for _, series in frame.select_dtypes(include=["object", "string"]).items())
>>>>>>> b4abb6a86acae37450323819053de10423ea1772


def _formula_like_count(frame: pd.DataFrame) -> int:
    count = 0
    for _, series in frame.select_dtypes(include=["object", "string"]).items():
        count += int(series.astype("string").str.match(r"^[\s]*[=+@\-]", na=False).sum())
    return count


def _same_value(left, right) -> bool:
    try:
        left_missing, right_missing = bool(pd.isna(left)), bool(pd.isna(right))
        if left_missing or right_missing:
            return left_missing and right_missing
    except (TypeError, ValueError):
        pass
    if isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
        return float(left) == float(right)
    return str(left) == str(right)


def _create_model_plan(analysis: dict, request: ModelPlanRequest) -> dict:
    columns = set(analysis["column_names"])
    if request.target_column not in columns:
        raise api_error(422, "INVALID_MODEL_COLUMNS", "The target column was not found in the uploaded dataset.")
    if not request.feature_columns:
        raise api_error(422, "INVALID_MODEL_COLUMNS", "Select at least one independent feature column.")
    unknown = set(request.feature_columns) - columns
    if unknown:
        raise api_error(422, "INVALID_MODEL_COLUMNS", f"Unknown feature column: {sorted(unknown)[0]}.")
    if request.target_column in request.feature_columns:
        raise api_error(422, "INVALID_MODEL_COLUMNS", "The target column cannot also be an input feature.")
    if len(set(request.feature_columns)) != len(request.feature_columns):
        raise api_error(422, "INVALID_MODEL_COLUMNS", "Feature columns must not be repeated.")
    if request.task_type == "auto":
        target_is_numeric = request.target_column in analysis["numeric_statistics"]
        distinct = analysis["unique_values"].get(request.target_column, 0)
        task = "regression" if target_is_numeric and distinct > 12 else "classification"
    else:
        task = request.task_type
    quality = analysis.get("column_quality", {})
    identifiers = set(analysis.get("identifier_candidates", []))
    constants = set(analysis.get("constant_columns", []))
    leakage_names = {item["column"] for item in analysis.get("possible_leakage_columns", [])}
    warnings: list[dict] = []
    for feature in request.feature_columns:
        if feature in identifiers:
            warnings.append({"column": feature, "code": "POSSIBLE_IDENTIFIER", "message": "This may be an identifier; using it as a feature can cause memorization and poor generalization."})
        if feature in constants:
            warnings.append({"column": feature, "code": "CONSTANT_FEATURE", "message": "This column has no observed variation and is unlikely to help a model."})
        if quality.get(feature, {}).get("missing_percent", 0) >= 50:
            warnings.append({"column": feature, "code": "HIGH_MISSINGNESS", "message": "At least half this feature is missing; compare excluding it with training-fold imputation."})
        if feature in leakage_names:
            warnings.append({"column": feature, "code": "POSSIBLE_TARGET_LEAKAGE", "message": "The column name may indicate an outcome or future-derived value. Verify it is known at prediction time."})
    target_missing = quality.get(request.target_column, {}).get("missing_percent", 0)
    if target_missing:
        warnings.append({"column": request.target_column, "code": "MISSING_TARGET", "message": "Rows with missing target labels generally cannot be used for supervised training; define how they should be handled."})
    if analysis["rows"] < 50:
        warnings.append({"code": "SMALL_DATASET", "message": "The dataset has fewer than 50 rows; validation scores may be unstable."})
    target_is_numeric = request.target_column in analysis["numeric_statistics"]
    if task == "regression" and not target_is_numeric:
        warnings.append({"column": request.target_column, "code": "TASK_TYPE_MISMATCH", "message": "The selected target is not inferred as numeric; confirm regression is appropriate or select classification."})
    if task == "classification" and target_is_numeric and analysis["unique_values"].get(request.target_column, 0) > 50:
        warnings.append({"column": request.target_column, "code": "TASK_TYPE_MISMATCH", "message": "The numeric target has many unique values; confirm classification is intended rather than regression."})
    if task == "regression":
        algorithms = ["DummyRegressor baseline", "Ridge Regression baseline", "Random Forest Regressor"]
        metrics = ["MAE", "RMSE", "R²"]
    else:
        algorithms = ["DummyClassifier baseline", "Logistic Regression baseline", "Random Forest Classifier"]
        metrics = ["F1", "balanced accuracy", "precision/recall", "ROC-AUC when appropriate"]
    return {
        "status": "user_selected_plan", "target": {"column": request.target_column, "role": "dependent variable (Y)", "inferred_type": quality.get(request.target_column, {}).get("inferred_type"), "missing_percent": target_missing},
        "features": [{"column": column, "role": "independent variable (X)", "inferred_type": quality.get(column, {}).get("inferred_type"), "missing_percent": quality.get(column, {}).get("missing_percent", 0)} for column in request.feature_columns],
        "task_type": task, "suggested_baseline_algorithms": algorithms, "evaluation_metrics": metrics,
        "preprocessing_suggestions": ["Fit imputers and encoders using training data only to prevent leakage.", "One-hot encode categorical features; scale numeric features for linear models.", "Exclude identifiers and any information unavailable at prediction time unless there is a clear reason to keep it."],
        "validation_suggestion": "Use a held-out test set; stratify classification splits when class counts allow. If predicting future observations, use a time-based split instead of a random split." if analysis.get("potential_date_columns") else "Use a held-out test set; stratify classification splits when class counts allow.",
        "warnings": warnings, "model_trained": False,
        "notice": "This is a planning aid only. It does not select X/Y automatically, fit a model, or establish that predictions are valid.",
    }


def _run_cleaning(record: FileRecord, *, operations: dict[str, bool], missing_values: dict[str, str], numeric_columns: list[str], date_columns: list[str], db, user: User) -> tuple[JobRecord, dict]:
    job_uuid = uuid.uuid4()
    job_id = str(job_uuid)
    job = JobRecord(job_id, record.file_id, "processing")
    db.add(ProcessingJob(
        id=job_uuid, file_id=uuid.UUID(record.file_id), user_id=user.id,
        status="processing", report={}, source_row_indices=[],
    ))
    db.commit()
    jobs[job_id] = job
    logger.info("cleaning_started file_id=%s job_id=%s", record.file_id, job_id)
    output: Path | None = None
    remote_paths: list[str] = []
    try:
        original = read_csv(str(record.path)); before = profile(original)
        options = {**operations, "missing_values": missing_values, "numeric_columns": numeric_columns, "date_columns": date_columns}
        result, changes, warnings = clean_dataframe(original, options)
        job.source_row_indices = [int(index) for index in result.index]
        output = settings.processed_dir / f"{job_id}.csv"; result.to_csv(output, index=False)
        checked = read_csv(str(output))
        if list(result.columns) != list(checked.columns) or len(result) != len(checked):
            raise ValueError("Output validation did not preserve table structure.")
        after = profile(checked)
        report = {
            "file_id": record.file_id, "job_id": job_id,
            "before": {"rows": before["rows"], "columns": before["columns"], "missing_values": sum(before["missing_values"].values()), "duplicates": before["duplicate_rows"], "empty_rows": before["empty_rows"], "empty_columns": len(before["empty_columns"])},
            "after": {"rows": after["rows"], "columns": after["columns"], "missing_values": sum(after["missing_values"].values()), "duplicates": after["duplicate_rows"], "empty_rows": after["empty_rows"], "empty_columns": len(after["empty_columns"])},
            "changes": changes, "warnings": warnings,
            "approved_cleaning_plan": {"operations": operations, "missing_values": missing_values, "numeric_columns": numeric_columns, "date_columns": date_columns, "consent": True},
            "validation": {"csv_readable": True, "columns_preserved": list(result.columns) == list(checked.columns), "row_count_preserved_after_write": len(result) == len(checked), "original_preserved": record.path.exists()},
        }
        if record.workflow_mode == "clean_only":
            report["cleaning_summary"] = {
                "missing_before_by_column": before["missing_values"],
                "missing_after_by_column": after["missing_values"],
                "fixed_by_column": changes.get("missing_values_handling", {}),
                "rows_removed": changes.get("rows_removed", 0) + changes.get("rows_removed_for_missing_values", 0),
                "columns_removed": changes.get("columns_removed", 0),
                "duplicates_removed": changes.get("duplicates_removed", 0),
                "values_trimmed": changes.get("values_trimmed", 0),
            }
        else:
            report["analysis"] = {**before, "visualizations": build_charts(original, before)}
            report["after_analysis"] = {**after, "visualizations": build_charts(checked, after)}
            report["algorithm_guidance"] = _model_guidance(before)
        report = _json_compatible(report)
        report_path = settings.report_dir / f"{job_id}.json"
        report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        pdf_path = settings.report_dir / f"{job_id}.pdf"
        generate_pdf_report(pdf_path, filename=record.filename, report=report, analysis=record.analysis)

        job.output_storage_path = f"processed/{user.id}/{job_id}.csv"
        job.report_json_path = f"reports/{user.id}/{job_id}.json"
        job.report_pdf_path = f"reports/{user.id}/{job_id}.pdf"
        for local_path, remote_path, content_type in (
            (output, job.output_storage_path, "text/csv"),
            (report_path, job.report_json_path, "application/json"),
            (pdf_path, job.report_pdf_path, "application/pdf"),
        ):
            upload_to_supabase(local_path, remote_path, content_type)
            remote_paths.append(remote_path)

        record.cleaned_path = output
        record.latest_job_id = job_id
        job.output_path = output
        job.report = report
        job.status = "completed"
        job_row = db.get(ProcessingJob, job_uuid)
        file_row = db.get(FileAsset, uuid.UUID(record.file_id))
        job_row.status = job.status
        job_row.report = report
        job_row.output_storage_path = job.output_storage_path
        job_row.report_json_path = job.report_json_path
        job_row.report_pdf_path = job.report_pdf_path
        job_row.source_row_indices = job.source_row_indices
        file_row.latest_job_id = job_uuid
        db.commit()
    except Exception:
        job.status = "failed"; job.error = "Cleaning or validation failed."
        db.rollback()
        job_row = db.get(ProcessingJob, job_uuid)
        if job_row is not None:
            job_row.status = "failed"
            job_row.error = job.error
            db.commit()
        if remote_paths:
            try:
                delete_supabase_files(remote_paths)
            except Exception:
                logger.exception("cleaned_artifact_cleanup_failed job_id=%s", job_id)
        if output is not None:
            output.unlink(missing_ok=True)
        logger.exception("cleaning_failed job_id=%s", job_id)
        raise
    logger.info("cleaning_completed job_id=%s", job_id)
    return job, report


@app.get("/api/v1/health", tags=["health"])
def health(): return {"status": "ok", "service": "the-sweep"}

@app.post(
    "/api/v1/source/check",
    tags=["source verification"],
    summary="Analyze CSV government provenance",
)
async def check_csv_source(
    file: UploadFile = File(...),
):
    filename = (
        file.filename or "upload.csv"
    ).replace("\\", "/").rsplit("/", 1)[-1]

    if Path(filename).suffix.lower() != ".csv":
        raise api_error(
            400,
            "INVALID_FILE_TYPE",
            "Only .csv files are accepted.",
        )

    content = await file.read()

    if not content:
        raise api_error(
            400,
            "EMPTY_CSV",
            "The uploaded CSV is empty.",
        )

    if len(content) > settings.max_file_size_mb * 1024 * 1024:
        raise api_error(
            413,
            "FILE_TOO_LARGE",
            "The uploaded CSV exceeds the configured size limit.",
        )

    verification = verify_csv_source(
        content,
        filename=filename,
    )

    return {
        "filename": filename,
        "source_verification": verification,

        # Only completely unverified datasets
        # require the existing confirmation popup.
        "requires_confirmation": (
            verification["status"] == "unverified"
        ),
    }
@app.post("/api/v1/files/upload", tags=["files"], summary="Upload a CSV")
async def upload(user: CurrentUser, db: DbDep, file: UploadFile = File(...), mode: Literal["automatic", "clean_only", "analysis_only"] = Form("automatic")):
    logger.info("upload_started")
    filename = (file.filename or "upload.csv").replace("\\", "/").rsplit("/", 1)[-1]
    if Path(filename).suffix.lower() != ".csv":
        raise api_error(400, "INVALID_FILE_TYPE", "Only .csv files are accepted.")
    file_id = str(uuid.uuid4()); path = settings.upload_dir / f"{file_id}.csv"; size = 0
    storage_path = f"raw/{user.id}/{file_id}.csv"
    stored_object = False
    try:
        with path.open("wb") as target:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_file_size_mb * 1024 * 1024: raise api_error(413, "FILE_TOO_LARGE", "The uploaded file exceeds the configured size limit.")
                target.write(chunk)
        if size == 0: raise api_error(400, "EMPTY_CSV", "The uploaded CSV is empty.")
        try: source_frame = read_csv(str(path))
        except Exception as exc: raise api_error(400, "INVALID_CSV", "The uploaded file could not be parsed as a CSV.") from exc
        analysis = profile(source_frame)
<<<<<<< HEAD
        # Reuse the already-parsed DataFrame instead of re-reading and re-parsing the CSV.
        verification = verify_csv_source_from_frame(
            source_frame,
            filename=filename,
        )
=======
        verification = verify_csv_source(
                    path.read_bytes(),
                    filename=filename,
                )

>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        analysis["provenance"] = verification
        intelligence = build_data_intelligence(
            source_frame,
            filename=filename,
<<<<<<< HEAD
            analysis=analysis,
=======
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        )
        analysis["data_intelligence"] = intelligence
        cleaning_plan = {}
        if mode != "clean_only":
            analysis["visualizations"] = build_charts(source_frame, analysis)
        if mode == "clean_only":
<<<<<<< HEAD
            full_analysis = analysis
            analysis = {key: full_analysis[key] for key in ("rows", "columns", "missing_values", "duplicate_rows", "empty_rows", "empty_columns")}
            cleaning_plan = _propose_cleaning_plan(source_frame, full_analysis, intelligence=intelligence)
        elif mode == "automatic":
            cleaning_plan = _propose_cleaning_plan(source_frame, analysis, intelligence=intelligence)
=======
            analysis = {key: analysis[key] for key in ("rows", "columns", "missing_values", "duplicate_rows", "empty_rows", "empty_columns")}
            cleaning_plan = _propose_cleaning_plan(source_frame, profile(source_frame))
        elif mode == "automatic":
            cleaning_plan = _propose_cleaning_plan(source_frame, analysis)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
        upload_to_supabase(path, storage_path)
        stored_object = True
        record = FileRecord(file_id, filename, size, path, storage_path=storage_path, analysis=analysis, cleaning_plan=cleaning_plan, workflow_mode=mode)
        db.add(FileAsset(
            id=uuid.UUID(file_id), user_id=user.id, filename=filename, size=size,
            workflow_mode=mode, storage_path=storage_path, analysis=_json_compatible(analysis),
            cleaning_plan=_json_compatible(cleaning_plan), model_plan={},
        ))
        try:
            db.commit()
        except Exception:
            db.rollback()
            delete_supabase_files([storage_path])
            raise
        files[file_id] = record
        _retain_latest_files(db, user.id)
        logger.info("upload_completed file_id=%s size=%s", file_id, size)
        status = "analyzed" if mode == "analysis_only" else "awaiting_consent"
        return {"file_id": file_id, 
                "filename": filename,
                "size": size, "mode": mode,
                "status": status,
                "analysis": analysis,
                "cleaning_plan": record.cleaning_plan or None}  
    except Exception:
        if file_id not in files:
            path.unlink(missing_ok=True)
            if stored_object:
                try:
                    delete_supabase_files([storage_path])
                except Exception:
                    logger.exception("orphan_upload_cleanup_failed file_id=%s", file_id)
        raise

@app.get("/api/v1/files/{file_id}", tags=["files"])
def file_info(file_id: str, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)
    status = "cleaned" if record.cleaned_path else ("analyzed" if record.workflow_mode == "analysis_only" else "awaiting_consent")
    return {"file_id": record.file_id, "filename": record.filename, "size": record.size, "mode": record.workflow_mode, "status": status}


@app.post("/api/v1/files/{file_id}/analyze", tags=["analysis"])
def analyze(file_id: str, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user); logger.info("analysis_started file_id=%s", file_id)
    result = dict(record.analysis); result["file_id"] = file_id
    logger.info("analysis_completed file_id=%s", file_id); return result


@app.get("/api/v1/files/{file_id}/analysis", tags=["analysis"], summary="Get the upload analysis and proposed consent plan")
def get_analysis(file_id: str, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)
    return {"file_id": file_id, "analysis": record.analysis, "cleaning_plan": record.cleaning_plan}


@app.get("/api/v1/llm/status", tags=["AskLLM"])
def askllm_status():
    configured = bool(settings.groq_api_key.strip())
    return {"configured": configured, "provider": "Groq" if configured else None}


@app.post("/api/v1/files/{file_id}/ask", tags=["AskLLM"], summary="Ask a question about an uploaded CSV")
async def ask_file(file_id: str, request: AskLLMRequest, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)
    api_key = settings.groq_api_key.strip()
    model = settings.groq_model
    if not api_key:
        raise api_error(503, "ASKLLM_NOT_CONFIGURED", "AskLLM is not configured yet. Add GROQ_API_KEY to the backend .env file and restart the backend.")

    try:
        frame = read_csv(str(record.path))
        result = await answer_csv_question(
            frame,
            request.question.strip(),
            [message.model_dump() for message in request.history],
            api_key,
            model,
        )
    except RuntimeError as exc:
        raise api_error(502, "ASKLLM_REQUEST_FAILED", str(exc)) from exc

    return result


@app.get(
    "/api/v1/files/{file_id}/intelligence",
    tags=["intelligence"],
    summary="Get advanced dataset intelligence",
)
def dataset_intelligence(file_id: str, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)

    frame = read_csv(str(record.path))

    intelligence = build_data_intelligence(
        frame,
        filename=record.filename,
    )

    return {
        "file_id": file_id,
        "filename": record.filename,
        "intelligence": intelligence,
        "provenance": record.analysis.get(
            "provenance",
            {},
        ),
    }
@app.get(
    "/api/v1/files/{file_id}/provenance",
    tags=["source verification"],
    summary="Get dataset provenance assessment",
)
def dataset_provenance(file_id: str, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)

    return {
        "file_id": file_id,
        "filename": record.filename,
        "provenance": record.analysis.get(
            "provenance",
            {},
        ),
    }

@app.post("/api/v1/files/{file_id}/model-plan", tags=["model-planning"], summary="Build a user-selected X/Y modeling plan")
def model_plan(file_id: str, request: ModelPlanRequest, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)
    if record.workflow_mode == "clean_only":
        raise api_error(409, "MODE_NOT_AVAILABLE", "Model planning is not available in clean_only mode. Upload with automatic or analysis_only mode.")
    full_analysis = profile(read_csv(str(record.path)))
    plan = _create_model_plan(full_analysis, request)
    record.model_plan = plan
    file_row = db.get(FileAsset, uuid.UUID(file_id))
    file_row.model_plan = _json_compatible(plan)
    db.commit()
    return plan


@app.post("/api/v1/files/{file_id}/clean", tags=["cleaning"], summary="Clean a CSV after explicit consent")
def clean(file_id: str, request: CleaningRequest, user: CurrentUser, db: DbDep):
    record = get_file(file_id, db, user)
    if record.workflow_mode == "analysis_only":
        raise api_error(409, "CLEANING_NOT_AVAILABLE", "This file was uploaded in analysis_only mode.")
    if not request.consent:
        raise api_error(403, "CONSENT_REQUIRED", "Set consent=true after reviewing the proposed cleaning plan.")
    allowed_operations = {"remove_empty_rows", "remove_empty_columns", "remove_duplicates", "trim_whitespace", "normalize_column_names", "protect_formula_injection"}
    operations = {item["id"]: item["recommended"] for item in record.cleaning_plan.get("operations", [])}
    if request.operations:
        unknown = set(request.operations) - allowed_operations
        if unknown: raise api_error(422, "INVALID_CLEANING_OPTIONS", f"Unknown cleaning operation: {sorted(unknown)[0]}.")
        operations.update(request.operations)
    original = read_csv(str(record.path))
    normalize_columns = operations.get("normalize_column_names", True)
    normalized_names = _normalized_column_names([str(column) for column in original.columns])
    source_by_normalized = dict(zip(normalized_names, [str(column) for column in original.columns]))
    missing_values = automatic_missing_value_rules(original)
    numeric_columns = list(request.numeric_columns)
    date_columns = list(request.date_columns)
    if len(set(numeric_columns)) != len(numeric_columns) or len(set(date_columns)) != len(date_columns):
        raise api_error(422, "INVALID_CLEANING_OPTIONS", "Conversion column selections must not contain duplicates.")
    if set(numeric_columns) & set(date_columns):
        raise api_error(422, "INVALID_CLEANING_OPTIONS", "A column cannot be selected for both numeric and date conversion.")
    available_conversions = record.cleaning_plan.get("type_conversions", {})
    allowed_numeric = {item["column"] for item in available_conversions.get("numeric_candidates", [])}
    allowed_dates = {item["column"] for item in available_conversions.get("date_candidates", [])}
    if set(numeric_columns) - allowed_numeric:
        raise api_error(422, "INVALID_CLEANING_OPTIONS", "A selected numeric conversion column was not suggested or does not exist.")
    if set(date_columns) - allowed_dates:
        raise api_error(422, "INVALID_CLEANING_OPTIONS", "A selected date conversion column was not suggested or does not exist.")
    if not normalize_columns:
        missing_values = {source_by_normalized.get(key, key): value for key, value in missing_values.items()}
        numeric_columns = [source_by_normalized.get(key, key) for key in numeric_columns]
        date_columns = [source_by_normalized.get(key, key) for key in date_columns]
    for column in numeric_columns:
        normalized_key = column if normalize_columns else _normalized_column_name(column)
        if request.missing_values is None or normalized_key not in request.missing_values:
            missing_values[column] = "median"
    if request.missing_values is not None:
        allowed_columns = {item["column"] for item in record.cleaning_plan.get("missing_values", [])}
        unknown_columns = set(request.missing_values) - allowed_columns
        if unknown_columns: raise api_error(422, "INVALID_CLEANING_OPTIONS", f"Unknown missing-value column: {sorted(unknown_columns)[0]}.")
        for strategy in request.missing_values.values():
            if strategy not in {"median", "mean", "mode", "keep", "drop_rows"} and not strategy.startswith("fill:"):
                raise api_error(422, "INVALID_CLEANING_OPTIONS", f"Unsupported missing-value strategy: {strategy}.")
        overrides = request.missing_values
        if not normalize_columns:
            overrides = {source_by_normalized.get(key, key): value for key, value in overrides.items()}
        missing_values.update(overrides)
    try:
        job, report = _run_cleaning(record, operations=operations, missing_values=missing_values, numeric_columns=numeric_columns, date_columns=date_columns, db=db, user=user)
    except Exception as exc:
        raise api_error(422, "CLEANING_FAILED", "Cleaning or validation failed.") from exc
    return {"job_id": job.job_id, "file_id": file_id, "status": job.status, "report": report}


@app.get("/api/v1/jobs/{job_id}", tags=["jobs"])
def job_status(job_id: str, user: CurrentUser, db: DbDep):
    job = get_job(job_id, db, user)
    return {"job_id": job_id, "file_id": job.file_id, "status": job.status, "error": job.error}


@app.get("/api/v1/jobs/{job_id}/report", tags=["jobs"])
def job_report(job_id: str, user: CurrentUser, db: DbDep):
    job = get_job(job_id, db, user)
    return job.report


@app.get("/api/v1/jobs/{job_id}/preview", tags=["jobs"], summary="Compare matching original and cleaned rows")
def job_preview(job_id: str, user: CurrentUser, db: DbDep, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
    job = get_job(job_id, db, user)
    if job.output_path is None or not job.output_path.exists():
        raise api_error(404, "FILE_NOT_FOUND", "The cleaned result is not available.")
    record = get_file(job.file_id, db, user)
    original = read_csv(str(record.path)); cleaned = read_csv(str(job.output_path))
    start = (page - 1) * page_size; end = min(len(cleaned), start + page_size)
    report = job.report or {}
    audit = report.get("changes", {}).get("audit_trail", [])
    renamed = {event["after"]: event["before"] for event in audit if event.get("action") == "rename_column"}
    comparison = []
    for output_index in range(start, end):
        source_index = job.source_row_indices[output_index]
        before = original.iloc[source_index]
        after = cleaned.iloc[output_index]
        changes = []
        for column in cleaned.columns:
            source_column = renamed.get(str(column), str(column))
            before_value = before.get(source_column)
            after_value = after.get(column)
            if not _same_value(before_value, after_value):
                changes.append({"column_before": source_column, "column_after": str(column), "before": _json_safe(before_value), "after": _json_safe(after_value)})
        comparison.append({"source_row": source_index, "before": {str(key): _json_safe(value) for key, value in before.items()},
                           "after": {str(key): _json_safe(value) for key, value in after.items()}, "changed_cells": changes})
    removed = [event for event in audit if event.get("action") in {"remove_empty_row", "remove_duplicate_row", "drop_row_for_missing_value"}]
    return {"page": page, "page_size": page_size, "total_cleaned_rows": len(cleaned),
            "comparison_rows": comparison, "removed_rows_sample": removed[:100],
            "removed_rows_total": report.get("changes", {}).get("rows_removed", 0) + report.get("changes", {}).get("duplicates_removed", 0) + report.get("changes", {}).get("rows_removed_for_missing_values", 0),
            "audit_events_total": report.get("changes", {}).get("audit_events_total", len(audit)),
            "audit_events_truncated": report.get("changes", {}).get("audit_events_truncated", 0),
            "note": "Comparison rows are matched by their original zero-based CSV data-row index. Removed rows appear in removed_rows_sample."}


@app.get(
    "/api/v1/jobs/{job_id}/report/download",
    tags=["jobs"],
)
def report_download(job_id: str, user: CurrentUser, db: DbDep):
    job = get_job(job_id, db, user)
    if not job.report_pdf_path:
        raise api_error(404, "JOB_NOT_FOUND", "The report is not available.")
    pdf_path = _materialize_storage(
        job.report_pdf_path,
        settings.report_dir / f"{job_id}.pdf",
    )
    if pdf_path is None:
        raise api_error(404, "JOB_NOT_FOUND", "The report is not available.")

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=(
            f"the-sweep-report-{job_id}.pdf"
        ),
    )


@app.get("/api/v1/files/{file_id}/preview", tags=["files"])
def preview(file_id: str, user: CurrentUser, db: DbDep, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), cleaned: bool = False):
    record = get_file(file_id, db, user); path = record.cleaned_path if cleaned else record.path
    if cleaned and path is None: raise api_error(404, "FILE_NOT_FOUND", "No cleaned result is available for this file.")
    frame = read_csv(str(path)); start = (page - 1) * page_size
    return {"page": page, "page_size": page_size, "total_rows": len(frame), "columns": list(frame.columns), "rows": frame.iloc[start:start + page_size].astype(object).where(pd.notna(frame.iloc[start:start + page_size]), None).to_dict(orient="records")}


@app.get("/api/v1/jobs/{job_id}/download", tags=["jobs"])
def download(job_id: str, user: CurrentUser, db: DbDep):
    job = get_job(job_id, db, user)
    record = get_file(job.file_id, db, user)
    if not job.output_path or not job.output_path.exists(): raise api_error(404, "FILE_NOT_FOUND", "The cleaned CSV is not available.")
    logger.info("download_requested job_id=%s", job_id)
    return FileResponse(job.output_path, media_type="text/csv", filename=f"cleaned-{Path(record.filename).name}")

# activate venv for Windows PowerShell -> from project root, run:
# .\.venv\Scripts\Activate.ps1

#run backend 
# python -m uvicorn app.main:app --reload

# cd frontend
# npm install
# npm run dev

# cd backend
# uv venv --python 3.13 .venv
# uv pip install --python .venv\Scripts\python.exe -r requirements.txt
# uvicorn app.main:app --reload
# Set-Location .\backend
# uv venv --python 3.13 .venv
# uv pip install --python .venv\Scripts\python.exe -r requirements.txt
# cd "C:\Users\monda\Downloads\The Sweepv2\backend"
# .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

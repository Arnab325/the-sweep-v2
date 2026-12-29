from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class FileRecord:
    file_id: str
    filename: str
    size: int
    path: Path
    storage_path: str | None = None
    cleaned_path: Path | None = None
    analysis: dict[str, Any] = field(default_factory=dict)
    cleaning_plan: dict[str, Any] = field(default_factory=dict)
    workflow_mode: str = "automatic"
    model_plan: dict[str, Any] = field(default_factory=dict)
    source_verification: dict | None = None


@dataclass
class JobRecord:
    job_id: str
    file_id: str
    status: str = "pending"
    report: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    output_path: Path | None = None
    source_row_indices: list[int] = field(default_factory=list)


files: dict[str, FileRecord] = {}
jobs: dict[str, JobRecord] = {}

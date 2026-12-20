"""File upload handling for CSV and Excel agricultural datasets."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd

from config import SETTINGS

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails format, size, or parsing checks."""


def _get_stream_size_bytes(file_obj: BinaryIO | Path | str) -> int:
    if isinstance(file_obj, (str, Path)):
        return Path(file_obj).stat().st_size
    size_attr = getattr(file_obj, "size", None)
    if size_attr is not None:
        return int(size_attr)
    pos = file_obj.tell()
    file_obj.seek(0, io.SEEK_END)
    size = file_obj.tell()
    file_obj.seek(pos)
    return int(size)


def load_uploaded_file(
    file_obj: BinaryIO | Path | str,
    file_name: str | None = None,
    max_size_mb: int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a CSV or Excel file safely and return its DataFrame plus file metadata."""
    resolved_name = file_name or (Path(file_obj).name if isinstance(file_obj, (str, Path)) else "")
    ext = Path(resolved_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: .csv, .xlsx, .xls."
        )

    limit_mb = max_size_mb if max_size_mb is not None else SETTINGS.max_upload_mb
    size_bytes = _get_stream_size_bytes(file_obj)
    if size_bytes == 0:
        raise UploadValidationError("The uploaded file is empty (0 bytes).")
    if size_bytes > limit_mb * 1024 * 1024:
        raise UploadValidationError(
            f"File exceeds maximum allowed size of {limit_mb} MB."
        )

    try:
        if ext == ".csv":
            if isinstance(file_obj, (str, Path)):
                try:
                    df = pd.read_csv(file_obj, encoding="utf-8-sig")
                except UnicodeDecodeError:
                    df = pd.read_csv(file_obj, encoding="latin-1")
            else:
                raw_bytes = file_obj.read()
                file_obj.seek(0)
                try:
                    df = pd.read_csv(io.BytesIO(raw_bytes), encoding="utf-8-sig")
                except UnicodeDecodeError:
                    df = pd.read_csv(io.BytesIO(raw_bytes), encoding="latin-1")
        else:
            if not isinstance(file_obj, (str, Path)):
                file_obj.seek(0)
            df = pd.read_excel(file_obj, engine="openpyxl" if ext == ".xlsx" else None)
    except Exception as exc:
        raise UploadValidationError(f"Could not parse '{resolved_name}': {exc}") from exc

    if df.empty or len(df.columns) == 0:
        raise UploadValidationError("Uploaded dataset contains no rows or columns.")

    metadata: dict[str, Any] = {
        "file_name": resolved_name,
        "extension": ext,
        "file_size_kb": round(size_bytes / 1024.0, 2),
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": list(df.columns),
        "dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items()},
    }
    return df, metadata

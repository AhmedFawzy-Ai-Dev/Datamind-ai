"""CSV ingestion: validation, encoding detection, load into a DataFrame."""

from __future__ import annotations

import io

import pandas as pd


class IngestionError(ValueError):
    """Raised when an uploaded file cannot be safely ingested."""


_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1")


def load_csv(data: bytes, *, max_size_mb: int = 50) -> pd.DataFrame:
    if not data:
        raise IngestionError("Uploaded file is empty.")
    size_mb = len(data) / (1024 * 1024)
    if size_mb > max_size_mb:
        raise IngestionError(f"File is {size_mb:.1f} MB; limit is {max_size_mb} MB.")

    last_err: Exception | None = None
    for enc in _ENCODINGS:
        try:
            df = pd.read_csv(io.BytesIO(data), encoding=enc)
            break
        except UnicodeDecodeError as exc:
            last_err = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise IngestionError("CSV contains no parseable data.") from exc
        except pd.errors.ParserError as exc:
            raise IngestionError(f"CSV is malformed: {exc}") from exc
    else:
        raise IngestionError(f"Could not decode file with supported encodings: {last_err}")

    if df.shape[1] == 0:
        raise IngestionError("CSV has no columns.")

    # Attempt lightweight date parsing on object columns that look like dates.
    for col in df.columns:
        if df[col].dtype == "object":
            parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
            if parsed.notna().mean() >= 0.9 and df[col].notna().any():
                df[col] = parsed

    df.columns = [str(c).strip() for c in df.columns]
    return df

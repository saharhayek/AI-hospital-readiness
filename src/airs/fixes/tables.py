"""Small, dependency-light helpers to read, locate and write rows in CSV / JSON / SQLite sources.

Everything here works on text (``dtype=str``) so that a fix only changes the cells it is meant
to change: untouched cells are written back byte-for-byte as they were read.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

BACKUP_ROOT = Path("data/backups")
ENCODINGS = ("utf-8", "cp1252", "latin-1")


# ---------------------------------------------------------------- backups
def backup(path: str | Path, root: Path | None = None) -> str:
    """Copy `path` to data/backups/<timestamp>/<name> and return the backup path.

    Every fix calls this *before* writing, so the original can always be restored."""
    src = Path(path)
    dest_dir = Path(root or BACKUP_ROOT) / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    shutil.copy2(src, dest)
    return str(dest)


def restore(backup_path: str, original_path: str) -> None:
    """Put a backed-up file back in place (used by the Undo button)."""
    shutil.copy2(backup_path, original_path)


# ---------------------------------------------------------------- text I/O
def read_text(path: str | Path) -> tuple[str, str]:
    """Read a text file, trying UTF-8 first then Windows encodings. Returns (text, encoding)."""
    raw = Path(path).read_bytes()
    for enc in ENCODINGS:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


def read_csv_text(path: str | Path) -> tuple[pd.DataFrame, str]:
    """CSV as all-string DataFrame (empty cells are ''). Returns (df, encoding).

    The encoding string also remembers the file's line ending ("utf-8|crlf") so the file is
    written back exactly the same way."""
    text, enc = read_text(path)
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=enc)
    return df, f"{enc}|{'crlf' if chr(13) + chr(10) in text[:5000] else 'lf'}"


def write_csv_text(path: str | Path, df: pd.DataFrame, encoding: str) -> None:
    enc, _, eol = encoding.partition("|")
    df.to_csv(path, index=False, encoding=enc, lineterminator="\r\n" if eol == "crlf" else "\n")


def read_json_records(path: str | Path) -> tuple[list, str]:
    text, enc = read_text(path)
    data = json.loads(text)
    return (data if isinstance(data, list) else [data]), enc


def write_json_records(path: str | Path, records: list, encoding: str) -> None:
    Path(path).write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding=encoding)


def sqlite_tables(path: str | Path) -> dict[str, list[str]]:
    con = sqlite3.connect(path)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {t: [c[1] for c in con.execute(f'PRAGMA table_info("{t}")')] for t in names}
    finally:
        con.close()


def read_sqlite_table(path: str | Path, table: str) -> pd.DataFrame:
    """Table with its rowid kept as the index (so rows can be pointed at and updated)."""
    con = sqlite3.connect(path)
    try:
        df = pd.read_sql(f'SELECT rowid AS __rowid__, * FROM "{table}"', con)
    finally:
        con.close()
    return df.set_index("__rowid__")


# ---------------------------------------------------------------- loading any source
def kind_of(path: str | Path) -> str:
    return {".csv": "csv", ".json": "json", ".db": "sqlite", ".sqlite": "sqlite",
            ".pdf": "pdf"}.get(Path(path).suffix.lower(), "unknown")


def load(path: str | Path, table: str | None = None) -> pd.DataFrame | None:
    """Any tabular source as a DataFrame. Empty cells are NaN, values keep their text form."""
    k = kind_of(path)
    try:
        if k == "csv":
            df, _ = read_csv_text(path)
            return df.replace("", pd.NA)
        if k == "json":
            recs, _ = read_json_records(path)
            return pd.DataFrame(recs)
        if k == "sqlite" and table:
            return read_sqlite_table(path, table)
    except Exception:
        return None
    return None


def row_label(kind: str, index) -> int:
    """Row number a person would see: spreadsheet row for CSV (header is row 1),
    record number for JSON, internal row number for SQLite."""
    if kind == "csv":
        return int(index) + 2
    if kind == "json":
        return int(index) + 1
    return int(index)


def find_file(folder: str | Path, source_id: str) -> Path | None:
    """Map a finding's source_id (file stem, or file name for PDFs) to the file on disk."""
    folder = Path(folder)
    if not folder.exists():
        return None
    for p in sorted(folder.rglob("*")):
        if p.is_file() and (p.stem == source_id or p.name == source_id):
            return p
    return None


# ---------------------------------------------------------------- locating problems
def table_for_columns(path: str | Path, columns) -> str | None:
    """SQLite: which table has exactly (or at least) these columns."""
    cols = set(columns)
    tables = sqlite_tables(path)
    for t, tc in tables.items():
        if set(tc) == cols:
            return t
    for t, tc in tables.items():
        if cols and cols <= set(tc):
            return t
    return None


def missing_rows(df: pd.DataFrame, column: str) -> list:
    return [i for i, v in df[column].items() if pd.isna(v) or str(v).strip() == ""]


def duplicate_rows(df: pd.DataFrame) -> list:
    """Indexes of rows that repeat an earlier row exactly."""
    d = df.astype(str)
    return [i for i, dup in d.duplicated(keep="first").items() if dup]


def negative_rows(df: pd.DataFrame, column: str) -> list:
    num = pd.to_numeric(df[column], errors="coerce")
    return [i for i, v in num.items() if pd.notna(v) and v < 0]


def slash_date_rows(df: pd.DataFrame, column: str) -> list:
    return [i for i, v in df[column].items() if pd.notna(v) and "/" in str(v)[:10]]


def _plain(v):
    """numpy / pandas scalars -> plain Python values (JSON- and display-friendly)."""
    if v is None or (not isinstance(v, (list, dict)) and pd.isna(v)):
        return None
    return v.item() if hasattr(v, "item") else v


def preview(df: pd.DataFrame, rows: list, kind: str, columns: list | None = None, limit: int = 5) -> list[dict]:
    """A few affected rows as plain dicts, with a human row number first."""
    out = []
    for i in rows[:limit]:
        r = df.loc[i]
        cols = columns or list(df.columns)
        item = {"row": row_label(kind, i)}
        item.update({c: _plain(r[c]) for c in cols if c in r.index})
        out.append(item)
    return out

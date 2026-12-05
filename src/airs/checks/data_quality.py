import pandas as pd, sqlite3, json
from pathlib import Path
from airs.models import Finding, DataSource

def _load_df(source: DataSource) -> pd.DataFrame | None:
    try:
        if source.source_type == "csv":
            return pd.read_csv(source.file_path)
        if source.source_type == "sqlite":
            con = sqlite3.connect(source.file_path)
            tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            if not tables: return None
            df = pd.read_sql(f"SELECT * FROM {tables[0]}", con)
            con.close()
            return df
        if source.source_type == "json":
            data = json.loads(Path(source.file_path).read_text())
            return pd.DataFrame(data) if isinstance(data, list) else None
    except Exception:
        return None

def _load_dfs(source: DataSource) -> list[pd.DataFrame]:
    """All tables of a source (SQLite can hold several); other types yield at most one."""
    if source.source_type == "sqlite":
        try:
            con = sqlite3.connect(source.file_path)
            try:
                tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                return [pd.read_sql(f'SELECT * FROM "{t}"', con) for t in tables]
            finally:
                con.close()
        except Exception:
            return []
    df = _load_df(source)
    return [] if df is None else [df]

def check_completeness(df: pd.DataFrame, sid: str) -> Finding:
    missing = int(df.isna().sum().sum())
    rate = 1 - missing / df.size if df.size else 0
    return Finding(requirement_id="D01", source_id=sid,
                   # any missing cell is a finding: a table-wide average hides a few nulls in a small table
                   severity="high" if rate < 0.9 else "medium" if missing else "low",
                   message=f"Completeness {rate:.2%}",
                   evidence={"missing_cells": missing, "rate": round(rate, 4),
                             "per_column": df.isna().sum().to_dict()})

def check_uniqueness(df: pd.DataFrame, sid: str) -> Finding:
    dups = int(df.duplicated().sum())
    return Finding(requirement_id="D02", source_id=sid,
                   severity="medium" if dups else "low",
                   message=f"{dups} duplicate rows",
                   evidence={"duplicate_rows": dups})

def check_validity(df: pd.DataFrame, sid: str) -> Finding:
    issues = []
    df = df.copy()
    # mixed columns (e.g. lab VALUE with numbers and text) load as strings: coerce when mostly numeric
    for col in df.select_dtypes(exclude="number").columns:
        num = pd.to_numeric(df[col], errors="coerce")
        if num.notna().sum() and num.notna().mean() >= 0.5:
            df[col] = num
    for col in df.select_dtypes(include="number").columns:
        neg = (df[col] < 0).sum()
        if neg: issues.append({"column": col, "negative_values": int(neg)})
    return Finding(requirement_id="D04", source_id=sid,
                   severity="medium" if issues else "low",
                   message=f"{len(issues)} columns with suspicious values",
                   evidence={"issues": issues})

def check_consistency(df: pd.DataFrame, sid: str) -> Finding:
    date_cols = [c for c in df.columns if "date" in c.lower() or "birth" in c.lower()]
    inconsistent = []
    for c in date_cols:
        formats = df[c].dropna().astype(str).str[:10].str.contains("/").sum()
        dashed = df[c].dropna().astype(str).str[:10].str.contains("-").sum()
        if formats and dashed:
            inconsistent.append({"column": c, "slash": int(formats), "dash": int(dashed)})
    return Finding(requirement_id="D03", source_id=sid,
                   severity="medium" if inconsistent else "low",
                   message=f"{len(inconsistent)} date columns with mixed formats",
                   evidence={"mixed_date_formats": inconsistent})

def check_metadata(source: DataSource) -> Finding:
    has = bool(source.schema_information) and bool(source.metadata)
    return Finding(requirement_id="D06", source_id=source.source_id,
                   severity="low" if has else "medium",
                   message="Metadata present" if has else "Sparse metadata",
                   evidence={"has_schema": bool(source.schema_information),
                             "has_metadata": bool(source.metadata)})
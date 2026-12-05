import sqlite3
from pathlib import Path
from airs.ingestion import discover_sources
from airs.models import Finding, DataSource

def tool_discover_sources(folder: str) -> list[DataSource]:
    return discover_sources(folder)

def tool_check_accessibility(source: DataSource) -> Finding:
    ok = source.accessibility_status == "ok"
    return Finding(
        requirement_id="L01",
        source_id=source.source_id,
        severity="low" if ok else "high",
        message="Source readable" if ok else f"Source unreadable: {source.metadata.get('error','')}",
        evidence={"status": source.accessibility_status},
    )

def tool_inspect_schema(source: DataSource) -> Finding:
    has_schema = bool(source.schema_information)
    return Finding(
        requirement_id="L02",
        source_id=source.source_id,
        severity="low" if has_schema else "medium",
        message="Schema discoverable" if has_schema else "No schema could be inferred",
        evidence={"schema": source.schema_information},
    )

def tool_identify_relationships(sqlite_path: str) -> Finding:
    con = sqlite3.connect(sqlite_path)
    fks = []
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        for row in con.execute(f"PRAGMA foreign_key_list({t})"):
            fks.append({"from_table": t, "to_table": row[2], "from_col": row[3], "to_col": row[4]})
    # fallback: infer by column name
    inferred = []
    tables = {t: [c[1] for c in con.execute(f"PRAGMA table_info({t})")] 
              for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t, cols in tables.items():
        for c in cols:
            if c.upper() == "PATIENT" and t != "patients":
                inferred.append({"from_table": t, "from_col": c, "to_table": "patients", "to_col": "Id"})
    con.close()
    return Finding(
        requirement_id="L04",
        source_id=Path(sqlite_path).stem,
        severity="low",
        message=f"Found {len(fks)} declared FKs, {len(inferred)} inferred relationships",
        evidence={"declared": fks, "inferred": inferred},
    )

def tool_test_extraction(source: DataSource) -> Finding:
    try:
        if source.source_type == "csv":
            import pandas as pd
            pd.read_csv(source.file_path, nrows=1)
        elif source.source_type == "sqlite":
            con = sqlite3.connect(source.file_path)
            con.execute("SELECT 1").fetchall(); con.close()
        elif source.source_type == "json":
            import json
            json.loads(Path(source.file_path).read_text())
        return Finding(requirement_id="L05", source_id=source.source_id,
                       severity="low", message="Extraction OK",
                       evidence={"method": source.source_type})
    except Exception as e:
        return Finding(requirement_id="L05", source_id=source.source_id,
                       severity="high", message=f"Extraction failed: {e}",
                       evidence={"error": str(e)})
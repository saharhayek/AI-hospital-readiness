import pandas as pd, sqlite3, json
import pymupdf  # PyMuPDF
from pathlib import Path
from airs.models import DataSource

def _csv(path: Path) -> DataSource:
    try:
        df = pd.read_csv(path, nrows=5)
        full = pd.read_csv(path)
        return DataSource(
            source_id=path.stem, source_type="csv", file_path=str(path),
            modality="structured",
            schema_information={"columns": list(df.columns),
                                "dtypes": {c: str(t) for c, t in df.dtypes.items()}},
            metadata={"rows": len(full), "size_bytes": path.stat().st_size},
            accessibility_status="ok" if len(full) else "empty",
        )
    except Exception as e:
        return DataSource(source_id=path.stem, source_type="csv", file_path=str(path),
                          modality="structured", schema_information={}, metadata={"error": str(e)},
                          accessibility_status="unreadable")

def _sqlite(path: Path) -> DataSource:
    try:
        con = sqlite3.connect(path)
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        schema = {}
        for t in tables:
            cols = con.execute(f"PRAGMA table_info({t})").fetchall()
            schema[t] = [{"name": c[1], "type": c[2]} for c in cols]
        con.close()
        return DataSource(source_id=path.stem, source_type="sqlite", file_path=str(path),
                          modality="structured",
                          schema_information={"tables": schema},
                          metadata={"table_count": len(tables), "size_bytes": path.stat().st_size},
                          accessibility_status="ok" if tables else "empty")
    except Exception as e:
        return DataSource(source_id=path.stem, source_type="sqlite", file_path=str(path),
                          modality="structured", schema_information={}, metadata={"error": str(e)},
                          accessibility_status="unreadable")

def _json(path: Path) -> DataSource:
    try:
        data = json.loads(path.read_text())
        if isinstance(data, list) and data:
            keys = sorted({k for item in data if isinstance(item, dict) for k in item})
        elif isinstance(data, dict):
            keys = list(data.keys())
        else:
            keys = []
        return DataSource(source_id=path.stem, source_type="json", file_path=str(path),
                          modality="semi_structured",
                          schema_information={"top_level_keys": keys},
                          metadata={"records": len(data) if isinstance(data, list) else 1},
                          accessibility_status="ok" if keys else "empty")
    except Exception as e:
        return DataSource(source_id=path.stem, source_type="json", file_path=str(path),
                          modality="semi_structured", schema_information={}, metadata={"error": str(e)},
                          accessibility_status="unreadable")

def _pdf(path: Path) -> DataSource:
    try:
        doc = pymupdf.open(path)
        text = "\n".join(page.get_text() for page in doc)
        pages = doc.page_count
        doc.close()
        return DataSource(
            source_id=path.stem, source_type="pdf", file_path=str(path),
            modality="unstructured",
            schema_information={"pages": pages, "chars": len(text)},
            metadata={"preview": text[:300]},
            accessibility_status="ok" if text.strip() else "empty",
        )
    except Exception as e:
        return DataSource(source_id=path.stem, source_type="pdf", file_path=str(path),
                          modality="unstructured", schema_information={},
                          metadata={"error": str(e)}, accessibility_status="unreadable")

DISPATCH = {".csv": _csv, ".db": _sqlite, ".sqlite": _sqlite, ".json": _json, ".pdf": _pdf}

def load_source(path: str) -> DataSource:
    p = Path(path)
    fn = DISPATCH.get(p.suffix.lower())
    if fn is None:
        return DataSource(source_id=p.stem, source_type="unknown", file_path=str(p),
                          modality="structured", schema_information={}, metadata={},
                          accessibility_status="unreadable")
    return fn(p)

# Files that are ground truth for evaluation, never data sources.
EXCLUDE = {"error_manifest.json"}

def discover_sources(folder: str, recursive: bool = False) -> list[DataSource]:
    """List data sources in `folder`. With recursive=True, also scan subfolders (e.g. reports/)."""
    paths = Path(folder).rglob("*") if recursive else Path(folder).iterdir()
    return [load_source(str(p)) for p in sorted(paths)
            if p.is_file() and p.suffix.lower() in DISPATCH and p.name not in EXCLUDE]
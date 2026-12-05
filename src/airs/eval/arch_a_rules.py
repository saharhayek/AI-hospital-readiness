import pandas as pd, sqlite3, json
from pathlib import Path
from airs.eval.contract import DetectedIssue

def detect_rules(folder):
    out, f = [], Path(folder)
    for p in f.iterdir():
        name = p.name
        if p.suffix == ".csv":
            df = pd.read_csv(p)
            if df.isna().any().any(): out.append(DetectedIssue(requirement_id="D01", source=name))
            if df.duplicated().any(): out.append(DetectedIssue(requirement_id="D02", source=name))
            if (df.select_dtypes("number") < 0).any().any():
                out.append(DetectedIssue(requirement_id="D04", source=name))
        elif p.suffix in (".db", ".sqlite"):
            con = sqlite3.connect(p)
            for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                df = pd.read_sql(f"SELECT * FROM {t}", con)
                if df.isna().any().any(): out.append(DetectedIssue(requirement_id="D01", source=name))
                if df.duplicated().any(): out.append(DetectedIssue(requirement_id="D02", source=name))
            con.close()
        elif p.suffix == ".json" and name != "error_manifest.json":
            data = json.loads(p.read_text())
            if isinstance(data, list):
                fmts = {"/" in str(r.get("birth_date","")) for r in data}
                if len(fmts) > 1:
                    out.append(DetectedIssue(requirement_id="S03", source=name))
    return out
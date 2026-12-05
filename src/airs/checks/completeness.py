import pandas as pd
from pathlib import Path

def check_completeness(csv_path: str) -> dict:
    df = pd.read_csv(csv_path)
    missing = int(df.isna().sum().sum())
    dups = int(df.duplicated().sum())
    total_cells = df.size
    issues = []
    if missing: issues.append("D01")
    if dups: issues.append("D02")
    return {
        "source": Path(csv_path).name,
        "number_of_records": len(df),
        "number_of_columns": df.shape[1],
        "missing_values": missing,
        "duplicate_records": dups,
        "completeness_rate": round(1 - missing / total_cells, 4) if total_cells else 0.0,
        "issues_detected": issues,
    }
from airs.ingestion import discover_sources
from airs.checks.data_quality import (
    _load_dfs, check_completeness, check_uniqueness,
    check_validity, check_consistency, check_metadata,
)

def run_data_agent(folder: str) -> dict:
    sources = discover_sources(folder)
    findings = []
    for s in sources:
        findings.append(check_metadata(s))
        for df in _load_dfs(s):
            if df.empty: continue
            findings.append(check_completeness(df, s.source_id))
            findings.append(check_uniqueness(df, s.source_id))
            findings.append(check_validity(df, s.source_id))
            findings.append(check_consistency(df, s.source_id))
    return {
        "agent": "data_readiness",
        "sources": [s.source_id for s in sources],
        "findings": [f.model_dump() for f in findings],
    }
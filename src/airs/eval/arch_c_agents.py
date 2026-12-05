from pathlib import Path
from airs.agents.orchestrator import run_all
from airs.eval.contract import DetectedIssue

def detect_three_agents(folder):
    # findings carry the file stem as source_id; ground truth uses the full filename
    name_by_stem = {p.stem: p.name for p in Path(folder).iterdir() if p.is_file()}
    r = run_all(folder, use_llm=False)
    out = []
    for f in r["findings"]:
        if f["severity"] == "low": continue
        out.append(DetectedIssue(
            requirement_id=f["requirement_id"],
            source=name_by_stem.get(f["source_id"], f["source_id"]),
        ))
    return out

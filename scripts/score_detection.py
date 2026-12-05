import json
from pathlib import Path
from airs.agents import run_data_agent

manifest = json.loads(Path("data/hospital_corrupted/error_manifest.json").read_text())
expected = {e["id"] for e in manifest["injected"] if e["id"].startswith("D")}
report = run_data_agent("data/hospital_corrupted")
flagged = {f["requirement_id"] for f in report["findings"] if f["severity"] != "low"}
print("Expected D-pillar errors:", expected)
print("Flagged:", flagged)
print("Recall:", len(expected & flagged) / len(expected) if expected else 1.0)
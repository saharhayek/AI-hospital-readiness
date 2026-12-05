from pathlib import Path
from airs.agents import run_standardization_agent

def test_fhir_emitted():
    r = run_standardization_agent("data/hospital_corrupted")
    assert r["resources_emitted"]
    assert any(res["type"] == "Patient" and res["valid"] for res in r["resources_emitted"])
    assert Path("data/fhir_output").glob("Patient-*.json")
    # S03 was injected — agent should see it
    assert any(f["requirement_id"] == "S03" for f in r["findings"])
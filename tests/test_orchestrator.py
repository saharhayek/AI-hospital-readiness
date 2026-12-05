from airs.orchestrator import run_all

def test_end_to_end():
    r = run_all("data/hospital_corrupted")
    assert 0 <= r["scores"]["readiness_pct"] <= 100
    assert 0 <= r["scores"]["coverage_pct"] <= 100
    # at least one finding from each pillar
    pillars = {f["requirement_id"][0] for f in r["findings"]}
    assert {"L","D","S"}.issubset(pillars)
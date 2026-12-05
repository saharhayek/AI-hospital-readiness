from airs.agents import run_legacy_agent

def test_legacy_runs():
    r = run_legacy_agent("data/hospital_corrupted")
    assert len(r["sources"]) == 3
    assert any(f["requirement_id"] == "L04" for f in r["findings"])
    assert all(f["requirement_id"].startswith("L") for f in r["findings"])
from airs.agents import run_data_agent

def test_data_agent_flags_known_errors():
    r = run_data_agent("data/hospital_corrupted")
    rids = {f["requirement_id"] for f in r["findings"] if f["severity"] != "low"}
    assert "D02" in rids  # duplicates we injected
    assert "D04" in rids  # the -999
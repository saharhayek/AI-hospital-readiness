from airs.checks.completeness import check_completeness

def test_basic():
    r = check_completeness("data/sample/patients_tiny.csv")
    assert r["number_of_records"] == 4
    assert r["duplicate_records"] == 1
    assert r["missing_values"] == 2
    assert "D01" in r["issues_detected"]
    assert "D02" in r["issues_detected"]
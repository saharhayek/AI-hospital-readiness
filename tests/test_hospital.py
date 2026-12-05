from pathlib import Path
def test_hospital_built():
    for f in ["legacy_ehr.db", "lab_results.csv", "patient_records.json"]:
        assert (Path("data/hospital_corrupted")/f).exists()
    assert (Path("data/hospital_corrupted")/"error_manifest.json").exists()
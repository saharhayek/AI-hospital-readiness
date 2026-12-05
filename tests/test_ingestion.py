from airs.ingestion import load_source, discover_sources

def test_csv(): 
    s = load_source("data/hospital_corrupted/lab_results.csv")
    assert s.source_type == "csv" and s.accessibility_status == "ok"
    assert "columns" in s.schema_information

def test_sqlite():
    s = load_source("data/hospital_corrupted/legacy_ehr.db")
    assert s.source_type == "sqlite" and "patients" in s.schema_information["tables"]

def test_json():
    s = load_source("data/hospital_corrupted/patient_records.json")
    assert s.source_type == "json" and len(s.schema_information["top_level_keys"]) > 0

def test_discover():
    sources = discover_sources("data/hospital_corrupted")
    types = {s.source_type for s in sources}
    assert {"csv","sqlite","json"}.issubset(types)

def test_unknown():
    s = load_source("README.md")
    assert s.source_type == "unknown" and s.accessibility_status == "unreadable"
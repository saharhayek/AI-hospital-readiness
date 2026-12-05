from airs.agents.orchestrator import run_all
from airs.ui.plain import build_issues, to_plain


def test_plain_cards_have_no_jargon_and_point_to_rows():
    folder = "data/hospital_corrupted"
    issues = build_issues(run_all(folder)["findings"], folder, "en")
    assert issues
    for i in issues:
        for field in ("title", "why_it_matters", "where"):
            assert i[field]
        for jargon in ("D01", "D02", "D03", "D04", "S02", "S03", "FHIR", "Completeness"):
            assert jargon not in i["title"] and jargon not in i["why_it_matters"]
    kinds = {i["fix_action"]["kind"] for i in issues if i["fix_available"]}
    assert {"remove_duplicates", "blank_negative", "iso_dates", "fill_missing"} <= kinds
    dup = next(i for i in issues if i["requirement_ids"] == ["D02"])
    assert "lab_results.csv" in dup["where"] and dup["location"]["rows"]


def test_french_cards():
    folder = "data/hospital_corrupted"
    issues = build_issues(run_all(folder)["findings"], folder, "fr")
    assert any("copie exacte" in i["title"] for i in issues)


def test_to_plain_llm_fallback():
    unknown = {"requirement_id": "Z99", "source_id": "x", "severity": "high", "message": "odd thing",
               "evidence": {}, "explanation": {"summary": "LLM says hi", "impact": "", "confidence": 0.9}}
    p = to_plain(unknown)
    assert p["title"] == "odd thing" and p["why_it_matters"] == "LLM says hi" and not p["fix_available"]

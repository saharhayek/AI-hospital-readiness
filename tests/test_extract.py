from pathlib import Path
from airs.extract.clinical import extract_from_pdf

def test_extract_one():
    pdfs = list(Path("data/hospital_corrupted/reports").glob("*.pdf"))
    assert pdfs, "run scripts/generate_notes.py first"
    note = extract_from_pdf(str(pdfs[0]))
    assert note.patient_id and note.dob and note.diagnosis
    assert note.confidence >= 0.7
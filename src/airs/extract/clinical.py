import re, pymupdf
from pydantic import BaseModel

PID_RE = re.compile(r"PATIENT ID:\s*([A-Za-z0-9\-]+)")
DOB_RE = re.compile(r"DOB:\s*([0-9\-/]+)")
VISIT_RE = re.compile(r"DATE OF VISIT:\s*([0-9\-/]+)")
DX_RE = re.compile(r"Diagnosis:\s*(.+)")
BP_SYS_RE = re.compile(r"Systolic BP:\s*(\d+)\s*mmHg")
BP_DIA_RE = re.compile(r"Diastolic BP:\s*(\d+)\s*mmHg")
HR_RE = re.compile(r"Heart rate:\s*(\d+)\s*bpm")

class ExtractedNote(BaseModel):
    patient_id: str | None = None
    dob: str | None = None
    visit_date: str | None = None
    diagnosis: str | None = None
    bp_systolic: int | None = None
    bp_diastolic: int | None = None
    heart_rate: int | None = None
    source_pdf: str
    confidence: float = 0.0

def _one(regex, text):
    m = regex.search(text)
    return m.group(1).strip() if m else None

def extract_from_pdf(path: str) -> ExtractedNote:
    doc = pymupdf.open(path); text = "\n".join(p.get_text() for p in doc); doc.close()
    fields = {
        "patient_id": _one(PID_RE, text),
        "dob": _one(DOB_RE, text),
        "visit_date": _one(VISIT_RE, text),
        "diagnosis": _one(DX_RE, text),
        "bp_systolic": int(_one(BP_SYS_RE, text)) if _one(BP_SYS_RE, text) else None,
        "bp_diastolic": int(_one(BP_DIA_RE, text)) if _one(BP_DIA_RE, text) else None,
        "heart_rate": int(_one(HR_RE, text)) if _one(HR_RE, text) else None,
    }
    present = sum(1 for v in fields.values() if v is not None)
    return ExtractedNote(**fields, source_pdf=str(path), confidence=round(present/7, 2))
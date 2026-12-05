from fhir.resources.patient import Patient
from fhir.resources.observation import Observation
from fhir.resources.humanname import HumanName
from fhir.resources.codeableconcept import CodeableConcept
from fhir.resources.coding import Coding
from fhir.resources.quantity import Quantity
from fhir.resources.documentreference import DocumentReference
from fhir.resources.attachment import Attachment
import base64
from pathlib import Path
from airs.standardization.normalize import normalize_date, normalize_unit
from airs.ingestion.column_aliases import find

def patient_from_json_record(r: dict) -> Patient:
    k = r.keys()
    name_col, first_col, last_col = find(k, "name"), find(k, "first"), find(k, "last")
    if name_col:
        first, _, last = (r.get(name_col) or "").partition(" ")
    else:
        first, last = (r.get(first_col) or "") if first_col else "", (r.get(last_col) or "") if last_col else ""
    birth_col, gender_col = find(k, "birth_date"), find(k, "gender")
    birth = normalize_date(r.get(birth_col)) if birth_col else None
    return Patient(
        id=str(r[find(k, "patient_id")]).replace("_", "-"),  # KeyError if no id column: caller records it as invalid
        name=[HumanName(given=[first] if first else None, family=last or None)],
        gender={"M": "male", "H": "male", "F": "female"}.get(r.get(gender_col, "") if gender_col else "", "unknown"),
        birthDate=birth,
    )

def observation_from_lab_row(row: dict) -> Observation | None:
    k = row.keys()
    value_col, unit_col = find(k, "obs_value"), find(k, "obs_unit")
    code_col, date_col, pid_col = find(k, "obs_code"), find(k, "obs_date"), find(k, "patient_id")
    if not (value_col and pid_col):
        return None
    try:
        val = float(row.get(value_col))
    except Exception:
        return None
    unit, _ = normalize_unit((row.get(unit_col) if unit_col else "") or "")
    code = str(row.get(code_col, "unknown")) if code_col else "unknown"
    code_name = str(row.get("DESCRIPTION", code))[:60]
    return Observation(
        status="final",
        code=CodeableConcept(coding=[Coding(system="http://loinc.org", code=code, display=code_name)]),
        subject={"reference": f"Patient/{str(row[pid_col]).replace('_', '-')}"},
        effectiveDateTime=normalize_date(row.get(date_col)) if date_col else None,
        valueQuantity=Quantity(value=val, unit=unit, system="http://unitsofmeasure.org", code=unit),
    )


def document_reference_from_pdf(pdf_path: str, patient_id: str, visit_date: str) -> DocumentReference:
    data = Path(pdf_path).read_bytes()
    # DocumentReference.date is a FHIR instant: a bare date (YYYY-MM-DD) is not valid, so add a time
    instant = f"{visit_date}T00:00:00Z" if len(str(visit_date)) == 10 else visit_date
    return DocumentReference(
        status="current",
        subject={"reference": f"Patient/{str(patient_id).replace('_', '-')}"},
        date=instant,
        content=[{"attachment": Attachment(
            contentType="application/pdf",
            data=base64.b64encode(data).decode(),
            title=Path(pdf_path).name,
        )}],
    )

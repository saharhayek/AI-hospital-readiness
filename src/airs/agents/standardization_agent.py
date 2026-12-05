import pandas as pd, json, sqlite3
from pathlib import Path
from airs.ingestion import discover_sources, load_source
from airs.standardization.normalize import check_dates, check_units, normalize_date
from airs.standardization.fhir_emit import (
    patient_from_json_record, observation_from_lab_row, document_reference_from_pdf,
)
from airs.extract.clinical import extract_from_pdf
from airs.ingestion.column_aliases import ALIASES, find

DATE_ALIASES = set(ALIASES["obs_date"]) | set(ALIASES["birth_date"])

OUT = Path("data/fhir_output")


def _known_patient_ids(folder: str) -> set | None:
    """Patient ids in the hospital SQLite DB, or None if it can't be read (check is skipped)."""
    db = Path(folder) / "legacy_ehr.db"
    if not db.exists():
        return None
    try:
        con = sqlite3.connect(db)
        try:
            return {r[0] for r in con.execute("SELECT Id FROM patients")}
        finally:
            con.close()
    except sqlite3.Error:
        return None


def process_pdfs(folder: str, out: Path):
    findings, resources = [], []
    known = _known_patient_ids(folder)
    for p in sorted((Path(folder) / "reports").glob("*.pdf")):
        note = extract_from_pdf(str(p))
        if known is not None and note.patient_id and note.patient_id not in known:
            findings.append({"requirement_id": "D08", "source_id": p.name,
                             "severity": "high",
                             "message": f"PDF references unknown patient id {note.patient_id}",
                             "evidence": {"patient_id": note.patient_id}})
        sev = "low" if note.confidence >= 0.8 else "medium" if note.confidence >= 0.5 else "high"
        findings.append({"requirement_id": "D07", "source_id": p.name,
                         "severity": sev,
                         "message": f"Extracted {int(round(note.confidence * 7))}/7 fields",
                         "evidence": note.model_dump()})
        visit = normalize_date(note.visit_date) if note.visit_date else None
        if note.patient_id and visit:
            try:
                dref = document_reference_from_pdf(str(p), note.patient_id, visit)
                (out / f"DocumentReference-{p.stem}.json").write_text(dref.model_dump_json(indent=2))
                resources.append({"type": "DocumentReference", "id": p.stem, "valid": True})
            except Exception as e:
                resources.append({"type": "DocumentReference", "id": p.stem, "valid": False, "error": str(e)})
    return findings, resources

def run_standardization_agent(folder: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    sources = discover_sources(folder)
    findings, resources = [], []
    lab = None  # CSV source holding lab observations (found by column aliases, not by filename)

    # S02/S03 checks on CSV
    for s in sources:
        if s.source_type == "csv":
            df = pd.read_csv(s.file_path)
            for c in df.columns:
                if "date" in c.lower() or c in DATE_ALIASES:
                    findings.append(check_dates(df, c, s.source_id))
            unit_col = find(df.columns, "obs_unit")
            if unit_col:
                findings.append(check_units(df, unit_col, s.source_id))
            if lab is None and find(df.columns, "obs_value") and find(df.columns, "patient_id"):
                lab = s

    # FHIR Patient from JSON records
    patients_src = next((s for s in sources if s.source_type == "json"), None)
    if patients_src:
        records = json.loads(Path(patients_src.file_path).read_text())
        # S03: mixed date formats (e.g. dd/mm/yyyy next to yyyy-mm-dd)
        for c in sorted({k for r in records for k in r
                         if "date" in k.lower() or "birth" in k.lower() or k in DATE_ALIASES}):
            vals = [str(r[c]) for r in records if r.get(c)]
            slash = sum("/" in v for v in vals); dash = sum("-" in v for v in vals)
            mixed = bool(slash and dash)
            findings.append({
                "requirement_id": "S03", "source_id": patients_src.source_id,
                "severity": "medium" if mixed else "low",
                "message": f"Mixed date formats in '{c}'" if mixed else f"Consistent date format in '{c}'",
                "evidence": {"column": c, "slash": slash, "dash": dash},
            })
        for r in records:
            try:
                p = patient_from_json_record(r)
                (OUT/f"Patient-{p.id}.json").write_text(p.model_dump_json(indent=2))
                resources.append({"type":"Patient","id":p.id,"valid":True})
            except Exception as e:
                resources.append({"type":"Patient","id":r.get(find(r.keys(), "patient_id") or "patient_id"),"valid":False,"error":str(e)})

    # FHIR Observation from lab CSV (cap at 20 to keep it fast)
    if lab:
        for i, row in pd.read_csv(lab.file_path).head(20).iterrows():
            try:
                obs = observation_from_lab_row(row.to_dict())
                if obs:
                    fname = f"Observation-{i}.json"
                    (OUT/fname).write_text(obs.model_dump_json(indent=2))
                    resources.append({"type":"Observation","id":str(i),"valid":True})
            except Exception as e:
                resources.append({"type":"Observation","id":str(i),"valid":False,"error":str(e)})

    # Clinical-note PDFs in <folder>/reports/
    pdf_findings, pdf_resources = process_pdfs(folder, OUT)
    findings.extend(pdf_findings)
    resources.extend(pdf_resources)

    valid = sum(1 for r in resources if r["valid"])
    findings.append({
        "requirement_id": "S06", "source_id": "fhir_output",
        "severity": "low" if valid == len(resources) else "medium",
        "message": f"{valid}/{len(resources)} FHIR resources valid",
        "evidence": {"total": len(resources), "valid": valid},
    })

    return {
        "agent": "standardization",
        "findings": [f.model_dump() if hasattr(f,"model_dump") else f for f in findings],
        "resources_emitted": resources,
        "output_folder": str(OUT),
    }
from pydantic import BaseModel
from airs.llm.assist import ask_json
from airs.ingestion import discover_sources
from airs.eval.contract import DetectedIssue

class LLMReport(BaseModel):
    issues: list[DetectedIssue]

def detect_single_llm(folder):
    sources = discover_sources(folder)
    summary = [{"file": s.source_id, "type": s.source_type,
                "schema": s.schema_information,
                "rows": s.metadata.get("rows", s.metadata.get("records"))}
               for s in sources]
    prompt = (
        "You are a healthcare data QA agent. Given this folder inventory, list "
        "data-quality issues, each tagged with one id: D01 completeness, D02 duplicates, "
        "D03 consistency, D04 validity, S02 units, S03 dates, S06 FHIR. "
        'Return JSON { "issues": [{"requirement_id","source"}] }.\n'
        f"Inventory: {summary}"
    )
    r = ask_json(prompt, LLMReport, temperature=0.2)
    return r.issues if r else []
from pydantic import BaseModel, Field
from typing import Literal
from airs.llm.assist import ask_json

# (a) Plain-English explanation
class Explanation(BaseModel):
    summary: str
    impact: str
    confidence: float = Field(ge=0, le=1)

def explain_finding(finding: dict) -> Explanation | None:
    return ask_json(
        f"Explain this healthcare-data finding to a non-technical reader in 2 sentences. "
        f"Return JSON with fields: summary, impact, confidence (0-1).\n"
        f"Finding: {finding}",
        Explanation,
    )

# (b) Fix ranking
class RankedFix(BaseModel):
    requirement_id: str
    priority: int = Field(ge=1)
    reason: str

class Ranking(BaseModel):
    ranked: list[RankedFix]

def rank_fixes(findings: list[dict]) -> Ranking | None:
    failing = [f for f in findings if f["severity"] != "low"]
    if not failing: return Ranking(ranked=[])
    return ask_json(
        "Rank these failing requirements by business impact for making the dataset AI-ready. "
        "Return JSON { ranked: [{requirement_id, priority (1=highest), reason}] }.\n"
        f"Failing findings: {failing}",
        Ranking,
    )

# (c) Column mapping suggestion
class Mapping(BaseModel):
    source_column: str
    fhir_path: Literal[
        "Patient.identifier","Patient.name","Patient.birthDate","Patient.gender",
        "Observation.code","Observation.valueQuantity","Observation.effectiveDateTime",
        "unknown",
    ]
    confidence: float = Field(ge=0, le=1)

def suggest_mapping(column: str, sample_values: list) -> Mapping | None:
    return ask_json(
        "Map this unfamiliar column to a FHIR R4 path. If unsure, return 'unknown'.\n"
        f"Column: {column}\nSample values: {sample_values[:5]}\n"
        "Return JSON { source_column, fhir_path, confidence }.",
        Mapping,
    )
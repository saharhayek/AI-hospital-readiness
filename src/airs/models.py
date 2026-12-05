from pydantic import BaseModel
from typing import Literal, Any

class DataSource(BaseModel):
    source_id: str
    source_type: Literal["csv", "sqlite", "json", "pdf", "unknown"]
    file_path: str
    modality: Literal["structured", "semi_structured", "unstructured"]
    schema_information: dict[str, Any]
    metadata: dict[str, Any]
    accessibility_status: Literal["ok", "unreadable", "empty"]

class Finding(BaseModel):
    requirement_id: str
    source_id: str
    severity: Literal["low", "medium", "high"]
    message: str
    evidence: dict[str, Any]
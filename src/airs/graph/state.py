from typing import TypedDict, Annotated
from operator import add

class AIRSState(TypedDict, total=False):
    folder: str
    sources: list[dict]
    legacy_findings: Annotated[list[dict], add]
    data_findings: Annotated[list[dict], add]
    std_findings: Annotated[list[dict], add]
    pending_review: Annotated[list[dict], add]  # items needing a human call
    retries: int
    errors: Annotated[list[str], add]
    halted: bool
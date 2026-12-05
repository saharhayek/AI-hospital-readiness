from pydantic import BaseModel

class DetectedIssue(BaseModel):
    requirement_id: str
    source: str

def to_set(issues):
    return {(i.requirement_id, i.source) for i in issues}
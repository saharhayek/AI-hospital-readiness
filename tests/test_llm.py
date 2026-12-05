from airs.llm.assist import ask_json
from pydantic import BaseModel

class Shape(BaseModel):
    answer: str

def test_bad_model_returns_none(monkeypatch):
    import airs.llm.assist as a
    monkeypatch.setattr(a, "MODEL", "model-that-does-not-exist")
    assert a.ask_json("hi", Shape) is None
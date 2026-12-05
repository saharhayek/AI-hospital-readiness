import json, ollama
from pydantic import BaseModel, ValidationError
from typing import Type, TypeVar

MODEL = "llama3.2:3b"
T = TypeVar("T", bound=BaseModel)

SYSTEM = (
    "You are a healthcare data quality assistant. "
    "You MUST answer with a single JSON object matching the requested schema. "
    "No prose outside JSON. If unsure, set confidence < 0.5."
)

def ask_json(prompt: str, schema: Type[T], temperature: float = 0.1) -> T | None:
    try:
        resp = ollama.chat(
            model=MODEL,
            format="json",
            options={"temperature": temperature},
            messages=[{"role": "system", "content": SYSTEM},
                      {"role": "user", "content": prompt}],
        )
        raw = resp["message"]["content"]
        return schema.model_validate_json(raw)
    except (ValidationError, json.JSONDecodeError, Exception):
        return None  # LLM gets to fail silently; code decides what to do

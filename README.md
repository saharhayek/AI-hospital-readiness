# AI Ready System (AIRS)

**Local, reproducible assessment of healthcare data AI-readiness.**

> Point AIRS at a folder of healthcare data. It inspects the files, runs three agents (legacy access, data quality, standardization), and gives you a readiness score, a coverage score, a list of issues in plain language, and one-click fixes for the deterministic ones. Nothing leaves your machine.

## Why this matters

Hospitals can't deploy AI on data they can't open, trust, or line up with FHIR. Readiness assessments today are PowerPoint decks. AIRS gives you a reproducible number, evidence for every finding, and a transformed dataset you can hand to a downstream pipeline — all running locally on synthetic data so you never touch PHI.

## Quick start — Docker (preferred)

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/AIRS.git
cd AIRS
docker compose up --build
```

Open http://localhost:8501. First boot pulls a 2 GB local model; later boots are instant.

## Quick start — local Python

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts\build_hospital.py
python scripts\inject_errors.py

# Optional: local LLM for explanations and ranking
winget install Ollama.Ollama
ollama pull llama3.2:3b

streamlit run app.py
```

## How it works

```
Folder of data
      v
Universal ingestion (CSV / SQLite / JSON / PDF)
      v
  +---+-------+--------+
  |           |        |
Legacy    Data        Standardization
agent     readiness   & FHIR agent
  |           |        |
  +---+-------+--------+
      v
Orchestrator (LangGraph)
      v
Readiness + coverage score -> Streamlit UI -> FHIR R4 output
```

- **Legacy System Agent** — inventories sources, checks accessibility, inspects schemas, identifies relationships, tests extraction.
- **Data Readiness Agent** — completeness, duplicates, validity, consistency, metadata.
- **Standardization and FHIR Agent** — normalizes dates and units (UCUM), generates FHIR R4 `Patient`, `Observation`, `DocumentReference`, validates with `fhir.resources`.
- **Orchestrator** — LangGraph state graph with conditional edges, retries, and a human-in-the-loop interrupt.
- **Scoring** — Readiness = passed / assessed. Coverage = assessed / applicable. Two numbers so a clean one-file upload can never pretend to be a whole hospital.
- **LLM (optional)** — Ollama with `llama3.2:3b`, used only for plain-English explanations, fix ranking, and column-mapping suggestions. Every LLM output is JSON-schema-validated and re-checked by Python before it influences a finding. Scoring stays deterministic.

## Requirements registry

| ID | Pillar | What it checks |
|---|---|---|
| L01 | Legacy | Source accessibility |
| L02 | Legacy | Schema discoverability |
| L04 | Legacy | System relationships |
| L05 | Legacy | Extraction feasibility |
| D01 | Data | Completeness |
| D02 | Data | Uniqueness (duplicates) |
| D03 | Data | Consistency |
| D04 | Data | Validity (ranges, types) |
| D06 | Data | Metadata presence |
| S02 | Standards | UCUM unit conformity |
| S03 | Standards | Date normalization |
| S06 | Standards | FHIR R4 conformance |

## Repo layout

```
AIRS/
├── app.py                       # Streamlit UI (wizard-style)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── scripts/
│   ├── build_hospital.py        # Synthea -> mini hospital
│   ├── build_hospital_v2.py     # Second synthetic hospital for schema stress test
│   ├── inject_errors.py         # Deterministic error planting + ground-truth manifest
│   ├── inject_errors_v2.py
│   ├── generate_notes.py        # Synthetic clinical-note PDFs
│   ├── run_eval.py              # A vs B vs C benchmark
│   └── report_eval.py
├── src/airs/
│   ├── ingestion/               # CSV / SQLite / JSON / PDF connectors
│   ├── agents/                  # Legacy, Data, Standardization
│   ├── checks/                  # Deterministic quality checks
│   ├── standardization/         # Normalization + FHIR emission
│   ├── extract/                 # PDF + clinical regex extraction
│   ├── llm/                     # Ollama client + JSON-validated jobs
│   ├── graph/                   # LangGraph orchestrator
│   ├── fixes/                   # One-click fix functions
│   ├── ui/                      # Plain-language finding translator
│   ├── models.py                # Pydantic shared models
│   ├── orchestrator.py
│   └── scoring.py
├── tests/
├── benchmarks/
└── docs/
```

## Try it on your own data

AIRS accepts CSV, SQLite, JSON, and text-based PDF. Drop your files in a folder, paste the path in the UI, hit Run assessment. Everything stays local. The LLM step is off by default; turn it on only if Ollama is running.

## Evaluation

AIRS ships with a three-architecture benchmark comparing:

- **A** — rule-based only, no LLM
- **B** — single LLM agent with all tools
- **C** — three specialized agents (this project)

on two synthetic hospitals, scored against a hidden ground-truth error manifest. Run it:

```bash
python scripts/run_eval.py
python scripts/report_eval.py
```

Results land in `benchmarks/report.md`.

## Tech stack

Python 3.12, pandas, Pydantic, fhir.resources, LangGraph, Ollama (`llama3.2:3b`), Streamlit, Plotly, PyMuPDF, Docker.

## Limitations

- **Synthetic data only.** AIRS has never been tested on real PHI and is not approved for it.
- **FHIR subset.** Only `Patient`, `Observation`, and `DocumentReference`.
- **UCUM map is hand-curated.** Unknown units land in the human-review queue; AIRS doesn't guess.
- **No clinical validation.** Readiness scores are engineering metrics, not evidence of clinical fitness.
- **Not a medical device.** No CE / FDA / HDS certification.
- **LLM is optional.** Scoring is deterministic without it; LLM output is additive metadata and never changes scores.
- **Single machine.** No multi-tenant or networked mode.

## Roadmap

- LOINC / SNOMED licensed-subset loader
- FastAPI service mode for pipeline integration
- Expanded FHIR resource coverage (`Encounter`, `Condition`, `MedicationRequest`)
- Small LoRA adapter for domain terminology
- Second local model for A/B comparison

## License

MIT — see `LICENSE`.

## Citation

```bibtex
@software{hayek_airs_2026,
  author = {Hayek, Sahar},
  title  = {AI Ready System (AIRS): a local multi-agent assessment of healthcare data AI-readiness},
  year   = {2026},
  url    = {https://github.com/YOUR_GITHUB_USERNAME/AIRS}
}
```

## Acknowledgements

- Synthea for synthetic patient data
- HL7 FHIR R4 for the interoperability standard
- The Ollama community for making local LLM inference painless
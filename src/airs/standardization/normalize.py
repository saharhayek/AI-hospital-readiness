from dateutil import parser
from airs.models import Finding

UCUM_MAP = {
    "mg/dL": "mg/dL", "mg/dl": "mg/dL",
    "mmol/L": "mmol/L", "mmol/l": "mmol/L",
    "bpm": "/min", "beats/min": "/min",
    "mmHg": "mm[Hg]", "mm Hg": "mm[Hg]",
    "kg": "kg", "lbs": "[lb_av]",
    "cm": "cm", "in": "[in_i]",
    "C": "Cel", "F": "[degF]", "%": "%",
}

UCUM_MAP.update({
    "g/dL": "g/dL", "µmol/L": "umol/L", "umol/L": "umol/L",
    "milligrammes/decilitre": "mg/dL",
    "millimoles/litre": "mmol/L",
})

def normalize_date(value: str) -> str | None:
    try:
        return parser.parse(str(value)).date().isoformat()
    except Exception:
        return None

def normalize_unit(unit: str) -> tuple[str, bool]:
    u = str(unit).strip()
    if u in UCUM_MAP:
        return UCUM_MAP[u], True
    return u, False

def check_dates(df, col, sid: str) -> Finding:
    normalized = df[col].dropna().astype(str).map(normalize_date)
    bad = int(normalized.isna().sum())
    return Finding(requirement_id="S03", source_id=sid,
                   severity="medium" if bad else "low",
                   message=f"{bad} unparseable date(s) in '{col}'",
                   evidence={"column": col, "unparseable": bad,
                             "sample_normalized": normalized.dropna().head(3).tolist()})

def check_units(df, unit_col, sid: str) -> Finding:
    units = df[unit_col].dropna().unique().tolist()
    # conformant = already written in UCUM form; a unit that merely maps to one still needs fixing at the source
    conformant = [u for u in units if normalize_unit(u)[1] and normalize_unit(u)[0] == str(u).strip()]
    translated = {u: normalize_unit(u)[0] for u in units
                  if normalize_unit(u)[1] and normalize_unit(u)[0] != str(u).strip()}
    unmapped = [u for u in units if not normalize_unit(u)[1]]
    return Finding(requirement_id="S02", source_id=sid,
                   severity="medium" if (unmapped or translated) else "low",
                   message=f"{len(conformant)}/{len(units)} units UCUM-conformant",
                   evidence={"mapped": conformant, "needs_translation": translated, "unmapped": unmapped})
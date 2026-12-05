ALLOWED_FHIR_PATHS = {
    "Patient.identifier","Patient.name","Patient.birthDate","Patient.gender",
    "Observation.code","Observation.valueQuantity","Observation.effectiveDateTime",
}

def verify_mapping(m, df_column_values) -> bool:
    if m is None or m.fhir_path == "unknown": return False
    if m.confidence < 0.6: return False
    if m.fhir_path not in ALLOWED_FHIR_PATHS: return False
    # cross-check: birthDate suggestion → values must be parseable dates
    if m.fhir_path == "Patient.birthDate":
        from airs.standardization.normalize import normalize_date
        parsed = sum(1 for v in df_column_values[:10] if normalize_date(v))
        return parsed >= 5
    return True
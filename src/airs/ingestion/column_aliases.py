# Rough bilingual aliases; the LLM can propose more at runtime.
ALIASES = {
    "patient_id": ["patient_id", "PATIENT", "Id", "numero_dossier", "ref_dossier", "id_dossier", "ref"],
    "name":       ["name", "nom_complet", "PATIENT_NAME"],
    "first":      ["FIRST", "prenom"],
    "last":       ["LAST", "nom_patient"],
    "birth_date": ["BIRTHDATE", "birth_date", "date_naissance", "ne_le"],
    "gender":     ["GENDER", "gender", "sexe"],
    "obs_code":   ["CODE", "analyte"],
    "obs_value":  ["VALUE", "resultat"],
    "obs_unit":   ["UNITS", "unite"],
    "obs_date":   ["DATE", "quand", "jour_consult"],
}

def find(cols, canonical):
    """Return the first column in `cols` that is an alias of `canonical`, else None."""
    for c in cols:
        if c in ALIASES[canonical]:
            return c
    return None

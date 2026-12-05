"""Turn technical AIRS findings into plain-language issue cards for non-technical staff.

``to_plain(finding, folder, lang)`` gives one card for one finding.
``build_issues(findings, folder, lang)`` gives the list the app shows: only real problems,
with cards that describe the same problem in the same place merged together.

Each card is a dict:
    key            stable id (used for buttons / state)
    title          what is wrong, in one plain sentence
    why_it_matters why a person should care
    where          where to look ("See row 2 in `lab_results.csv`, column `VALUE`.")
    location       {file, path, table, column, rows, preview, total}
    fix_available  True when AIRS can fix it (possibly after the person picks values)
    fix_action     {"kind": ..., params} for airs.fixes, or None
    fix_label      what the fix will do, in plain words
    status         "problem" | "maybe_ok" (probably normal, but worth a look)
    requirement_ids, findings (raw), explanation (LLM text when present)
"""
from __future__ import annotations


from airs.fixes import tables as T
from airs.fixes.actions import unit_translations
from airs.ingestion.column_aliases import ALIASES

# ------------------------------------------------------------------ vocabulary
# Columns that matter most to AI tools and data exchange (by canonical alias).
KEY_FIELDS = ["patient_id", "gender", "birth_date", "obs_value", "obs_unit", "obs_code", "obs_date", "name"]
FILL_IN_FIELDS = {"gender", "birth_date"}          # a person can supply these by hand
FILL_IN_LIMIT = 50                                 # more empty cells than this -> needs review instead
GEO_HINTS = ("lat", "lon", "lng", "longitude", "latitude")

# Common units that are already written the standard (UCUM) way, even if the checker doesn't list them.
KNOWN_STANDARD_UNITS = {
    "{score}", "kg/m2", "mm[Hg]", "/min", "10*3/uL", "10*6/uL", "fL", "pg", "/a", "{#}", "Cel",
    "{nominal}", "[pH]", "/[HPF]", "a", "mg/g", "mL/min/{1.73_m2}", "{logmar}", "kU/L", "g/L", "ng/mL",
    "U/L", "mEq/L", "mg/L", "ug/L", "umol/L", "mL", "L", "g", "mg", "%", "cm", "kg", "mmol/L", "mg/dL",
    "g/dL", "pmol/L", "nmol/L", "[degF]", "[lb_av]", "[in_i]", "s", "h", "d", "wk", "mo",
}

FIELD_NAMES = {
    "en": {"patient_id": "patient number", "gender": "gender", "birth_date": "date of birth",
           "obs_value": "test result", "obs_unit": "unit", "obs_code": "test code", "obs_date": "date",
           "name": "name", "first": "first name", "last": "last name"},
    "fr": {"patient_id": "numéro de patient", "gender": "sexe", "birth_date": "date de naissance",
           "obs_value": "résultat", "obs_unit": "unité", "obs_code": "code d'analyse", "obs_date": "date",
           "name": "nom", "first": "prénom", "last": "nom de famille"},
}

# Short definitions shown behind "What does this mean?" tooltips.
GLOSSARY = {
    "en": {
        "FHIR": "FHIR is the international standard way of writing health records so different hospital "
                "systems and AI tools can read them.",
        "UCUM": "UCUM is the standard way of writing measurement units (for example mg/dL), so every "
                "system reads the unit the same way.",
        "ISO date": "Dates written as YEAR-MONTH-DAY (1983-10-23). Nobody can confuse the day and the month.",
        "requirement": "AIRS checks a list of rules. Each rule has a short code (like D02) that IT staff use.",
        "readiness": "The share of AIRS rules your data passes. 80% or more is good.",
        "coverage": "How many of the AIRS rules could be checked on these files. If it is low, the score "
                    "is only part of the picture.",
        "duplicate": "The exact same line appears more than once.",
        "backup": "Before changing anything AIRS saves a copy of the original file in data/backups, so it "
                  "can always be put back.",
        "SQLite": "A database stored in a single file (.db). Many older hospital systems use it.",
        "CSV": "A table saved as text, one line per row. Opens in Excel.",
        "JSON": "A structured text file, often exported by other software.",
        "LLM": "A local AI assistant (Ollama) that runs on this computer and writes extra explanations. "
               "No data leaves the machine.",
    },
    "fr": {
        "FHIR": "FHIR est la norme internationale pour écrire les dossiers de santé afin que les logiciels "
                "hospitaliers et les outils d'IA puissent les lire.",
        "UCUM": "UCUM est la façon standard d'écrire les unités de mesure (par exemple mg/dL), pour que "
                "tous les systèmes les lisent de la même façon.",
        "ISO date": "Dates écrites ANNÉE-MOIS-JOUR (1983-10-23). Impossible de confondre le jour et le mois.",
        "requirement": "AIRS vérifie une liste de règles. Chaque règle a un code court (comme D02) utilisé "
                       "par l'équipe informatique.",
        "readiness": "La part des règles AIRS respectées par vos données. 80 % ou plus, c'est bien.",
        "coverage": "Combien de règles AIRS ont pu être vérifiées sur ces fichiers. Si c'est bas, le score "
                    "ne donne qu'une partie de l'image.",
        "duplicate": "Exactement la même ligne apparaît plusieurs fois.",
        "backup": "Avant toute modification, AIRS garde une copie du fichier d'origine dans data/backups, "
                  "pour pouvoir toujours revenir en arrière.",
        "SQLite": "Une base de données dans un seul fichier (.db). Beaucoup d'anciens logiciels "
                  "hospitaliers l'utilisent.",
        "CSV": "Un tableau enregistré en texte, une ligne par rangée. S'ouvre dans Excel.",
        "JSON": "Un fichier texte structuré, souvent exporté par d'autres logiciels.",
        "LLM": "Un assistant IA local (Ollama) qui tourne sur cet ordinateur et rédige des explications. "
               "Aucune donnée ne quitte la machine.",
    },
}

# Plain titles / reasons / fix labels. {placeholders} are filled in by to_plain.
TEXT = {
    "en": {
        "missing_fill.title": "{n} {what} missing a {field}.",
        "missing_fill.why": "Many AI tools need the {field} to work correctly, and exchange formats require it. "
                            "Only a person can supply it.",
        "missing_fill.fix": "Choose the right value for each row below, then save. The original file is backed up first.",
        "missing_many.title": "{n} rows have no {field}.",
        "missing_many.why": "Without the {field}, these lines can't be used reliably by AI tools or shared with "
                            "other systems. There are too many to fill in by hand here.",
        "missing_optional.title": "Some optional details are empty in {file}.",
        "missing_optional.why": "These fields ({cols}) are often empty for good reasons, for example no death "
                                "date because the patient is alive. Have a quick look to confirm it is normal.",
        "duplicates.title": "{n} {line_s} {is_are} exact copies of another line.",
        "duplicates.why": "Duplicates make a patient look like they had more tests or visits than they did, "
                          "which can mislead AI tools and statistics.",
        "duplicates.fix": "Remove the extra copies and keep the first one.",
        "negative.title": "{n} impossible {value_s} in {field} (below zero, like -999).",
        "negative.why": "Numbers like -999 are often used to mean \"no value\". An AI tool would read them as "
                        "real measurements and give wrong results.",
        "negative.fix": "Empty these cells so they read as \"unknown\" instead of a wrong number.",
        "negative_geo.title": "{n} negative {value_s} in {field}.",
        "negative_geo.why": "This column looks like a map position (longitude or latitude), where negative "
                            "numbers are normal. Probably nothing to do.",
        "dates.title": "Dates in {field} are written in two different ways ({n} of them use a slash).",
        "dates.why": "Some dates look like 23/10/1983 and others like 1983-10-23. Software can confuse the day "
                     "and the month, so a birth date could be read wrongly.",
        "dates.fix": "Rewrite every date as YEAR-MONTH-DAY (for example 1983-10-23).",
        "dates_bad.title": "{n} {date_s} in {field} could not be read.",
        "dates_bad.why": "A date that can't be read is lost when the data is shared or used by an AI tool.",
        "units.title": "{n} {unit_s} are written in a non-standard way ({examples}).",
        "units.why": "The same unit spelled differently looks like a different measurement to software, so "
                     "results can't be compared.",
        "units.fix": "Rewrite these units in the standard short form ({examples}). The numbers themselves "
                     "are not changed.",
        "units_unknown.title": "We don't recognise {n} {unit_s}: {examples}.",
        "units_unknown.why": "Someone who knows the lab should confirm what these units mean so the results "
                             "are read correctly.",
        "units_known.title": "{n} units look standard but aren't on AIRS's list yet ({examples}).",
        "units_known.why": "These look correct. You can mark this as OK, or flag it if you are unsure.",
        "metadata.title": "{file} has very little description.",
        "metadata.why": "Without a description of what each column means, people and AI tools may "
                        "misunderstand the data.",
        "unreadable.title": "We couldn't open {file}.",
        "unreadable.why": "Nothing in this file can be checked or used until it can be opened. It may be "
                          "damaged, empty or in an unusual format.",
        "no_schema.title": "We couldn't work out how {file} is organised.",
        "no_schema.why": "We need to know the columns in a file before we can check or use it.",
        "extract.title": "We couldn't read the data out of {file}.",
        "extract.why": "Data that can't be extracted can't be checked or shared.",
        "pdf_fields.title": "We could only read {n} of 7 details from the clinical note {file}.",
        "pdf_fields.why": "Notes with missing details (patient number, dates, diagnosis...) can't be linked to "
                          "the patient's record.",
        "pdf_patient.title": "The note {file} mentions a patient number that isn't in your patient list ({pid}).",
        "pdf_patient.why": "This note can't be attached to the right patient. It may be a typo in the number.",
        "fhir.title": "{bad} of {total} records couldn't be converted to the shared health-record format.",
        "fhir.why": "Records that can't be converted can't be sent to other hospitals or AI tools.",
        "generic.title": "{message}",
        "generic.why": "AIRS flagged this as something to look at.",
        "review.fix": "A person needs to look at this one.",
        "where.rows": "See {rows} in `{file}`",
        "where.table": " (table `{table}`)",
        "where.column": ", column `{column}`",
        "where.file": "In `{file}`",
        "row": "row", "rows": "rows", "and_more": "and {n} more",
        "patient_is": "patient is", "patients_are": "patients are",
        "row_is": "row is", "rows_are": "rows are",
        "line": "line", "lines": "lines", "is": "is", "are": "are",
        "value": "value", "values": "values", "date": "date", "dates": "dates", "unit": "unit", "units": "units",
    },
    "fr": {
        "missing_fill.title": "{n} {what} sans « {field} ».",
        "missing_fill.why": "Beaucoup d'outils d'IA ont besoin du champ « {field} », et les formats d'échange "
                            "l'exigent. Seule une personne peut le compléter.",
        "missing_fill.fix": "Choisissez la bonne valeur pour chaque ligne ci-dessous, puis enregistrez. "
                            "Le fichier d'origine est sauvegardé avant.",
        "missing_many.title": "{n} lignes sans « {field} ».",
        "missing_many.why": "Sans « {field} », ces lignes ne peuvent pas être utilisées de façon fiable par "
                            "l'IA ni partagées. Elles sont trop nombreuses pour être complétées ici à la main.",
        "missing_optional.title": "Certains détails facultatifs sont vides dans {file}.",
        "missing_optional.why": "Ces champs ({cols}) sont souvent vides pour de bonnes raisons, par exemple pas "
                                "de date de décès car le patient est en vie. Vérifiez rapidement que c'est normal.",
        "duplicates.title": "{n} {line_s} {is_are} la copie exacte d'une autre ligne.",
        "duplicates.why": "Les doublons font croire qu'un patient a eu plus d'analyses ou de visites qu'en "
                          "réalité, ce qui peut tromper les outils d'IA et les statistiques.",
        "duplicates.fix": "Supprimer les copies en trop et garder la première.",
        "negative.title": "Valeurs impossibles dans « {field} » (sous zéro, comme -999) : {n}.",
        "negative.why": "Des nombres comme -999 servent souvent à dire « pas de valeur ». Un outil d'IA les "
                        "lirait comme de vraies mesures et donnerait de mauvais résultats.",
        "negative.fix": "Vider ces cellules pour qu'elles se lisent « inconnu » au lieu d'un faux nombre.",
        "negative_geo.title": "Valeurs négatives dans « {field} » : {n}.",
        "negative_geo.why": "Cette colonne ressemble à une position sur une carte (longitude ou latitude), où "
                            "les nombres négatifs sont normaux. Sans doute rien à faire.",
        "dates.title": "Les dates de « {field} » sont écrites de deux façons ({n} utilisent une barre oblique).",
        "dates.why": "Certaines dates ressemblent à 23/10/1983 et d'autres à 1983-10-23. Un logiciel peut "
                     "confondre le jour et le mois, et lire une date de naissance de travers.",
        "dates.fix": "Réécrire toutes les dates en ANNÉE-MOIS-JOUR (par exemple 1983-10-23).",
        "dates_bad.title": "Dates illisibles dans « {field} » : {n}.",
        "dates_bad.why": "Une date illisible est perdue quand les données sont partagées ou utilisées par l'IA.",
        "units.title": "Unités écrites de façon non standard : {n} ({examples}).",
        "units.why": "Une même unité écrite différemment ressemble à une autre mesure pour un logiciel : les "
                     "résultats ne peuvent pas être comparés.",
        "units.fix": "Réécrire ces unités dans leur forme courte standard ({examples}). Les nombres ne sont "
                     "pas modifiés.",
        "units_unknown.title": "Nous ne reconnaissons pas {n} {unit_s} : {examples}.",
        "units_unknown.why": "Une personne qui connaît le laboratoire doit confirmer ces unités pour que les "
                             "résultats soient bien lus.",
        "units_known.title": "{n} unités semblent standard mais ne sont pas encore dans la liste d'AIRS ({examples}).",
        "units_known.why": "Elles semblent correctes. Vous pouvez valider, ou signaler en cas de doute.",
        "metadata.title": "{file} est très peu décrit.",
        "metadata.why": "Sans description de chaque colonne, les personnes et l'IA peuvent mal comprendre les données.",
        "unreadable.title": "Impossible d'ouvrir {file}.",
        "unreadable.why": "Rien dans ce fichier ne peut être vérifié ni utilisé tant qu'il ne s'ouvre pas. Il est "
                          "peut-être abîmé, vide ou dans un format inhabituel.",
        "no_schema.title": "Impossible de comprendre l'organisation de {file}.",
        "no_schema.why": "Il faut connaître les colonnes d'un fichier pour le vérifier ou l'utiliser.",
        "extract.title": "Impossible d'extraire les données de {file}.",
        "extract.why": "Des données qu'on ne peut pas extraire ne peuvent être ni vérifiées ni partagées.",
        "pdf_fields.title": "Seulement {n} détails sur 7 ont pu être lus dans la note clinique {file}.",
        "pdf_fields.why": "Une note incomplète (numéro de patient, dates, diagnostic...) ne peut pas être reliée "
                          "au dossier du patient.",
        "pdf_patient.title": "La note {file} cite un numéro de patient absent de votre liste ({pid}).",
        "pdf_patient.why": "Cette note ne peut pas être rattachée au bon patient. Le numéro contient peut-être "
                           "une faute de frappe.",
        "fhir.title": "{bad} dossiers sur {total} n'ont pas pu être convertis au format partagé.",
        "fhir.why": "Les dossiers non convertis ne peuvent pas être envoyés à d'autres hôpitaux ni à l'IA.",
        "generic.title": "{message}",
        "generic.why": "AIRS a signalé ce point à vérifier.",
        "review.fix": "Une personne doit examiner ce point.",
        "where.rows": "Voir {rows} dans `{file}`",
        "where.table": " (table `{table}`)",
        "where.column": ", colonne `{column}`",
        "where.file": "Dans `{file}`",
        "row": "ligne", "rows": "lignes", "and_more": "et {n} autres",
        "patient_is": "patient", "patients_are": "patients",
        "row_is": "ligne", "rows_are": "lignes",
        "line": "ligne", "lines": "lignes", "is": "est", "are": "sont",
        "value": "valeur", "values": "valeurs", "date": "date", "dates": "dates", "unit": "unité", "units": "unités",
    },
}


def t(lang: str, key: str, **kw) -> str:
    s = TEXT.get(lang, TEXT["en"]).get(key) or TEXT["en"].get(key, key)
    return s.format(**kw) if kw else s


def _plural(lang, n, one, many):
    return t(lang, one) if n == 1 else t(lang, many)


def canonical(column: str) -> str | None:
    for canon, names in ALIASES.items():
        if column in names or column.lower() in [n.lower() for n in names]:
            return canon
    return None


def field_name(column: str, lang: str = "en") -> str:
    canon = canonical(column)
    return FIELD_NAMES.get(lang, FIELD_NAMES["en"]).get(canon, column) if canon else column


def rows_text(labels: list, lang: str, limit: int = 3) -> str:
    if not labels:
        return ""
    word = t(lang, "row") if len(labels) == 1 else t(lang, "rows")
    shown = ", ".join(str(x) for x in labels[:limit])
    more = f" {t(lang, 'and_more', n=len(labels) - limit)}" if len(labels) > limit else ""
    return f"{word} {shown}{more}"


def where_text(lang, file, table=None, column=None, rows=None) -> str:
    s = t(lang, "where.rows", rows=rows_text(rows, lang), file=file) if rows else t(lang, "where.file", file=file)
    if table:
        s += t(lang, "where.table", table=table)
    if column:
        s += t(lang, "where.column", column=column)
    return s + "."


def _display_columns(df, column=None) -> list:
    """Columns that help a person recognise a row: an id, a name, and the problem column."""
    cols = []
    for canon in ("patient_id", "name", "first", "last", "obs_code"):
        for c in df.columns:
            if c in ALIASES.get(canon, []) and c not in cols:
                cols.append(c)
                break
    if "DESCRIPTION" in df.columns and "DESCRIPTION" not in cols:
        cols.append("DESCRIPTION")
    if column and column not in cols:
        cols.append(column)
    return cols[:5]


def _card(key, finding_list, title, why, where, location, fix_action=None, fix_label="", status="problem",
          lang="en"):
    ex = next((f["explanation"] for f in finding_list if f.get("explanation")), None)
    return {
        "key": key, "title": title, "why_it_matters": why, "where": where, "location": location,
        "fix_available": fix_action is not None, "fix_action": fix_action,
        "fix_label": fix_label or t(lang, "review.fix"), "status": status,
        "requirement_ids": sorted({f["requirement_id"] for f in finding_list}),
        "findings": finding_list, "explanation": ex,
    }


# ------------------------------------------------------------------ per-requirement translators
def _missing_cards(f, path, lang):
    """D01 -> one card per important empty column, plus one 'optional fields' card."""
    kind, name = T.kind_of(path), path.name
    per_col = {c: n for c, n in f["evidence"].get("per_column", {}).items() if n}
    table = T.table_for_columns(path, f["evidence"].get("per_column", {}).keys()) if kind == "sqlite" else None
    df = T.load(path, table)
    cards, optional = [], []
    for col, n in sorted(per_col.items(), key=lambda kv: -kv[1]):
        canon = canonical(col)
        if canon not in KEY_FIELDS:
            optional.append(col)
            continue
        rows = T.missing_rows(df, col) if df is not None and col in df.columns else []
        labels = [T.row_label(kind, i) for i in rows]
        loc = {"file": name, "path": str(path), "table": table, "column": col, "rows": labels, "total": n,
               "preview": T.preview(df, rows, kind, _display_columns(df, col)) if df is not None else []}
        fld = field_name(col, lang)
        key = f"D01|{name}|{table}|{col}"
        if canon in FILL_IN_FIELDS and 0 < n <= FILL_IN_LIMIT and kind in ("csv", "json", "sqlite"):
            existing = sorted({str(v) for v in df[col].dropna().unique() if str(v).strip()}) if df is not None else []
            is_patients = kind == "json" or any(w in (table or "").lower() for w in ("patient", "dossier"))
            what = _plural(lang, n, "patient_is", "patients_are") if is_patients \
                else _plural(lang, n, "row_is", "rows_are")
            cards.append(_card(key, [f], t(lang, "missing_fill.title", n=n, what=what, field=fld),
                               t(lang, "missing_fill.why", field=fld),
                               where_text(lang, name, table, col, labels), loc,
                               {"kind": "fill_missing", "path": str(path), "table": table, "column": col,
                                "rows": [int(i) for i in rows], "choices": existing if len(existing) <= 8 else []},
                               t(lang, "missing_fill.fix"), lang=lang))
        else:
            cards.append(_card(key, [f], t(lang, "missing_many.title", n=n, field=fld),
                               t(lang, "missing_many.why", field=fld),
                               where_text(lang, name, table, col, labels), loc, lang=lang))
    if optional:
        loc = {"file": name, "path": str(path), "table": table, "column": None, "rows": [],
               "total": sum(per_col[c] for c in optional), "preview": [],
               "columns": {c: per_col[c] for c in optional}}
        cols = ", ".join(optional[:4]) + ("…" if len(optional) > 4 else "")
        cards.append(_card(f"D01|{name}|optional", [f], t(lang, "missing_optional.title", file=name),
                           t(lang, "missing_optional.why", cols=cols), where_text(lang, name), loc,
                           status="maybe_ok", lang=lang))
    return cards


def _negative_cards(f, path, lang):
    kind, name = T.kind_of(path), path.name
    cards = []
    for issue in f["evidence"].get("issues", []):
        col, n = issue["column"], issue.get("negative_values", 0)
        table = None
        if kind == "sqlite":
            table = next((tb for tb, cols in T.sqlite_tables(path).items() if col in cols), None)
        df = T.load(path, table)
        rows = T.negative_rows(df, col) if df is not None and col in df.columns else []
        labels = [T.row_label(kind, i) for i in rows]
        loc = {"file": name, "path": str(path), "table": table, "column": col, "rows": labels, "total": n,
               "preview": T.preview(df, rows, kind, _display_columns(df, col)) if df is not None else []}
        vs = _plural(lang, n, "value", "values")
        fld = field_name(col, lang)
        if any(h in col.lower() for h in GEO_HINTS):
            cards.append(_card(f"D04|{name}|{col}", [f], t(lang, "negative_geo.title", n=n, value_s=vs, field=fld),
                               t(lang, "negative_geo.why"), where_text(lang, name, table, col, labels), loc,
                               status="maybe_ok", lang=lang))
        else:
            cards.append(_card(f"D04|{name}|{col}", [f], t(lang, "negative.title", n=n, value_s=vs, field=fld),
                               t(lang, "negative.why"), where_text(lang, name, table, col, labels), loc,
                               {"kind": "blank_negative", "path": str(path), "table": table, "column": col},
                               t(lang, "negative.fix"), lang=lang))
    return cards


def _duplicate_card(f, path, lang):
    kind, name = T.kind_of(path), path.name
    n = f["evidence"].get("duplicate_rows", 0)
    rows, prev, table = [], [], None
    if kind == "sqlite":
        for tb in T.sqlite_tables(path):
            df = T.load(path, tb)
            d = T.duplicate_rows(df)
            if d:
                table = tb
                rows, prev = d, T.preview(df, d, kind, _display_columns(df))
                break
    else:
        df = T.load(path)
        if df is not None:
            rows = T.duplicate_rows(df)
            prev = T.preview(df, rows, kind, _display_columns(df))
    labels = [T.row_label(kind, i) for i in rows]
    n = n or len(rows)
    loc = {"file": name, "path": str(path), "table": table, "column": None, "rows": labels, "total": n,
           "preview": prev}
    return [_card(f"D02|{name}", [f],
                  t(lang, "duplicates.title", n=n, line_s=_plural(lang, n, "line", "lines"),
                    is_are=_plural(lang, n, "is", "are")),
                  t(lang, "duplicates.why"), where_text(lang, name, table, None, labels), loc,
                  {"kind": "remove_duplicates", "path": str(path), "table": table},
                  t(lang, "duplicates.fix"), lang=lang)]


def _date_cards(f, path, lang):
    kind, name = T.kind_of(path), path.name
    ev = f["evidence"]
    items = ev.get("mixed_date_formats") or ([ev] if "column" in ev else [])
    cards = []
    for it in items:
        col = it["column"]
        fld = field_name(col, lang)
        df = T.load(path) if kind in ("csv", "json") else None
        if it.get("unparseable"):
            n = it["unparseable"]
            cards.append(_card(f"DATES-BAD|{name}|{col}", [f],
                               t(lang, "dates_bad.title", n=n, date_s=_plural(lang, n, "date", "dates"), field=fld),
                               t(lang, "dates_bad.why"), where_text(lang, name, None, col),
                               {"file": name, "path": str(path), "table": None, "column": col, "rows": [],
                                "total": n, "preview": []}, lang=lang))
            continue
        rows = T.slash_date_rows(df, col) if df is not None and col in df.columns else []
        labels = [T.row_label(kind, i) for i in rows]
        n = it.get("slash") or len(rows)
        loc = {"file": name, "path": str(path), "table": None, "column": col, "rows": labels, "total": n,
               "preview": T.preview(df, rows, kind, _display_columns(df, col)) if df is not None else []}
        fix = {"kind": "iso_dates", "path": str(path), "column": col} if kind in ("csv", "json") else None
        cards.append(_card(f"DATES|{name}|{col}", [f], t(lang, "dates.title", field=fld, n=n),
                           t(lang, "dates.why"), where_text(lang, name, None, col, labels), loc, fix,
                           t(lang, "dates.fix") if fix else "", lang=lang))
    return cards


def _unit_cards(f, path, lang):
    kind, name = T.kind_of(path), path.name
    df = T.load(path)
    from airs.ingestion.column_aliases import find
    col = find(df.columns, "obs_unit") if df is not None else None
    ev = f["evidence"]
    cards = []
    translate = ev.get("needs_translation") or (unit_translations(df[col].dropna().unique()) if col else {})
    if translate and col:
        rows = [i for i, v in df[col].items() if v in translate]
        labels = [T.row_label(kind, i) for i in rows]
        ex = ", ".join(f"{a} → {b}" for a, b in list(translate.items())[:3])
        loc = {"file": name, "path": str(path), "table": None, "column": col, "rows": labels, "total": len(rows),
               "preview": T.preview(df, rows, kind, _display_columns(df, col))}
        n = len(translate)
        cards.append(_card(f"S02|{name}|translate", [f],
                           t(lang, "units.title", n=n, unit_s=_plural(lang, n, "unit", "units"), examples=ex),
                           t(lang, "units.why"), where_text(lang, name, None, col, labels), loc,
                           {"kind": "standard_units", "path": str(path), "column": col},
                           t(lang, "units.fix", examples=ex), lang=lang))
    unmapped = [u for u in ev.get("unmapped", []) if u not in translate]
    looks_ok = [u for u in unmapped if u in KNOWN_STANDARD_UNITS]
    unknown = [u for u in unmapped if u not in KNOWN_STANDARD_UNITS]
    loc = {"file": name, "path": str(path), "table": None, "column": col, "rows": [], "total": 0, "preview": []}
    if unknown:
        n = len(unknown)
        rows = [i for i, v in df[col].items() if v in unknown] if col else []
        labels = [T.row_label(kind, i) for i in rows]
        loc_u = dict(loc, rows=labels, total=len(rows),
                     preview=T.preview(df, rows, kind, _display_columns(df, col)) if col else [])
        cards.append(_card(f"S02|{name}|unknown", [f],
                           t(lang, "units_unknown.title", n=n, unit_s=_plural(lang, n, "unit", "units"),
                             examples=", ".join(unknown[:6])),
                           t(lang, "units_unknown.why"), where_text(lang, name, None, col, labels), loc_u, lang=lang))
    if looks_ok:
        cards.append(_card(f"S02|{name}|known", [f],
                           t(lang, "units_known.title", n=len(looks_ok), examples=", ".join(looks_ok[:5]) +
                             ("…" if len(looks_ok) > 5 else "")),
                           t(lang, "units_known.why"), where_text(lang, name, None, col), loc,
                           status="maybe_ok", lang=lang))
    return cards


def _simple_card(f, file_label, lang, key, **kw):
    loc = {"file": file_label, "path": None, "table": None, "column": None, "rows": [], "total": 0, "preview": []}
    return [_card(f"{f['requirement_id']}|{file_label}", [f], t(lang, f"{key}.title", file=file_label, **kw),
                  t(lang, f"{key}.why"), where_text(lang, file_label), loc, lang=lang)]


# ------------------------------------------------------------------ public API
def to_plain_cards(finding: dict, folder: str | None = None, lang: str = "en") -> list[dict]:
    """All plain cards for one finding (a finding can describe several columns)."""
    rid, sid = finding["requirement_id"], finding["source_id"]
    path = T.find_file(folder, sid) if folder else None
    file_label = path.name if path else sid
    try:
        if path is not None:
            if rid == "D01":
                return _missing_cards(finding, path, lang)
            if rid == "D02":
                return _duplicate_card(finding, path, lang)
            if rid == "D04":
                return _negative_cards(finding, path, lang)
            if rid in ("D03", "S03"):
                return _date_cards(finding, path, lang)
            if rid == "S02":
                return _unit_cards(finding, path, lang)
    except Exception:
        pass  # fall through to a plain card without row details
    ev = finding.get("evidence", {})
    if rid == "D06":
        return _simple_card(finding, file_label, lang, "metadata")
    if rid == "L01":
        return _simple_card(finding, file_label, lang, "unreadable")
    if rid == "L02":
        return _simple_card(finding, file_label, lang, "no_schema")
    if rid == "L05":
        return _simple_card(finding, file_label, lang, "extract")
    if rid == "D07":
        conf = ev.get("confidence", 0) or 0
        return _simple_card(finding, file_label, lang, "pdf_fields", n=int(round(conf * 7)))
    if rid == "D08":
        return _simple_card(finding, file_label, lang, "pdf_patient", pid=ev.get("patient_id", "?"))
    if rid == "S06":
        total, valid = ev.get("total", 0), ev.get("valid", 0)
        return _simple_card(finding, file_label, lang, "fhir", bad=total - valid, total=total)
    # Unknown rule: plain message, LLM explanation as the "why" when we have one.
    card = _simple_card(finding, file_label, lang, "generic", message=finding.get("message", ""))[0]
    if finding.get("explanation"):
        card["why_it_matters"] = finding["explanation"].get("summary") or card["why_it_matters"]
    return [card]


def to_plain(finding: dict, folder: str | None = None, lang: str = "en") -> dict:
    """The main plain card for one finding: {title, why_it_matters, where, fix_available, fix_action, ...}."""
    cards = to_plain_cards(finding, folder, lang)
    fixable = [c for c in cards if c["fix_available"]]
    return (fixable or cards)[0]


def build_issues(findings: list[dict], folder: str | None = None, lang: str = "en") -> list[dict]:
    """Plain cards for every failing finding. Cards about the same thing in the same place are merged
    (for example the data check and the format check both noticing mixed dates in one column)."""
    merged: dict[str, dict] = {}
    for f in findings:
        if f.get("severity") == "low":
            continue
        for c in to_plain_cards(f, folder, lang):
            if c["key"] in merged:
                m = merged[c["key"]]
                m["findings"] += [x for x in c["findings"] if x not in m["findings"]]
                m["requirement_ids"] = sorted(set(m["requirement_ids"]) | set(c["requirement_ids"]))
                if "columns" in c["location"]:  # optional-fields cards from several tables of one file
                    cols = m["location"].setdefault("columns", {})
                    for col, n in c["location"]["columns"].items():
                        cols[col] = cols.get(col, 0) + n
                    m["location"]["total"] = sum(cols.values())
                    names = list(cols)
                    m["why_it_matters"] = t(lang, "missing_optional.why",
                                            cols=", ".join(names[:4]) + ("…" if len(names) > 4 else ""))
                m["explanation"] = m["explanation"] or c["explanation"]
            else:
                merged[c["key"]] = c
    order = {"problem": 0, "maybe_ok": 1}
    return sorted(merged.values(), key=lambda c: (order.get(c["status"], 2), not c["fix_available"]))

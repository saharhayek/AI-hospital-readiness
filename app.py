"""AIRS: a step-by-step assistant that checks whether hospital data is ready for AI, explains every
problem in plain language, and fixes the simple ones in one click (always keeping a backup).

Flow: 1 Welcome -> 2 Checking -> 3 Overview -> 4 Issues -> 5 Done.
Everything technical (rule codes, FHIR, raw JSON) sits behind "Technical details" expanders.
"""
import html
import io
import json
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from airs import fixes
from airs.agents.orchestrator import run_all
from airs.ui.plain import GLOSSARY, build_issues

st.set_page_config(page_title="AIRS", layout="wide")

# =====================================================================================  UI strings
UI = {
    "en": {
        "app_name": "AIRS · AI readiness check",
        "lang_label": "Language",
        "steps": ["Welcome", "Checking", "Overview", "Issues", "Done"],
        "step_of": "Step {i} of {n}",
        "welcome_title": "Is your hospital data ready for AI?",
        "welcome_body": "AIRS looks through your patient files, finds anything that would stop AI tools or other "
                        "hospitals from using them, and explains it in plain words. Simple problems can be "
                        "fixed with one click, and a copy of every original file is always kept.",
        "demo_title": "Try it with example data",
        "demo_body": "Nothing to prepare. We use made-up patients, so you can click everything safely.",
        "demo_a": "Try the demo",
        "demo_b": "Demo in French (hospital B)",
        "own_title": "Check my own files",
        "own_body": "Drag your files below (Excel/CSV tables, .db databases, .json exports, PDF notes).",
        "upload_label": "Your files",
        "upload_help": "Your files stay on this computer. AIRS works on a copy.",
        "upload_go": "Check these files",
        "folder_expander": "Advanced: use a folder that is already on this computer",
        "folder_label": "Folder path",
        "folder_pick": "Or pick a known folder",
        "folder_go": "Check this folder",
        "folder_missing": "We couldn't find that folder. Check the path and try again.",
        "folder_warn": "Fixes will change the files in this folder. AIRS keeps a copy of each file before "
                       "changing it (in data/backups), so you can always undo.",
        "settings": "Settings",
        "use_llm": "Use the local AI assistant to add extra explanations (slower)",
        "use_llm_help": "Needs Ollama running on this computer. No data leaves the machine.",
        "running_title": "Checking your files…",
        "running_done": "All checks finished",
        "run_failed": "We couldn't finish checking these files",
        "run_failed_body": "Something in these files stopped the check. Nothing was changed. Try again, or "
                           "send the technical details below to your IT team.",
        "agent_legacy": "**File reader**: opening each file and making sure it can be read",
        "agent_data": "**Quality checker**: looking for empty, repeated or impossible values",
        "agent_standardization": "**Translator**: checking dates and units, and converting records to the shared health-record format",
        "agent_llm": "**AI assistant**: writing plain explanations",
        "waiting": "Waiting", "working": "Working…", "done": "Done",
        "headline": "Your data is **{pct}%** ready for AI.",
        "summary_none": "We found no problems. Nice work!",
        "summary": "We found **{n} {issue_s}**. **{k}** we can fix for you{review_part}.",
        "summary_review": ", and **{m}** need a person to look at them",
        "issue": "issue", "issues": "issues",
        "kpi_files": "Files checked", "kpi_files_help": "Data files AIRS found and opened in this folder.",
        "kpi_issues": "Issues found", "kpi_issues_help": "Things that could stop AI tools or other systems from using this data.",
        "kpi_fixable": "We can fix", "kpi_fixable_help": "Issues AIRS can fix for you. A copy of each file is kept first.",
        "kpi_score_help": GLOSSARY["en"]["readiness"],
        "coverage_low": "We could only check part of the rules on these files, so this score is not the full picture.",
        "see_issues": "See the issues",
        "start_over": "Check other files",
        "issues_title": "Issues to look at",
        "handled": "{h} of {n} issues handled",
        "score_now": "Readiness now: **{now}%** (was {before}%)",
        "fix_all": "Fix everything you can for me",
        "fix_all_help": "Applies every one-click fix below. Items that need a person are left for you.",
        "fix_all_done": "{n} fixes applied.",
        "show": "Show", "show_todo": "To do", "show_all": "All", "show_done": "Done",
        "files_filter": "Files",
        "nothing_here": "Nothing to show here.",
        "badge_problem": "Needs attention", "badge_maybe": "Probably fine, please check",
        "badge_fixed": "Fixed", "badge_flagged": "Sent for review", "badge_ok": "Marked as OK",
        "empty_cell": "(empty)",
        "where": "Where", "why": "Why it matters", "what_we_do": "What we'll do",
        "lines_concerned": "The lines concerned (first {k} of {n})",
        "ai_says": "AI assistant",
        "fix_btn": "Fix this for me", "flag_btn": "Flag for human review", "ok_btn": "It's fine, mark as OK",
        "undo_btn": "Undo", "fill_save": "Save these values", "fill_choose": "Choose…",
        "fill_type": "Type the value",
        "fill_none": "All values are filled in. Nothing left to do here.",
        "fixed_msg": "Fixed: {n} {change_s}. The original file was saved first.",
        "fixed_nothing": "Nothing needed changing any more.",
        "change": "change", "changes": "changes",
        "before": "Before", "after": "After (removed)", "after_plain": "After",
        "backup_at": "Copy of the original file: `{p}`",
        "flagged_msg": "Added to the review list. Someone will need to look at it.",
        "ok_msg": "Marked as OK.",
        "undone": "Undone. The file is back as it was.",
        "undo_failed": "We couldn't undo this: the backup copy is missing.",
        "fix_failed": "Sorry, we couldn't fix this automatically. Nothing was changed. You can flag it for review.",
        "ambiguous_dates": "Some dates could be read two ways (like 03/04). We read them as day/month, the "
                           "European way. Please check the 'after' dates.",
        "tech": "Technical details (for IT staff)",
        "tech_rule": "Rule code",
        "review_list": "Review list",
        "review_empty": "Nothing has been sent for review yet.",
        "review_download": "Download the review list",
        "finish": "I'm done, show the result",
        "rescoring": "Updating your score…",
        "done_title": "Well done!",
        "done_body": "Your data is now **{now}%** ready for AI (it was {before}%).",
        "done_fixed": "Fixed", "done_flagged": "Sent for review", "done_ok": "Marked OK", "done_open": "Still open",
        "done_open_note": "{n} issue(s) are still open. You can go back to them at any time.",
        "download_zip": "Download the cleaned data (.zip)",
        "download_zip_help": "Your files after the fixes, plus the converted health records.",
        "download_report": "Download the full report (JSON)",
        "back_issues": "Back to the issues",
        "it_details": "Details for IT staff",
        "tab_rules": "Rules", "tab_agents": "Checkers", "tab_fhir": "Shared health records (FHIR)",
        "tab_raw": "Raw report",
        "rule": "Rule", "status": "Status", "passed": "Passed", "failed": "Failed",
        "terms": "What do these words mean?",
        "gauge_label": "AI readiness",
    },
    "fr": {
        "app_name": "AIRS · Diagnostic de préparation à l'IA",
        "lang_label": "Langue",
        "steps": ["Accueil", "Analyse", "Résumé", "Problèmes", "Terminé"],
        "step_of": "Étape {i} sur {n}",
        "welcome_title": "Vos données hospitalières sont-elles prêtes pour l'IA ?",
        "welcome_body": "AIRS parcourt vos fichiers patients, repère ce qui empêcherait des outils d'IA ou "
                        "d'autres hôpitaux de les utiliser, et l'explique simplement. Les problèmes simples se "
                        "corrigent en un clic, et une copie de chaque fichier d'origine est toujours conservée.",
        "demo_title": "Essayer avec des données d'exemple",
        "demo_body": "Rien à préparer. Les patients sont fictifs : vous pouvez tout essayer sans risque.",
        "demo_a": "Essayer la démo",
        "demo_b": "Démo en français (hôpital B)",
        "own_title": "Vérifier mes propres fichiers",
        "own_body": "Déposez vos fichiers ci-dessous (tableaux Excel/CSV, bases .db, exports .json, notes PDF).",
        "upload_label": "Vos fichiers",
        "upload_help": "Vos fichiers restent sur cet ordinateur. AIRS travaille sur une copie.",
        "upload_go": "Vérifier ces fichiers",
        "folder_expander": "Avancé : utiliser un dossier déjà présent sur cet ordinateur",
        "folder_label": "Chemin du dossier",
        "folder_pick": "Ou choisir un dossier connu",
        "folder_go": "Vérifier ce dossier",
        "folder_missing": "Dossier introuvable. Vérifiez le chemin et réessayez.",
        "folder_warn": "Les corrections modifieront les fichiers de ce dossier. AIRS garde une copie de chaque "
                       "fichier avant de le modifier (dans data/backups) : vous pouvez toujours annuler.",
        "settings": "Réglages",
        "use_llm": "Utiliser l'assistant IA local pour des explications en plus (plus lent)",
        "use_llm_help": "Nécessite Ollama sur cet ordinateur. Aucune donnée ne quitte la machine.",
        "running_title": "Analyse de vos fichiers…",
        "running_done": "Toutes les vérifications sont terminées",
        "run_failed": "L'analyse de ces fichiers n'a pas pu aller au bout",
        "run_failed_body": "Un élément de ces fichiers a bloqué l'analyse. Rien n'a été modifié. Réessayez, ou "
                           "envoyez les détails techniques ci-dessous à votre équipe informatique.",
        "agent_legacy": "**Lecteur de fichiers** : ouvre chaque fichier et vérifie qu'il est lisible",
        "agent_data": "**Contrôle qualité** : cherche les valeurs vides, en double ou impossibles",
        "agent_standardization": "**Traducteur** : vérifie les dates et les unités, et convertit les dossiers au format de santé partagé",
        "agent_llm": "**Assistant IA** : rédige des explications simples",
        "waiting": "En attente", "working": "En cours…", "done": "Terminé",
        "headline": "Vos données sont prêtes pour l'IA à **{pct} %**.",
        "summary_none": "Aucun problème trouvé. Bravo !",
        "summary": "Nous avons trouvé **{n} {issue_s}**. Nous pouvons en corriger **{k}** pour vous{review_part}.",
        "summary_review": ", et **{m}** doivent être examinés par une personne",
        "issue": "problème", "issues": "problèmes",
        "kpi_files": "Fichiers vérifiés", "kpi_files_help": "Fichiers de données trouvés et ouverts dans ce dossier.",
        "kpi_issues": "Problèmes trouvés", "kpi_issues_help": "Ce qui pourrait empêcher l'IA ou d'autres logiciels d'utiliser ces données.",
        "kpi_fixable": "Corrigeables", "kpi_fixable_help": "Problèmes qu'AIRS peut corriger pour vous. Une copie de chaque fichier est gardée avant.",
        "kpi_score_help": GLOSSARY["fr"]["readiness"],
        "coverage_low": "Seule une partie des règles a pu être vérifiée sur ces fichiers : ce score ne donne pas l'image complète.",
        "see_issues": "Voir les problèmes",
        "start_over": "Vérifier d'autres fichiers",
        "issues_title": "Problèmes à examiner",
        "handled": "{h} problèmes traités sur {n}",
        "score_now": "Préparation actuelle : **{now} %** (avant : {before} %)",
        "fix_all": "Tout corriger automatiquement",
        "fix_all_help": "Applique toutes les corrections en un clic ci-dessous. Ce qui demande une personne vous est laissé.",
        "fix_all_done": "{n} corrections appliquées.",
        "show": "Afficher", "show_todo": "À faire", "show_all": "Tout", "show_done": "Traités",
        "files_filter": "Fichiers",
        "nothing_here": "Rien à afficher ici.",
        "badge_problem": "À traiter", "badge_maybe": "Sans doute normal, à vérifier",
        "badge_fixed": "Corrigé", "badge_flagged": "Envoyé pour examen", "badge_ok": "Validé",
        "empty_cell": "(vide)",
        "where": "Où", "why": "Pourquoi c'est important", "what_we_do": "Ce que nous allons faire",
        "lines_concerned": "Les lignes concernées ({k} premières sur {n})",
        "ai_says": "Assistant IA",
        "fix_btn": "Corriger pour moi", "flag_btn": "Signaler pour examen", "ok_btn": "C'est normal, valider",
        "undo_btn": "Annuler", "fill_save": "Enregistrer ces valeurs", "fill_choose": "Choisir…",
        "fill_type": "Saisir la valeur",
        "fill_none": "Toutes les valeurs sont remplies. Plus rien à faire ici.",
        "fixed_msg": "Corrigé : {n} {change_s}. Le fichier d'origine a été sauvegardé avant.",
        "fixed_nothing": "Plus rien à modifier.",
        "change": "modification", "changes": "modifications",
        "before": "Avant", "after": "Après (supprimé)", "after_plain": "Après",
        "backup_at": "Copie du fichier d'origine : `{p}`",
        "flagged_msg": "Ajouté à la liste d'examen. Quelqu'un devra s'en occuper.",
        "ok_msg": "Validé.",
        "undone": "Annulé. Le fichier est revenu à son état d'avant.",
        "undo_failed": "Impossible d'annuler : la copie de sauvegarde est introuvable.",
        "fix_failed": "Désolé, la correction automatique a échoué. Rien n'a été modifié. Vous pouvez le signaler pour examen.",
        "ambiguous_dates": "Certaines dates peuvent se lire de deux façons (comme 03/04). Nous les avons lues "
                           "jour/mois, à l'européenne. Vérifiez les dates « après ».",
        "tech": "Détails techniques (pour l'informatique)",
        "tech_rule": "Code de règle",
        "review_list": "Liste d'examen",
        "review_empty": "Rien n'a encore été envoyé pour examen.",
        "review_download": "Télécharger la liste d'examen",
        "finish": "J'ai terminé, voir le résultat",
        "rescoring": "Mise à jour du score…",
        "done_title": "Bravo !",
        "done_body": "Vos données sont maintenant prêtes pour l'IA à **{now} %** (avant : {before} %).",
        "done_fixed": "Corrigés", "done_flagged": "Envoyés pour examen", "done_ok": "Validés", "done_open": "Restants",
        "done_open_note": "{n} problème(s) encore ouvert(s). Vous pouvez y revenir à tout moment.",
        "download_zip": "Télécharger les données corrigées (.zip)",
        "download_zip_help": "Vos fichiers après correction, avec les dossiers de santé convertis.",
        "download_report": "Télécharger le rapport complet (JSON)",
        "back_issues": "Retour aux problèmes",
        "it_details": "Détails pour l'équipe informatique",
        "tab_rules": "Règles", "tab_agents": "Vérificateurs", "tab_fhir": "Dossiers de santé partagés (FHIR)",
        "tab_raw": "Rapport brut",
        "rule": "Règle", "status": "Statut", "passed": "Réussi", "failed": "Échoué",
        "terms": "Que veulent dire ces mots ?",
        "gauge_label": "Préparation à l'IA",
    },
}

# =====================================================================================  palette & style
GREEN, GREEN_DARK, AMBER, RED, BLUE, INK, MUTED = "#15803d", "#166534", "#b45309", "#b91c1c", "#1d4ed8", "#0f172a", "#475569"
STEP_KEYS = ["welcome", "running", "overview", "issues", "done"]
AGENT_KEYS = ["legacy", "data", "standardization"]
DEMOS = {"a": "data/hospital_corrupted", "b": "data/hospital_b_corrupted"}
WORKSPACE = Path("data/workspace")
REVIEW_FILE = Path("data/review_queue.json")
FHIR_DIR = Path("data/fhir_output")
# badge: (icon, background, text colour). Text colours meet WCAG AA (≥4.5:1) on their background.
BADGES = {"problem": ("", "#fef3c7", "#78350f"), "maybe_ok": ("", "#e0f2fe", "#0c4a6e"),
          "fixed": ("", "#dcfce7", "#14532d"), "flagged": ("", "#fee2e2", "#7f1d1d"),
          "ok": ("", "#f1f5f9", "#1e293b")}

st.markdown(f"""
<style>
html, body, .stApp {{ font-size: 17px; }}
.stApp {{ background: radial-gradient(1000px 420px at 0% -10%, #dcfce766, transparent); }}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{ font-size: 1.02rem; line-height: 1.55; }}
[data-testid="stCaptionContainer"], .stCaption {{ font-size: 1rem !important; color: {MUTED} !important; }}
label, .stCheckbox label p, .stRadio label p {{ font-size: 1rem !important; }}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{ font-size: 2.1rem !important; font-weight: 700; }}
[data-testid="stMetricLabel"] p {{ font-size: 1.05rem !important; }}

/* calm hero */
.hero {{ padding: 22px 28px; border-radius: 18px; color: white; margin: 4px 0 14px;
        background: linear-gradient(110deg, #14532d, {GREEN}); box-shadow: 0 8px 22px #15803d30;
        animation: fadeUp .5s ease both; }}
.hero h1 {{ margin: 0; font-size: 1.9rem; letter-spacing: -.3px; color: white; }}
.hero p {{ margin: 8px 0 0; font-size: 1.1rem; opacity: .96; max-width: 60rem; }}
@keyframes fadeUp {{ from {{ opacity: 0; transform: translateY(8px) }} to {{ opacity: 1; transform: none }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}

/* stepper: number + label, never colour alone */
.stepper {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 0 0 10px; padding: 0; list-style: none; }}
.stepper li {{ display: flex; align-items: center; gap: 8px; padding: 6px 12px; border-radius: 999px;
              background: #f1f5f9; color: {MUTED}; font-size: 1rem; }}
.stepper li .n {{ width: 26px; height: 26px; border-radius: 50%; display: inline-grid; place-items: center;
                 background: white; border: 2px solid #cbd5e1; font-weight: 700; color: {INK}; }}
.stepper li.done {{ color: {GREEN_DARK}; }}
.stepper li.done .n {{ border-color: {GREEN}; }}
.stepper li.current {{ background: {GREEN}; color: white; font-weight: 700; }}
.stepper li.current .n {{ border-color: white; color: {GREEN_DARK}; }}

/* badges always pair an icon with words */
.badge {{ display: inline-block; padding: 4px 12px; border-radius: 999px; font-weight: 700; font-size: .95rem; }}
.headline {{ font-size: 2rem; line-height: 1.25; font-weight: 700; color: {INK}; margin: 6px 0; }}
.headline b, .headline strong {{ color: {GREEN_DARK}; }}

/* tooltips that also open with the keyboard */
.term {{ border-bottom: 2px dotted {BLUE}; cursor: help; position: relative; color: {INK}; }}
.term .tip {{ visibility: hidden; opacity: 0; position: absolute; left: 0; top: 1.6em; width: 280px; z-index: 50;
             background: {INK}; color: white; padding: 10px 12px; border-radius: 10px; font-size: .95rem;
             line-height: 1.4; font-weight: 400; box-shadow: 0 8px 20px #0f172a44; }}
.term:hover .tip, .term:focus .tip, .term:focus-within .tip {{ visibility: visible; opacity: 1; }}

/* visible keyboard focus everywhere */
button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible, [tabindex]:focus-visible,
div[role="radiogroup"] *:focus-visible, div[data-baseweb="select"] *:focus-visible {{
    outline: 3px solid {BLUE} !important; outline-offset: 2px !important; }}

/* buttons: solid colours with good contrast, bigger targets */
div.stButton > button, div.stDownloadButton > button, div.stFormSubmitButton > button {{
    min-height: 2.9rem; border-radius: 12px; font-size: 1.02rem; font-weight: 600; }}
button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"] {{
    background: {GREEN} !important; border-color: {GREEN} !important; color: white !important; }}
button[data-testid="stBaseButton-primary"]:hover, button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
    background: {GREEN_DARK} !important; border-color: {GREEN_DARK} !important; }}
button:disabled, button[disabled] {{ opacity: .45 !important; cursor: not-allowed !important; }}
button[data-baseweb="tab"] p {{ font-weight: 700 !important; font-size: 1.02rem; }}
</style>
""", unsafe_allow_html=True)


# =====================================================================================  helpers
def ss(key, default=None):
    if key not in st.session_state:
        st.session_state[key] = default
    return st.session_state[key]


ss("lang", "en")
ss("step", "welcome")
ss("outcomes", {})      # issue key -> {"state": fixed|flagged|ok, "result": {...}, "seq": n}
ss("seq", 0)


def L():
    return st.session_state.lang


def tr(key, **kw):
    s = UI[L()].get(key) or UI["en"].get(key, key)
    return s.format(**kw) if kw and isinstance(s, str) else s


def term(word: str, label: str | None = None) -> str:
    """Inline technical word with a hover / keyboard-focus tooltip ("What does this mean?")."""
    tip = GLOSSARY[L()].get(word) or GLOSSARY["en"].get(word, "")
    return (f'<span class="term" tabindex="0">{html.escape(label or word)}'
            f'<span class="tip" role="tooltip">{html.escape(tip)}</span></span>')


def badge(kind: str, text: str) -> str:
    icon, bg, fg = BADGES[kind]
    return f'<span class="badge" style="background:{bg};color:{fg}">{html.escape(text)}</span>'


def go_to(step: str):
    st.session_state.step = step


def reset():
    for k in ["report", "first_report", "issues", "folder", "source", "balloons_shown"]:
        st.session_state.pop(k, None)
    st.session_state.outcomes = {}
    st.session_state.step = "welcome"


def files_in(folder) -> list[Path]:
    return [p for p in sorted(Path(folder).rglob("*")) if p.is_file() and p.name != "error_manifest.json"]


def new_workspace(prefix: str) -> Path:
    ws = WORKSPACE / f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def start_run(folder: str, source: str):
    st.session_state.folder = folder
    st.session_state.source = source
    st.session_state.outcomes = {}
    st.session_state.pop("balloons_shown", None)
    go_to("running")


# ---------------------------------------------------------------- charts (kept, but calmer)
def gauge(value: float, height: int = 230):
    color = GREEN if value >= 80 else AMBER if value >= 50 else RED
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, number={"suffix": "%", "font": {"size": 40, "color": INK}},
        title={"text": tr("gauge_label"), "font": {"size": 16, "color": MUTED}},
        gauge={"axis": {"range": [0, 100], "tickcolor": MUTED}, "bar": {"color": color, "thickness": 0.3},
               "bgcolor": "#f1f5f9", "borderwidth": 0,
               "steps": [{"range": [0, 50], "color": "#fee2e2"}, {"range": [50, 80], "color": "#fef3c7"},
                         {"range": [80, 100], "color": "#dcfce7"}]}))
    fig.update_layout(height=height, margin=dict(l=30, r=30, t=40, b=20), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def donut(labels, values, colors, center):
    keep = [i for i, v in enumerate(values) if v]  # hide empty slices (their "0" labels are just noise)
    labels, values, colors = [labels[i] for i in keep], [values[i] for i in keep], [colors[i] for i in keep]
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.62, sort=False,
                           marker=dict(colors=colors, line=dict(color="white", width=3)),
                           textinfo="label+value", hovertemplate="%{label}: %{value}<extra></extra>"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      showlegend=False,
                      annotations=[dict(text=center, x=0.5, y=0.5, showarrow=False, font=dict(size=18, color=INK))])
    return fig


# ---------------------------------------------------------------- running checks
def run_checks(on_step=None):
    report = run_all(st.session_state.folder, use_llm=st.session_state.get("use_llm", False), on_step=on_step)
    st.session_state.report = report
    if "first_report" not in st.session_state:
        st.session_state.first_report = report
        st.session_state.issues = {lg: build_issues(report["findings"], st.session_state.folder, lg)
                                   for lg in UI}
    return report


def rescore():
    with st.spinner(tr("rescoring")):
        st.session_state.report = run_all(st.session_state.folder, use_llm=False)


def score_now():
    return st.session_state.report["scores"]["readiness_pct"]


def score_before():
    return st.session_state.first_report["scores"]["readiness_pct"]


# ---------------------------------------------------------------- fixes, review list, undo
def apply_fix(issue: dict, values: dict | None = None) -> dict:
    a = issue["fix_action"]
    kind = a["kind"]
    if kind == "remove_duplicates":
        return fixes.fix_duplicates(a["path"], a.get("table"))
    if kind == "blank_negative":
        return fixes.fix_negative_values(a["path"], a["column"], a.get("table"))
    if kind == "iso_dates":
        return fixes.fix_date_format(a["path"], a["column"])
    if kind == "standard_units":
        return fixes.fix_unit(a["path"], a["column"])
    if kind == "fill_missing":
        return fixes.fix_missing_values(a["path"], a["column"], values or {}, a.get("table"))
    raise ValueError(kind)


def record(key: str, state: str, result: dict | None = None):
    st.session_state.seq += 1
    st.session_state.outcomes[key] = {"state": state, "result": result, "seq": st.session_state.seq}


def do_fix(issue: dict, values: dict | None = None, quiet: bool = False) -> bool:
    try:
        res = apply_fix(issue, values)
    except Exception as e:  # never crash the page on a fix
        if not quiet:
            st.session_state[f"err|{issue['key']}"] = str(e)
        return False
    if issue["fix_action"]["kind"] == "fill_missing":
        prev = st.session_state.outcomes.get(issue["key"], {}).get("result") or {}
        res = dict(res, changed=res["changed"] + prev.get("changed", 0),
                   before=(prev.get("before") or []) + res["before"],
                   after=(prev.get("after") or []) + res["after"],
                   backup=prev.get("backup") or res["backup"])
        remaining = fixes.find_missing(issue["fix_action"]["path"], issue["fix_action"]["column"],
                                       issue["fix_action"].get("table"))
        if remaining:  # partly filled: keep the card open but remember the backup
            st.session_state.outcomes[issue["key"]] = {"state": "partial", "result": res,
                                                       "seq": st.session_state.seq}
            return True
    record(issue["key"], "fixed", res)
    return True


def undo_fix(issue: dict):
    out = st.session_state.outcomes.get(issue["key"])
    res = (out or {}).get("result")
    if res and res.get("backup"):
        if not fixes.undo(res):
            st.toast(tr("undo_failed"))
            return
        # restoring a file also reverts any later fix on the same file
        for k, o in list(st.session_state.outcomes.items()):
            r = o.get("result") or {}
            if k != issue["key"] and r.get("file") == res["file"] and o["seq"] > out["seq"]:
                st.session_state.outcomes.pop(k)
        st.toast(tr("undone"))
    st.session_state.outcomes.pop(issue["key"], None)
    if res and res.get("backup"):
        rescore()


def load_review() -> list:
    try:
        return json.loads(REVIEW_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_review(items: list):
    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def flag(issue: dict):
    items = [i for i in load_review() if not (i["key"] == issue["key"] and i["folder"] == st.session_state.folder)]
    items.append({"key": issue["key"], "folder": st.session_state.folder,
                  "time": datetime.now().isoformat(timespec="seconds"), "problem": issue["title"],
                  "where": issue["where"], "why": issue["why_it_matters"], "rules": issue["requirement_ids"]})
    save_review(items)
    record(issue["key"], "flagged")


def unflag(issue: dict):
    save_review([i for i in load_review()
                 if not (i["key"] == issue["key"] and i["folder"] == st.session_state.folder)])
    st.session_state.outcomes.pop(issue["key"], None)


def review_csv() -> bytes:
    items = [i for i in load_review() if i["folder"] == st.session_state.get("folder")]
    df = pd.DataFrame(items or [{"time": "", "problem": "", "where": "", "why": "", "rules": ""}])
    return df.to_csv(index=False).encode("utf-8-sig")  # utf-8-sig opens cleanly in Excel


def clean_zip() -> bytes:
    buf = io.BytesIO()
    folder = Path(st.session_state.folder)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files_in(folder):
            z.write(p, Path("data") / p.relative_to(folder))
        if FHIR_DIR.exists():
            for p in sorted(FHIR_DIR.glob("*.json")):
                z.write(p, Path("health_records_fhir") / p.name)
        items = [i for i in load_review() if i["folder"] == st.session_state.folder]
        if items:
            z.writestr("review_list.csv", review_csv())
    return buf.getvalue()


# =====================================================================================  layout pieces
def set_lang(lang: str):
    """Switch language from code (the picker widget is updated on the next run)."""
    st.session_state.lang = lang
    st.session_state._lang_next = lang


def header():
    nxt = st.session_state.pop("_lang_next", None)
    if nxt:
        st.session_state.lang_picker = "Français" if nxt == "fr" else "English"
    left, right = st.columns([5, 1.4], vertical_alignment="center")
    left.markdown(f"### {tr('app_name')}")
    choice = right.segmented_control(tr("lang_label"), ["English", "Français"],
                                     default="English" if L() == "en" else "Français",
                                     key="lang_picker", label_visibility="collapsed")
    new = "fr" if choice == "Français" else "en"
    if new != L():
        st.session_state.lang = new
        st.rerun()
    i = STEP_KEYS.index(st.session_state.step)
    items = []
    for j, name in enumerate(tr("steps")):
        cls = "current" if j == i else "done" if j < i else ""
        mark = "✓" if j < i else str(j + 1)
        cur = ' aria-current="step"' if j == i else ""
        items.append(f'<li class="{cls}"{cur}><span class="n">{mark}</span>{html.escape(name)}</li>')
    st.markdown(f'<ol class="stepper" aria-label="{tr("step_of", i=i + 1, n=5)}">{"".join(items)}</ol>',
                unsafe_allow_html=True)


def glossary_box():
    with st.expander(f"{tr('terms')}"):
        for w, d in GLOSSARY[L()].items():
            st.markdown(f"**{w}**: {d}")


def it_details():
    """Everything from the original dashboard, for technical colleagues."""
    report = st.session_state.report
    s = report["scores"]
    with st.expander(f"{tr('it_details')}"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Readiness", f"{s['readiness_pct']}%", help=GLOSSARY[L()]["readiness"])
        c2.metric("Coverage", f"{s['coverage_pct']}%", help=GLOSSARY[L()]["coverage"])
        c3.metric("Requirements assessed", s["requirements_assessed"])
        c4.metric("Passed", s["requirements_passed"])
        t1, t2, t3, t4 = st.tabs([tr("tab_rules"), tr("tab_agents"), tr("tab_fhir"), tr("tab_raw")])
        with t1:
            df = pd.DataFrame([{tr("rule"): r, tr("status"): ("" + tr("passed")) if v == "passed"
                                else ("" + tr("failed"))} for r, v in sorted(s["per_requirement"].items())])
            st.dataframe(df, hide_index=True)
            findings = report["findings"]
            srcs = sorted({f["source_id"] for f in findings})
            f1, f2 = st.columns([2, 3])
            sev_pick = f1.multiselect("Severity", ["low", "medium", "high"], default=["medium", "high"])
            src_pick = f2.multiselect("Source", srcs, default=srcs)
            shown = [f for f in findings if f["severity"] in sev_pick and f["source_id"] in src_pick]
            st.dataframe(pd.DataFrame([{k: f[k] for k in ("requirement_id", "source_id", "severity", "message")}
                                       for f in shown]), hide_index=True)
        with t2:
            agents = report.get("agents", {})
            cols = st.columns(max(len(agents), 1))
            names = {"legacy": tr("agent_legacy"), "data": tr("agent_data"),
                     "standardization": tr("agent_standardization")}
            for col, (key, a) in zip(cols, agents.items()):
                fs = a["findings"]
                bad = sum(x["severity"] != "low" for x in fs)
                col.markdown(names.get(key, key))
                col.metric("Findings", len(fs), delta=f"{bad} issues" if bad else "clean",
                           delta_color="inverse" if bad else "normal")
                if "sources" in a:
                    col.caption(f"{len(a['sources'])} sources: " + ", ".join(
                        x["source_id"] if isinstance(x, dict) else str(x) for x in a["sources"]))
                if "resources_emitted" in a:
                    col.caption(f"{len(a['resources_emitted'])} FHIR resources emitted")
        with t3:
            fhir_tab(report)
        with t4:
            st.json(report, expanded=False)


def fhir_tab(report):
    files = sorted(FHIR_DIR.glob("*.json")) if FHIR_DIR.exists() else []
    st.markdown(f"{len(files)} {term('FHIR')} resources in `{FHIR_DIR}`", unsafe_allow_html=True)
    pick = st.selectbox("Open", [f.name for f in files], key="fhir_pick") if files else None
    if pick:
        st.json(json.loads((FHIR_DIR / pick).read_text()))

    # DocumentReference (clinical-note PDFs) with a first-page preview
    st.markdown("##### Clinical note PDFs (DocumentReference)")
    docrefs = sorted(FHIR_DIR.glob("DocumentReference-*.json")) if FHIR_DIR.exists() else []
    if not docrefs:
        st.caption("No DocumentReference resources found. Add PDFs under `<folder>/reports/` and re-run.")
        return
    dpick = st.selectbox("Document", [f.stem.removeprefix("DocumentReference-") for f in docrefs], key="doc_pick")
    dref = json.loads((FHIR_DIR / f"DocumentReference-{dpick}.json").read_text())
    pdf_path = Path(report["folder"]) / "reports" / f"{dpick}.pdf"
    pc, jc = st.columns([2, 3])
    with pc:
        if pdf_path.exists():
            try:
                import pymupdf
                with pymupdf.open(pdf_path) as doc:
                    png = doc[0].get_pixmap(dpi=110).tobytes("png")
                st.image(png, caption=f"{pdf_path.name} (page 1)", width="stretch")
            except Exception as e:
                st.warning(f"Could not render preview: {e}")
            st.caption(f"File: `{pdf_path.resolve()}`")
        else:
            st.warning(f"PDF not found at `{pdf_path}` (output may be from a different folder).")
    with jc:
        for c in dref.get("content", []):  # don't dump the base64 payload
            a = c.get("attachment", {})
            if "data" in a:
                a["data"] = f"<base64, {len(a['data'])} chars>"
        st.json(dref)


# =====================================================================================  step 1: welcome
def page_welcome():
    failure = st.session_state.pop("run_error", None)
    if failure:
        st.error(f"**{tr('run_failed')}.** {tr('run_failed_body')}")
        with st.expander(tr("tech")):
            st.code(failure)
    st.markdown(f'<div class="hero"><h1>{html.escape(tr("welcome_title"))}</h1>'
                f'<p>{html.escape(tr("welcome_body"))}</p></div>', unsafe_allow_html=True)
    demo, own = st.columns(2, gap="large")
    with demo.container(border=True):
        st.markdown(f"#### {tr('demo_title')}")
        st.write(tr("demo_body"))
        if st.button(tr("demo_a"), type="primary", width="stretch"):
            ws = new_workspace("demo")
            shutil.copytree(DEMOS["a"], ws, dirs_exist_ok=True)  # demo works on a copy: originals stay untouched
            start_run(str(ws), "demo")
            st.rerun()
    with own.container(border=True):
        st.markdown(f"#### {tr('own_title')}")
        st.write(tr("own_body"))
        ups = st.file_uploader(tr("upload_label"), type=["csv", "db", "sqlite", "json", "pdf"],
                               accept_multiple_files=True, help=tr("upload_help"))
        if st.button(tr("upload_go"), type="primary", disabled=not ups, width="stretch"):
            ws = new_workspace("upload")
            for u in ups:
                dest = ws / "reports" if u.name.lower().endswith(".pdf") else ws
                dest.mkdir(exist_ok=True)
                (dest / Path(u.name).name).write_bytes(u.getvalue())
            start_run(str(ws), "upload")
            st.rerun()
        with st.expander(tr("folder_expander")):
            known = sorted(str(p).replace("\\", "/") for p in Path("data").iterdir()
                           if p.is_dir() and p.name not in ("workspace", "backups", "fhir_output", "synthea_raw"))
            pick = st.selectbox(tr("folder_pick"), [""] + known)
            path = st.text_input(tr("folder_label"), value=pick)
            st.caption(tr("folder_warn"))
            if st.button(tr("folder_go"), disabled=not path):
                if Path(path).is_dir():
                    start_run(path, "folder")
                    st.rerun()
                else:
                    st.error(tr("folder_missing"))
    with st.expander(f"{tr('settings')}"):
        st.session_state.use_llm = st.checkbox(tr("use_llm"), value=st.session_state.get("use_llm", False),
                                               help=tr("use_llm_help"))
    glossary_box()


# =====================================================================================  step 2: running
def page_running():
    keys = AGENT_KEYS + (["llm"] if st.session_state.get("use_llm") else [])
    with st.status(tr("running_title"), expanded=True) as status:
        bar = st.progress(0, text=tr("running_title"))
        lines = {k: st.empty() for k in keys}
        for k in keys:
            lines[k].markdown(f"{tr('waiting')} · {tr('agent_' + k)}")
        seen = []

        def on_step(name):
            for k in seen:
                lines[k].markdown(f"{tr('done')} · {tr('agent_' + k)}")
            seen.append(name)
            lines[name].markdown(f"{tr('working')} · {tr('agent_' + name)}")
            bar.progress(int(100 * (len(seen) - 1) / len(keys)), text=tr("agent_" + name).split(":")[0].strip("*"))

        st.session_state.pop("first_report", None)
        try:
            run_checks(on_step)
            failure = None
            for k in seen:
                lines[k].markdown(f"{tr('done')} · {tr('agent_' + k)}")
            bar.progress(100, text=tr("running_done"))
            status.update(label=tr("running_done"), state="complete")
        except Exception:
            import traceback
            failure = traceback.format_exc()
            status.update(label=tr("run_failed"), state="error", expanded=False)
    if failure:  # back to the start, where the message is shown in full
        st.session_state.run_error = failure
        go_to("welcome")
        st.rerun()
    go_to("overview")
    st.rerun()


# =====================================================================================  step 3: overview
def counts():
    issues = st.session_state.issues[L()]
    fixable = [i for i in issues if i["fix_available"]]
    return issues, fixable, [i for i in issues if not i["fix_available"]]


def page_overview():
    report = st.session_state.report
    s = report["scores"]
    issues, fixable, review = counts()
    pct = s["readiness_pct"]
    n, k, m = len(issues), len(fixable), len(review)

    g, txt = st.columns([2, 3], vertical_alignment="center")
    with g:
        st.plotly_chart(gauge(pct), config={"displayModeBar": False})
    with txt:
        st.markdown(f'<div class="headline">{_md_bold(tr("headline", pct=f"{pct:g}"))}</div>', unsafe_allow_html=True)
        if not n:
            st.markdown(f"### {tr('summary_none')}")
        else:
            rp = tr("summary_review", m=m) if m else ""
            st.markdown("### " + tr("summary", n=n, issue_s=tr("issue") if n == 1 else tr("issues"), k=k,
                                    review_part=rp))
        if s["coverage_pct"] < 60:
            st.warning(tr("coverage_low"))
        b1, b2 = st.columns([2, 1])
        if b1.button(tr("see_issues"), type="primary", width="stretch", disabled=not n):
            go_to("issues")
            st.rerun()
        if b2.button(tr("start_over"), width="stretch"):
            reset()
            st.rerun()
    k1, k2, k3 = st.columns(3)
    k1.metric(tr("kpi_files"), len(files_in(st.session_state.folder)), help=tr("kpi_files_help"))
    k2.metric(tr("kpi_issues"), n, help=tr("kpi_issues_help"))
    k3.metric(tr("kpi_fixable"), k, help=tr("kpi_fixable_help"))
    glossary_box()
    it_details()


def _md_bold(s: str) -> str:
    """**x** -> <strong>x</strong> for text placed inside raw HTML."""
    parts = html.escape(s).split("**")
    return "".join(f"<strong>{p}</strong>" if i % 2 else p for i, p in enumerate(parts))


# =====================================================================================  step 4: issues
def state_of(issue):
    return st.session_state.outcomes.get(issue["key"], {}).get("state")


def is_handled(issue):
    return state_of(issue) in ("fixed", "flagged", "ok")


def preview_table(rows: list[dict]):
    """Affected rows; empty cells are spelled out so nobody has to guess what a blank means."""
    if rows:
        df = pd.DataFrame(rows)
        if "row" in df.columns:
            df = df.rename(columns={"row": "#"})
        empty = tr("empty_cell")
        df = df.map(lambda v: empty if v is None or v == "" or (isinstance(v, float) and pd.isna(v)) else str(v))
        st.dataframe(df, hide_index=True)


def issue_card(issue: dict, idx: int):
    key = issue["key"]
    out = st.session_state.outcomes.get(key, {})
    state = out.get("state")
    loc = issue["location"]
    with st.container(border=True):
        kind = {"fixed": "fixed", "flagged": "flagged", "ok": "ok"}.get(state, issue["status"])
        label = {"fixed": tr("badge_fixed"), "flagged": tr("badge_flagged"), "ok": tr("badge_ok"),
                 "problem": tr("badge_problem"), "maybe_ok": tr("badge_maybe")}[kind]
        st.markdown(badge(kind, label), unsafe_allow_html=True)
        st.markdown(f"#### {issue['title']}")
        st.markdown(f"**{tr('where')}:** {issue['where']}")
        st.markdown(f"**{tr('why')}:** {issue['why_it_matters']}")
        ex = issue.get("explanation")
        if ex and ex.get("summary"):
            st.caption(f"{tr('ai_says')}: {ex['summary']} {ex.get('impact', '')}")

        err = st.session_state.pop(f"err|{key}", None)
        if err:
            st.error(tr("fix_failed"))

        if state == "fixed":
            res = out["result"] or {}
            if res.get("changed"):
                ch = res["changed"]
                st.success(tr("fixed_msg", n=ch, change_s=tr("change") if ch == 1 else tr("changes")))
                if res.get("note") == "ambiguous_day_month":
                    st.warning(tr("ambiguous_dates"))
                b, a = st.columns(2)
                with b:
                    st.markdown(f"**{tr('before')}**")
                    preview_table(res.get("before", [])[:10])
                with a:
                    removed = issue["fix_action"]["kind"] == "remove_duplicates"
                    st.markdown(f"**{tr('after') if removed else tr('after_plain')}**")
                    if not removed:
                        preview_table(res.get("after", [])[:10])
                if res.get("backup"):
                    st.caption(tr("backup_at", p=res["backup"]))
            else:
                st.success(tr("fixed_nothing"))
            if st.button(tr("undo_btn"), key=f"undo|{key}"):
                undo_fix(issue)
                st.rerun()
        elif state in ("flagged", "ok"):
            st.info(tr("flagged_msg") if state == "flagged" else tr("ok_msg"))
            if st.button(tr("undo_btn"), key=f"undo|{key}"):
                unflag(issue) if state == "flagged" else st.session_state.outcomes.pop(key, None)
                st.rerun()
        else:
            if loc.get("preview"):
                total = loc.get("total") or len(loc.get("rows", []))
                st.caption(tr("lines_concerned", k=len(loc["preview"]), n=max(total, len(loc["preview"]))))
                preview_table(loc["preview"])
            action = issue["fix_action"]
            if action and action["kind"] == "fill_missing":
                fill_form(issue)
            elif action:
                st.markdown(f"**{tr('what_we_do')}:** {issue['fix_label']}")
                c1, c2, _ = st.columns([1.2, 1.2, 2])
                if c1.button(tr("fix_btn"), key=f"fix|{key}", type="primary", width="stretch"):
                    if do_fix(issue):
                        rescore()
                        st.toast(tr("badge_fixed"))
                    st.rerun()
                if c2.button(tr("flag_btn"), key=f"flag|{key}", width="stretch"):
                    flag(issue)
                    st.rerun()
            else:
                st.markdown(f"{issue['fix_label']}")
                c1, c2, _ = st.columns([1.2, 1.2, 2])
                primary_flag = issue["status"] == "problem"
                if c1.button(tr("flag_btn"), key=f"flag|{key}", width="stretch",
                             type="primary" if primary_flag else "secondary"):
                    flag(issue)
                    st.rerun()
                if c2.button(tr("ok_btn"), key=f"ok|{key}", width="stretch",
                             type="secondary" if primary_flag else "primary"):
                    record(key, "ok")
                    st.rerun()

        with st.expander(tr("tech")):
            st.markdown(f"{term('requirement', tr('tech_rule'))}: `{', '.join(issue['requirement_ids'])}`",
                        unsafe_allow_html=True)
            if loc.get("path"):
                st.caption(f"`{loc['path']}`")
            if issue.get("fix_action"):
                st.json(issue["fix_action"], expanded=False)
            st.json(issue["findings"], expanded=False)


def fill_form(issue: dict):
    a = issue["fix_action"]
    extra = [c for c in (issue["location"].get("preview") or [{}])[0] if c not in ("row", a["column"])]
    todo = fixes.find_missing(a["path"], a["column"], a.get("table"), extra)
    st.markdown(f"**{tr('what_we_do')}:** {issue['fix_label']}")
    if not todo:
        st.success(tr("fill_none"))
        record(issue["key"], "fixed", st.session_state.outcomes.get(issue["key"], {}).get("result"))
        return
    choices = a.get("choices") or []
    with st.form(f"form|{issue['key']}", border=False):
        values = {}
        for r in todo:
            who = " · ".join(str(r[c]) for c in extra if r.get(c) not in (None, ""))
            label = f"#{r['row']} · {who}" if who else f"#{r['row']}"
            if choices:
                v = st.selectbox(label, choices, index=None, placeholder=tr("fill_choose"),
                                 key=f"fill|{issue['key']}|{r['index']}")
            else:
                v = st.text_input(label, key=f"fill|{issue['key']}|{r['index']}", placeholder=tr("fill_type"))
            values[r["index"]] = v
        c1, c2, _ = st.columns([1.2, 1.2, 2])
        save = c1.form_submit_button(tr("fill_save"), type="primary", width="stretch")
        flag_it = c2.form_submit_button(tr("flag_btn"), width="stretch")
    if save and any(values.values()):
        if do_fix(issue, values):
            rescore()
            st.toast(tr("badge_fixed"))
        st.rerun()
    if flag_it:
        flag(issue)
        st.rerun()


def page_issues():
    issues, fixable, _ = counts()
    n = len(issues)
    h = sum(is_handled(i) for i in issues)
    st.markdown(f"## {tr('issues_title')}")
    top1, top2 = st.columns([3, 2], vertical_alignment="center")
    with top1:
        st.progress(h / n if n else 1.0, text=tr("handled", h=h, n=n))
        st.markdown(tr("score_now", now=f"{score_now():g}", before=f"{score_before():g}"))
    one_click = [i for i in fixable if i["fix_action"]["kind"] != "fill_missing" and not is_handled(i)]
    with top2:
        if st.button(tr("fix_all"), type="primary", width="stretch", disabled=not one_click,
                     help=tr("fix_all_help")):
            done = sum(do_fix(i, quiet=True) for i in one_click)
            rescore()
            st.toast(tr("fix_all_done", n=done))
            st.rerun()

    f1, f2 = st.columns([2, 3])
    opts = {"todo": tr("show_todo"), "all": tr("show_all"), "done": tr("show_done")}
    view = f1.segmented_control(tr("show"), list(opts), format_func=opts.get, default="todo", key="view") or "todo"
    all_files = sorted({i["location"]["file"] for i in issues})
    pick = f2.multiselect(tr("files_filter"), all_files, default=all_files, key="file_filter")
    shown = [i for i in issues if i["location"]["file"] in pick and
             (view == "all" or (view == "todo") != is_handled(i))]
    if not shown:
        st.info(tr("nothing_here"))
    for idx, issue in enumerate(shown):
        issue_card(issue, idx)

    st.divider()
    with st.expander(f"{tr('review_list')}"):
        items = [i for i in load_review() if i["folder"] == st.session_state.folder]
        items += [{"problem": str(p)} for p in st.session_state.report.get("pending_review", [])]
        if not items:
            st.caption(tr("review_empty"))
        else:
            st.dataframe(pd.DataFrame(items)[[c for c in ("time", "problem", "where") if c in items[0]]],
                         hide_index=True)
            st.download_button(tr("review_download"), review_csv(), "review_list.csv", "text/csv")
    c1, c2 = st.columns([2, 1])
    if c1.button(tr("finish"), type="primary", width="stretch"):
        go_to("done")
        st.rerun()
    if c2.button(tr("start_over"), width="stretch"):
        reset()
        st.rerun()


# =====================================================================================  step 5: done
def page_done():
    issues, _, _ = counts()
    states = [state_of(i) for i in issues]
    fixed, flagged, ok = states.count("fixed"), states.count("flagged"), states.count("ok")
    open_ = len(issues) - fixed - flagged - ok
    if not st.session_state.get("balloons_shown"):
        st.balloons()
        st.session_state.balloons_shown = True
    st.markdown(f'<div class="hero"><h1>{html.escape(tr("done_title"))}</h1>'
                f'<p>{_md_bold(tr("done_body", now=f"{score_now():g}", before=f"{score_before():g}"))}</p></div>',
                unsafe_allow_html=True)
    if open_:
        st.info(tr("done_open_note", n=open_))
    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(gauge(score_now()), config={"displayModeBar": False})
    with g2:
        labels = [f"{tr('done_fixed')}", f"{tr('done_flagged')}", f"{tr('done_ok')}", f"{tr('done_open')}"]
        st.plotly_chart(donut(labels, [fixed, flagged, ok, open_], [GREEN, RED, "#64748b", AMBER],
                              f"<b>{fixed + flagged + ok}/{len(issues)}</b>"), config={"displayModeBar": False})
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(labels[0], fixed)
    m2.metric(labels[1], flagged)
    m3.metric(labels[2], ok)
    m4.metric(labels[3], open_)
    d1, d2, d3 = st.columns(3)
    d1.download_button(tr("download_zip"), clean_zip(), "AIRS-clean-data.zip", "application/zip", type="primary", width="stretch", help=tr("download_zip_help"))
    d2.download_button(tr("review_download"), review_csv(), "review_list.csv", "text/csv",
                       width="stretch")
    d3.download_button(tr("download_report"), json.dumps(st.session_state.report, indent=2, default=str),
                       "airs_report.json", "application/json", width="stretch")
    b1, b2 = st.columns(2)
    if b1.button(tr("back_issues"), width="stretch"):
        go_to("issues")
        st.rerun()
    if b2.button(tr("start_over"), width="stretch"):
        reset()
        st.rerun()
    it_details()


# =====================================================================================  router
header()
step = st.session_state.step
if step != "welcome" and step != "running" and "report" not in st.session_state:
    step = "welcome"
{"welcome": page_welcome, "running": page_running, "overview": page_overview,
 "issues": page_issues, "done": page_done}[step]()

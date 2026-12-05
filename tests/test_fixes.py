import shutil, json
from pathlib import Path
import pandas as pd
from airs import fixes

SRC = Path("data/hospital_corrupted")


def _copy(tmp_path):
    work = tmp_path / "h"
    shutil.copytree(SRC, work)
    return work, tmp_path / "backups"


def test_fix_duplicates_csv_keeps_backup(tmp_path):
    work, bk = _copy(tmp_path)
    csv = work / "lab_results.csv"
    before = csv.read_bytes()
    r = fixes.fix_duplicates(str(csv), backup_root=bk)
    assert r["changed"] == 3
    assert Path(r["backup"]).read_bytes() == before          # original saved untouched
    assert not pd.read_csv(csv).duplicated().any()
    assert fixes.undo(r) and csv.read_bytes() == before       # undo restores it exactly


def test_fix_negative_values_blanks_sentinel(tmp_path):
    work, bk = _copy(tmp_path)
    r = fixes.fix_negative_values(str(work / "lab_results.csv"), "VALUE", backup_root=bk)
    assert r["changed"] == 1 and r["before"][0]["VALUE"] == "-999" and r["after"][0]["VALUE"] == ""


def test_fix_date_format_day_first(tmp_path):
    work, bk = _copy(tmp_path)
    js = work / "patient_records.json"
    r = fixes.fix_date_format(str(js), "birth_date", backup_root=bk)
    assert r["changed"] == 3 and r["note"] is None
    dates = [x["birth_date"] for x in json.loads(js.read_text())]
    assert "1983-10-23" in dates and not any("/" in d for d in dates)


def test_missing_gender_prompt_then_fill(tmp_path):
    work, bk = _copy(tmp_path)
    db = str(work / "legacy_ehr.db")
    todo = fixes.fix_missing_gender_prompt(db, table="patients")
    assert len(todo) == 2
    r = fixes.fix_missing_gender_prompt(db, table="patients", values={todo[0]["index"]: "F"}, backup_root=bk)
    assert r["changed"] == 1
    assert len(fixes.find_missing(db, "GENDER", "patients")) == 1


def test_fix_unit_translates_only_known(tmp_path):
    work = tmp_path / "b"
    shutil.copytree("data/hospital_b_corrupted", work)
    r = fixes.fix_unit(str(work / "biologie.csv"), "unite", backup_root=tmp_path / "bk")
    assert r["changed"] > 0
    units = set(pd.read_csv(work / "biologie.csv")["unite"])
    assert "milligrammes/decilitre" not in units


def test_nothing_to_fix_makes_no_backup(tmp_path):
    work, bk = _copy(tmp_path)
    r = fixes.fix_unit(str(work / "lab_results.csv"), "UNITS", backup_root=bk)
    assert r["changed"] == 0 and r["backup"] is None and not bk.exists()


def test_guess_day_first():
    assert fixes.guess_day_first(["23/10/1983"]) == (True, True)
    assert fixes.guess_day_first(["10/23/1983"]) == (False, True)
    assert fixes.guess_day_first(["03/04/2020"]) == (True, False)

"""One-click fixes. Each function:

* backs the file up to ``data/backups/<timestamp>/`` BEFORE writing anything,
* changes only the cells / rows it is meant to change,
* returns a dict describing what changed (``changed``, ``before``, ``after``, ``backup``, ...)
  so the UI can show a before/after view and offer Undo.

If there is nothing to change, the file is not touched and no backup is made.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from dateutil import parser as dateparser

from airs.fixes import tables as T
from airs.standardization.normalize import UCUM_MAP


def _result(action, path, changed, before, after, backup=None, table=None, column=None, note=None):
    return {"action": action, "file": str(path), "table": table, "column": column,
            "changed": changed, "before": before, "after": after, "backup": backup, "note": note}


# ======================================================================= duplicates (D02)
def fix_duplicates(path: str, table: str | None = None, backup_root: Path | None = None) -> dict:
    """Remove rows that are exact copies of an earlier row. Keeps the first copy."""
    kind = T.kind_of(path)
    if kind == "csv":
        df, enc = T.read_csv_text(path)
        dups = T.duplicate_rows(df)
        before = T.preview(df, dups, kind)
        if not dups:
            return _result("remove_duplicates", path, 0, [], [])
        bk = T.backup(path, backup_root)
        T.write_csv_text(path, df.drop(index=dups), enc)
        return _result("remove_duplicates", path, len(dups), before, [], bk)

    if kind == "json":
        recs, enc = T.read_json_records(path)
        df = pd.DataFrame(recs)
        dups = T.duplicate_rows(df)
        before = T.preview(df, dups, kind)
        if not dups:
            return _result("remove_duplicates", path, 0, [], [])
        bk = T.backup(path, backup_root)
        drop = set(dups)
        T.write_json_records(path, [r for i, r in enumerate(recs) if i not in drop], enc)
        return _result("remove_duplicates", path, len(dups), before, [], bk)

    if kind == "sqlite":
        tables = [table] if table else list(T.sqlite_tables(path))
        found = {}
        for t in tables:
            df = T.read_sqlite_table(path, t)
            d = T.duplicate_rows(df)
            if d:
                found[t] = (d, T.preview(df, d, kind))
        if not found:
            return _result("remove_duplicates", path, 0, [], [], table=table)
        bk = T.backup(path, backup_root)
        con = sqlite3.connect(path)
        try:
            for t, (rows, _) in found.items():
                con.executemany(f'DELETE FROM "{t}" WHERE rowid = ?', [(int(r),) for r in rows])
            con.commit()
        finally:
            con.close()
        before = [dict(p, table=t) for t, (_, prev) in found.items() for p in prev]
        return _result("remove_duplicates", path, sum(len(r) for r, _ in found.values()),
                       before, [], bk, table=table or ", ".join(found))

    raise ValueError(f"Cannot remove duplicates from a {kind} file")


# ======================================================================= missing values (D01)
def find_missing(path: str, column: str, table: str | None = None, id_column=None) -> list[dict]:
    """Rows where `column` is empty, with a person-readable row number and an id to recognise them.

    `id_column` is one column name or a list of names to show next to each row (e.g. id and name)."""
    kind = T.kind_of(path)
    df = T.load(path, table)
    if df is None or column not in df.columns:
        return []
    rows = T.missing_rows(df, column)
    ids = [id_column] if isinstance(id_column, str) else list(id_column or [])
    show = [c for c in ids + [column] if c and c in df.columns]
    return [{"index": int(i) if not isinstance(i, str) else i, **p}
            for i, p in zip(rows, T.preview(df, rows, kind, show, limit=len(rows)))]


def fix_missing_values(path: str, column: str, values: dict, table: str | None = None,
                       backup_root: Path | None = None) -> dict:
    """Write the values a person typed in for empty cells. `values` maps row index -> new value.

    Only cells that are still empty are written; existing data is never overwritten."""
    kind = T.kind_of(path)
    values = {k: v for k, v in values.items() if v not in (None, "")}
    if not values:
        return _result("fill_missing", path, 0, [], [], table=table, column=column)

    if kind == "csv":
        df, enc = T.read_csv_text(path)
        idx = [int(i) for i in values if str(df.at[int(i), column]).strip() == ""]
        if not idx:
            return _result("fill_missing", path, 0, [], [], column=column)
        before = T.preview(df.replace("", pd.NA), idx, kind)
        bk = T.backup(path, backup_root)
        for i in idx:
            df.at[i, column] = str(values[i] if i in values else values[str(i)])
        T.write_csv_text(path, df, enc)
        return _result("fill_missing", path, len(idx), before, T.preview(df, idx, kind), bk, column=column)

    if kind == "json":
        recs, enc = T.read_json_records(path)
        idx = [int(i) for i in values if recs[int(i)].get(column) in (None, "")]
        if not idx:
            return _result("fill_missing", path, 0, [], [], column=column)
        before = [{"row": i + 1, **recs[i]} for i in idx]
        bk = T.backup(path, backup_root)
        for i in idx:
            recs[i][column] = values[i] if i in values else values[str(i)]
        T.write_json_records(path, recs, enc)
        return _result("fill_missing", path, len(idx), before,
                       [{"row": i + 1, **recs[i]} for i in idx], bk, column=column)

    if kind == "sqlite":
        if not table:
            raise ValueError("table is required for SQLite")
        df = T.read_sqlite_table(path, table)
        idx = [int(i) for i in values if int(i) in df.index and pd.isna(df.at[int(i), column])]
        if not idx:
            return _result("fill_missing", path, 0, [], [], table=table, column=column)
        before = T.preview(df, idx, kind)
        bk = T.backup(path, backup_root)
        con = sqlite3.connect(path)
        try:
            con.executemany(f'UPDATE "{table}" SET "{column}" = ? WHERE rowid = ? AND "{column}" IS NULL',
                            [(values[i] if i in values else values[str(i)], i) for i in idx])
            con.commit()
        finally:
            con.close()
        after = T.preview(T.read_sqlite_table(path, table), idx, kind)
        return _result("fill_missing", path, len(idx), before, after, bk, table=table, column=column)

    raise ValueError(f"Cannot fill values in a {kind} file")


def fix_missing_gender_prompt(path: str, rows: list | None = None, values: dict | None = None,
                              column: str = "GENDER", table: str | None = None,
                              backup_root: Path | None = None):
    """Gender can't be guessed, so this is a two-step fix.

    * ``values`` is None  -> returns the rows that need a person to choose a value (the "prompt").
    * ``values`` is given -> writes those values (with a backup) and returns the change summary.
    ``rows`` optionally limits the prompt to some row indexes."""
    if values is None:
        found = find_missing(path, column, table)
        return [r for r in found if rows is None or r["index"] in rows]
    return fix_missing_values(path, column, values, table, backup_root)


# ======================================================================= impossible values (D04)
def fix_negative_values(path: str, column: str, table: str | None = None,
                        backup_root: Path | None = None) -> dict:
    """Blank out negative numbers (e.g. -999 'no value' placeholders) so AI tools don't learn them
    as real measurements. The cell becomes empty, which is honest: the value is unknown."""
    kind = T.kind_of(path)
    if kind == "csv":
        df, enc = T.read_csv_text(path)
        rows = T.negative_rows(df, column)
        if not rows:
            return _result("blank_negative", path, 0, [], [], column=column)
        before = T.preview(df, rows, kind)
        bk = T.backup(path, backup_root)
        for i in rows:
            df.at[i, column] = ""
        T.write_csv_text(path, df, enc)
        return _result("blank_negative", path, len(rows), before, T.preview(df, rows, kind), bk, column=column)

    if kind == "json":
        recs, enc = T.read_json_records(path)
        rows = T.negative_rows(pd.DataFrame(recs), column)
        if not rows:
            return _result("blank_negative", path, 0, [], [], column=column)
        before = [{"row": i + 1, **recs[i]} for i in rows]
        bk = T.backup(path, backup_root)
        for i in rows:
            recs[i][column] = None
        T.write_json_records(path, recs, enc)
        return _result("blank_negative", path, len(rows), before, [{"row": i + 1, **recs[i]} for i in rows],
                       bk, column=column)

    if kind == "sqlite":
        if not table:
            raise ValueError("table is required for SQLite")
        df = T.read_sqlite_table(path, table)
        rows = T.negative_rows(df, column)
        if not rows:
            return _result("blank_negative", path, 0, [], [], table=table, column=column)
        before = T.preview(df, rows, kind)
        bk = T.backup(path, backup_root)
        con = sqlite3.connect(path)
        try:
            con.executemany(f'UPDATE "{table}" SET "{column}" = NULL WHERE rowid = ?', [(int(i),) for i in rows])
            con.commit()
        finally:
            con.close()
        return _result("blank_negative", path, len(rows), before,
                       T.preview(T.read_sqlite_table(path, table), rows, kind), bk, table=table, column=column)

    raise ValueError(f"Cannot fix values in a {kind} file")


# ======================================================================= dates (D03 / S03)
def guess_day_first(values) -> tuple[bool, bool]:
    """Decide whether 03/04/2020 means 3 April (day first) or March 4 (month first).

    Returns (day_first, certain). If any value has a first part above 12 it must be day-first;
    if any has a second part above 12 it must be month-first. Otherwise we default to day-first
    (the European convention) and report that we are not certain."""
    first_big = second_big = False
    for v in values:
        parts = str(v).split("/")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            first_big |= int(parts[0]) > 12
            second_big |= int(parts[1]) > 12
    if first_big and not second_big:
        return True, True
    if second_big and not first_big:
        return False, True
    return True, False


def _to_iso(value, day_first: bool):
    s = str(value)
    if "/" not in s[:10]:
        return value
    try:
        return dateparser.parse(s, dayfirst=day_first).date().isoformat()
    except Exception:
        return value


def fix_date_format(path: str, column: str, backup_root: Path | None = None) -> dict:
    """Rewrite dates like 23/10/1983 as 1983-10-23 (the international YYYY-MM-DD form).

    Works on JSON record lists and CSV files. Dates already written with dashes are left alone."""
    kind = T.kind_of(path)
    if kind == "json":
        recs, enc = T.read_json_records(path)
        rows = [i for i, r in enumerate(recs) if r.get(column) and "/" in str(r[column])[:10]]
        if not rows:
            return _result("iso_dates", path, 0, [], [], column=column)
        day_first, certain = guess_day_first(recs[i][column] for i in rows)
        before = [{"row": i + 1, column: recs[i][column]} for i in rows]
        bk = T.backup(path, backup_root)
        for i in rows:
            recs[i][column] = _to_iso(recs[i][column], day_first)
        T.write_json_records(path, recs, enc)
        after = [{"row": i + 1, column: recs[i][column]} for i in rows]
    elif kind == "csv":
        df, enc = T.read_csv_text(path)
        rows = T.slash_date_rows(df.replace("", pd.NA), column)
        if not rows:
            return _result("iso_dates", path, 0, [], [], column=column)
        day_first, certain = guess_day_first(df.at[i, column] for i in rows)
        before = T.preview(df, rows, kind, [column], limit=len(rows))
        bk = T.backup(path, backup_root)
        for i in rows:
            df.at[i, column] = _to_iso(df.at[i, column], day_first)
        T.write_csv_text(path, df, enc)
        after = T.preview(df, rows, kind, [column], limit=len(rows))
    else:
        raise ValueError(f"Cannot fix dates in a {kind} file")
    note = None if certain else "ambiguous_day_month"
    return _result("iso_dates", path, len(rows), before, after, bk, column=column, note=note)


# ======================================================================= units (S02)
def unit_translations(units) -> dict:
    """Units that have a known standard spelling different from how they are written."""
    out = {}
    for u in units:
        s = str(u).strip()
        if s in UCUM_MAP and UCUM_MAP[s] != s:
            out[u] = UCUM_MAP[s]
    return out


def fix_unit(path: str, column: str, backup_root: Path | None = None) -> dict:
    """Rewrite units to their standard spelling, e.g. 'milligrammes/decilitre' -> 'mg/dL'.

    Only units with a known, exact equivalent are changed. Values are never converted."""
    if T.kind_of(path) != "csv":
        raise ValueError("Unit fixes are supported on CSV files")
    df, enc = T.read_csv_text(path)
    mapping = unit_translations(df[column].unique())
    rows = [i for i, v in df[column].items() if v in mapping]
    if not rows:
        return _result("standard_units", path, 0, [], [], column=column)
    before = T.preview(df, rows, "csv")
    bk = T.backup(path, backup_root)
    df[column] = df[column].map(lambda v: mapping.get(v, v))
    T.write_csv_text(path, df, enc)
    return _result("standard_units", path, len(rows), before, T.preview(df, rows, "csv"), bk, column=column,
                   note=", ".join(f"{a} → {b}" for a, b in mapping.items()))


def undo(result: dict) -> bool:
    """Restore the file from the backup made by a fix. Returns False if there is nothing to undo."""
    if not result or not result.get("backup") or not Path(result["backup"]).exists():
        return False
    T.restore(result["backup"], result["file"])
    return True

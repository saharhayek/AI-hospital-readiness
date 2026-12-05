import pandas as pd, sqlite3, shutil, json, random
from pathlib import Path

SRC = Path("data/hospital_clean")
DST = Path("data/hospital_corrupted")
if DST.exists(): shutil.rmtree(DST)
shutil.copytree(SRC, DST)

random.seed(42)
manifest = {"injected": []}

# D01 missing: blank gender for 2 patients in SQLite
con = sqlite3.connect(DST/"legacy_ehr.db")
pids = [r[0] for r in con.execute("SELECT Id FROM patients LIMIT 2")]
for pid in pids:
    con.execute("UPDATE patients SET GENDER=NULL WHERE Id=?", (pid,))
    manifest["injected"].append({"id":"D01","source":"legacy_ehr.db","patient":pid,"field":"GENDER"})
con.commit(); con.close()

# D02 duplicates: copy 3 lab rows
lab = pd.read_csv(DST/"lab_results.csv")
dups = lab.sample(3, random_state=42)
lab = pd.concat([lab, dups], ignore_index=True)
lab.to_csv(DST/"lab_results.csv", index=False)
manifest["injected"].append({"id":"D02","source":"lab_results.csv","count":3})

# D04 invalid: impossible value
lab = pd.read_csv(DST/"lab_results.csv")
lab.loc[0, "VALUE"] = "-999"  # VALUE is a string column (mixed numeric/text in Synthea)
lab.to_csv(DST/"lab_results.csv", index=False)
manifest["injected"].append({"id":"D04","source":"lab_results.csv","row":0})

# S03 date inconsistency: change JSON birth_date format
records = json.loads((DST/"patient_records.json").read_text())
for r in records[:3]:
    r["birth_date"] = pd.to_datetime(r["birth_date"]).strftime("%d/%m/%Y")
(DST/"patient_records.json").write_text(json.dumps(records, indent=2))
manifest["injected"].append({"id":"S03","source":"patient_records.json","count":3})

(DST/"error_manifest.json").write_text(json.dumps(manifest, indent=2))
print(f"Injected {len(manifest['injected'])} error groups.")
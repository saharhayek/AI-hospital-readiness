import pandas as pd, sqlite3, json
from pathlib import Path

SRC = Path("data/synthea_raw")
OUT = Path("data/hospital_clean")
OUT.mkdir(parents=True, exist_ok=True)

patients = pd.read_csv(SRC/"patients.csv").head(10)
ids = set(patients["Id"])
obs = pd.read_csv(SRC/"observations.csv"); obs = obs[obs["PATIENT"].isin(ids)]
enc = pd.read_csv(SRC/"encounters.csv"); enc = enc[enc["PATIENT"].isin(ids)]
cond = pd.read_csv(SRC/"conditions.csv"); cond = cond[cond["PATIENT"].isin(ids)]

# System A: legacy EHR as SQLite
con = sqlite3.connect(OUT/"legacy_ehr.db")
patients.to_sql("patients", con, index=False, if_exists="replace")
enc.to_sql("encounters", con, index=False, if_exists="replace")
cond.to_sql("conditions", con, index=False, if_exists="replace")
con.close()

# System B: lab results as CSV
obs.to_csv(OUT/"lab_results.csv", index=False)

# System D: modern EHR as JSON
records = []
for _, p in patients.iterrows():
    records.append({
        "patient_id": p["Id"],
        "name": f'{p["FIRST"]} {p["LAST"]}',
        "birth_date": p["BIRTHDATE"],
        "gender": p["GENDER"],
    })
(OUT/"patient_records.json").write_text(json.dumps(records, indent=2))
print(f"Built hospital with {len(patients)} patients, {len(obs)} observations.")
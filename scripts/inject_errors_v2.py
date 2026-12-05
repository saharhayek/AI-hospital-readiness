import pandas as pd, sqlite3, json, shutil, random
from pathlib import Path

random.seed(13)
SRC = Path("data/hospital_b_clean"); DST = Path("data/hospital_b_corrupted")
if DST.exists(): shutil.rmtree(DST)
shutil.copytree(SRC, DST)
manifest = {"injected": []}

# D01: wipe sexe for 3 patients
con = sqlite3.connect(DST/"dossier_patient.db")
ids = [r[0] for r in con.execute("SELECT numero_dossier FROM dossiers LIMIT 3")]
for i in ids:
    con.execute("UPDATE dossiers SET sexe=NULL WHERE numero_dossier=?", (i,))
    manifest["injected"].append({"id":"D01","source":"dossier_patient.db","ref":i})
con.commit(); con.close()

# D02: duplicate lab rows
lab = pd.read_csv(DST/"biologie.csv")
dups = lab.sample(4, random_state=1)
lab = pd.concat([lab, dups], ignore_index=True)
lab.to_csv(DST/"biologie.csv", index=False)
manifest["injected"].append({"id":"D02","source":"biologie.csv","count":4})

# D04: impossible lab value
lab = pd.read_csv(DST/"biologie.csv")
lab.loc[0,"resultat"] = -500
lab.to_csv(DST/"biologie.csv", index=False)
manifest["injected"].append({"id":"D04","source":"biologie.csv","row":0})

# S02: non-UCUM unit
lab = pd.read_csv(DST/"biologie.csv")
lab.loc[2,"unite"] = "milligrammes/decilitre"
lab.to_csv(DST/"biologie.csv", index=False)
manifest["injected"].append({"id":"S02","source":"biologie.csv","row":2})

# S03: mixed birth-date formats in JSON
recs = json.loads((DST/"patients_portable.json").read_text())
for r in recs[:3]:
    parts = r["ne_le"].split("/")
    r["ne_le"] = f"{parts[2]}-{parts[1]}-{parts[0]}"  # DD/MM/YYYY -> YYYY-MM-DD
(DST/"patients_portable.json").write_text(json.dumps(recs, ensure_ascii=False, indent=2))
manifest["injected"].append({"id":"S03","source":"patients_portable.json","count":3})

(DST/"error_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
print(f"Injected {len(manifest['injected'])} error groups into Hospital B")
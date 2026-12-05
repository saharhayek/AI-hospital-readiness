import pandas as pd, sqlite3, json, random
from pathlib import Path
from faker import Faker

random.seed(7)
fake = Faker("fr_FR"); Faker.seed(7)
OUT = Path("data/hospital_b_clean")
OUT.mkdir(parents=True, exist_ok=True)

# System A: SQLite with French column names
patients = []
for i in range(1, 11):
    patients.append({
        "numero_dossier": f"DOS{i:04d}",
        "nom_patient": fake.last_name(),
        "prenom": fake.first_name(),
        "date_naissance": fake.date_of_birth(minimum_age=20, maximum_age=90).strftime("%d/%m/%Y"),
        "sexe": random.choice(["H","F"]),
    })
con = sqlite3.connect(OUT/"dossier_patient.db")
pd.DataFrame(patients).to_sql("dossiers", con, index=False, if_exists="replace")
# consultations table with a completely different patient column
cons = []
for p in patients:
    for _ in range(random.randint(1,3)):
        cons.append({
            "ref_dossier": p["numero_dossier"],
            "jour_consult": fake.date_this_year().strftime("%Y%m%d"),
            "motif": random.choice(["bilan","suivi","urgence","contrôle"]),
        })
pd.DataFrame(cons).to_sql("consultations", con, index=False, if_exists="replace")
con.close()

# System B: lab CSV with totally different column names and units
labs = []
for p in patients:
    for _ in range(random.randint(2,5)):
        labs.append({
            "id_dossier": p["numero_dossier"],
            "analyte": random.choice(["Hémoglobine","Glycémie","Créatinine","Cholestérol"]),
            "resultat": round(random.uniform(0.5, 200), 2),
            "unite": random.choice(["g/dL","mmol/L","µmol/L","mg/dL"]),
            "quand": fake.date_time_this_year().isoformat(),
        })
pd.DataFrame(labs).to_csv(OUT/"biologie.csv", index=False)

# System D: JSON per-patient
records = [{"ref": p["numero_dossier"],
            "nom_complet": f'{p["prenom"]} {p["nom_patient"]}',
            "ne_le": p["date_naissance"], "sexe": p["sexe"]}
           for p in patients]
(OUT/"patients_portable.json").write_text(json.dumps(records, indent=2, ensure_ascii=False))
print(f"Hospital B built in {OUT}")
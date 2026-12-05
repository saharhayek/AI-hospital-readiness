import sqlite3, random
from pathlib import Path
from jinja2 import Template
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

TEMPLATE = Template("""
CLINIC: General Medicine — Dr. {{ doctor }}
PATIENT ID: {{ patient_id }}
NAME: {{ name }}
DATE OF VISIT: {{ visit_date }}
DOB: {{ dob }}

CHIEF COMPLAINT:
{{ complaint }}

ASSESSMENT:
Diagnosis: {{ diagnosis }}

LAB VALUES NOTED:
- Systolic BP: {{ bp_sys }} mmHg
- Diastolic BP: {{ bp_dia }} mmHg
- Heart rate: {{ hr }} bpm

PLAN:
{{ plan }}

Signed: Dr. {{ doctor }}
""")

COMPLAINTS = ["chest pain on exertion", "persistent cough", "headache for 3 days",
              "fatigue and dizziness", "lower back pain"]
DIAGNOSES = ["Essential hypertension", "Acute bronchitis", "Tension headache",
             "Iron deficiency anemia", "Lumbar strain"]
PLANS = ["Start lisinopril 10mg daily", "Supportive care, azithromycin if worsens",
         "Hydration and NSAIDs", "Ferrous sulfate 325mg PO", "Rest and physio referral"]

random.seed(42)
SRC = Path("data/hospital_corrupted/legacy_ehr.db")
OUT = Path("data/hospital_corrupted/reports"); OUT.mkdir(exist_ok=True)

con = sqlite3.connect(SRC)
patients = con.execute("SELECT Id, FIRST, LAST, BIRTHDATE FROM patients").fetchall()
con.close()

for pid, first, last, dob in patients:
    text = TEMPLATE.render(
        doctor="Rivera", patient_id=pid, name=f"{first} {last}",
        visit_date="2026-04-17", dob=dob,
        complaint=random.choice(COMPLAINTS), diagnosis=random.choice(DIAGNOSES),
        bp_sys=random.randint(110,170), bp_dia=random.randint(65,105),
        hr=random.randint(55,110), plan=random.choice(PLANS),
    )
    c = canvas.Canvas(str(OUT/f"note_{pid}.pdf"), pagesize=A4)
    tx = c.beginText(50, 800)
    for line in text.splitlines(): tx.textLine(line)
    c.drawText(tx); c.save()
print(f"Wrote {len(patients)} PDF notes to {OUT}")
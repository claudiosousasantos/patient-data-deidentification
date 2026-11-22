import os
import re
import hmac
import hashlib
import pandas as pd

raw = pd.DataFrame([
 ["MRN0001","Maria Silva","111.222.333-44","maria.silva@example.com","555-0101","F","1985-03-12","01310","2024-01-10","2024-01-14","Diabetes",180,"Maria Silva reports high glucose. Call 555-0101 or maria.silva@example.com to confirm."],
 ["MRN0002","John Carter","222.333.444-55","john.c@example.com","555-0102","M","1962-11-02","10001","2024-01-12","2024-01-15","Hypertension",110,"John Carter, ID 222.333.444-55, stable. Follow-up in 2 weeks."],
 ["MRN0003","Ana Souza","333.444.555-66","ana.s@example.com","(11) 5550-1010","F","1990-07-12","01311","2024-01-05","2024-01-08","Diabetes",165,"Ana Souza started new medication. Contact phone (11) 5550-1010."],
 ["MRN0004","Carlos Lima","444.555.666-77","carlos.l@example.com","555-0104","M","1931-09-30","01310","2024-01-02","2024-01-09","Pneumonia",120,"Routine follow-up scheduled."],
 ["MRN0005","Lucia Rocha","555.666.777-88","lucia.r@example.com","555-0105","F","1988-02-01","01312","2024-01-08","2024-01-10","Diabetes",150,"Patient doing well."],
 ["MRN0006","Pedro Alves","666.777.888-99","pedro.a@example.com","555-0106","M","1964-01-20","10002","2024-01-09","2024-01-13","Hypertension",105,"Routine follow-up scheduled."],
 ["MRN0007","Sara Kim","777.888.999-00","sara.k@example.com","555-0107","F","1990-05-14","01310","2024-01-11","2024-01-12","Asthma",98,"Sara reports mild symptoms."],
 ["MRN0008","Tom Brown","888.999.000-11","tom.b@example.com","555-0108","M","1960-12-01","10001","2024-01-03","2024-01-06","Hypertension",115,"Tom Brown missed appointment."],
 ["MRN0009","Rita Gomez","999.000.111-22","rita.g@example.com","555-0109","F","1986-08-09","01311","2024-01-14","2024-01-18","Diabetes",190,"Blood sugar high on arrival."],
 ["MRN0010","Paul Evans","000.111.222-33","paul.e@example.com","555-0110","M","2010-04-04","99950","2024-01-06","2024-01-07","Asthma",92,"Parent present during visit."],
 ["MRN0011","Nina Costa","111.000.222-44","nina.c@example.com","555-0111","F","1991-01-30","01312","2024-01-07","2024-01-10","Asthma",101,"Routine follow-up scheduled."],
 ["MRN0012","Leo Park","222.000.333-55","leo.p@example.com","555-0112","M","1961-06-21","10002","2024-01-13","2024-01-17","Hypertension",108,"Routine follow-up scheduled."],
], columns=["mrn", "name", "national_id", "email", "phone", "sex", "birth_date",
            "zip_code", "admission_date", "discharge_date", "diagnosis", "glucose", "notes"])

direct_identifiers = ["mrn", "name", "national_id", "email", "phone"]

# ---------- Setup ----------
SECRET_KEY = os.environ.get("DEID_KEY", "demo-key-change-me").encode()


def pseudonymize(value):
    return hmac.new(SECRET_KEY, value.encode(), hashlib.sha256).hexdigest()[:12]


name_parts = []
for full_name in raw["name"]:
    for part in full_name.split():
        name_parts.append(part)


def scrub(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[EMAIL]", text)
    text = re.sub(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", "[ID]", text)
    text = re.sub(r"\(?\d{2}\)?[\s-]?\d{4}-\d{4}|\b\d{3}-\d{4}\b", "[PHONE]", text)
    for part in name_parts:
        text = re.sub(r"\b" + re.escape(part) + r"\b", "[NAME]", text, flags=re.IGNORECASE)
    return text


# ---------- De-identify (on a copy) ----------
safe = raw.copy()
reference_date = pd.Timestamp("2024-01-15")

# Generalize quasi-identifiers
birth = pd.to_datetime(safe["birth_date"])
safe["age"] = ((reference_date - birth).dt.days // 365.25).astype(int)
safe["age_band"] = pd.cut(
    safe["age"],
    bins=[-1, 17, 34, 49, 64, 89, 200],
    labels=["0-17", "18-34", "35-49", "50-64", "65-89", "90+"]
)

admission = pd.to_datetime(safe["admission_date"])
discharge = pd.to_datetime(safe["discharge_date"])
safe["length_of_stay_days"] = (discharge - admission).dt.days
safe["admission_year"] = admission.dt.year

safe["zip3"] = safe["zip_code"].str[:3]
small_population_areas = {"999"}
safe["zip3"] = safe["zip3"].where(~safe["zip3"].isin(small_population_areas), "000")

# Scrub free text, pseudonymize, drop identifiers
safe["notes"] = safe["notes"].apply(scrub)
safe["patient_key"] = safe["mrn"].apply(pseudonymize)
safe = safe.drop(columns=direct_identifiers + ["birth_date", "zip_code",
                                               "admission_date", "discharge_date", "age"])

# ---------- k-anonymity check and suppression ----------
quasi = ["age_band", "sex", "zip3"]
k_threshold = 3

safe["k"] = safe.groupby(quasi, observed=True)["patient_key"].transform("size")
print(f"Rows before suppression: {len(safe)} | smallest group: {safe['k'].min()}")

safe = safe[safe["k"] >= k_threshold].copy()
safe = safe.drop(columns=["k"])
print(f"Rows after suppression:  {len(safe)}")

# ---------- Leak test ----------
all_text = " ".join(safe.astype(str).values.ravel())
leaks = []
for column in ["name", "national_id", "email", "phone", "mrn"]:
    for value in raw[column]:
        if value in all_text:
            leaks.append((column, value))
print("Leaks found:", leaks)

print(safe.to_string())
safe.to_csv("patients_deidentified.csv", index=False)
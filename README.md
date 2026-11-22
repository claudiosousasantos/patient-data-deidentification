# Patient Data De-identification

A Python script that turns a table of patient records into a version that is much safer to share for analysis, then checks its own output for leaks.

## How it works
1. **Direct identifiers are removed:** name, national ID, email, phone, and medical record number. The record number is replaced by a **pseudonym**, a 12-character keyed hash (HMAC-SHA256), so rows can still be linked without exposing the original number
2. **Free-text notes are scrubbed** with regular expressions: emails, national IDs, phone numbers, and the names of patients in the dataset become `[EMAIL]`, `[ID]`, `[PHONE]`, and `[NAME]`
3. **Quasi-identifiers are generalized.** These are details that are harmless alone but can identify someone when combined:
   - Birth date becomes an age band (ages 90 and over are grouped together)
   - Admission and discharge dates become a length of stay plus the admission year
   - ZIP code is cut to its first 3 digits, and set to `000` for small-population areas
4. **k-anonymity check:** patients are grouped by age band, sex, and ZIP prefix, and any group with fewer than 3 people is suppressed (removed), so nobody is unique on those columns
5. **Leak test:** the script searches the output for every original name, ID, email, phone number, and record number
6. Exports the result to `patients_deidentified.csv`

## Example results (sample data)

12 patients in, 10 out. The 2 suppressed patients were the only child (a 13-year-old in a small-population ZIP area) and the only person aged 90 or over. Leaks found: none.

The remaining groups have 3, 3, and 4 patients.

| Field | Before | After |
|-------|--------|-------|
| Name | Maria Silva | removed |
| Record number | MRN0001 | `patient_key` (keyed hash) |
| Birth date | 1985-03-12 | age band 35-49 |
| ZIP code | 01310 | 013 |
| Admission / discharge | 2024-01-10 / 2024-01-14 | 4-day stay, year 2024 |
| Note | Maria Silva reports high glucose. Call 555-0101 or maria.silva@example.com to confirm. | [NAME] [NAME] reports high glucose. Call [PHONE] or [EMAIL] to confirm. |

## How to run
```bash
# Optional: use your own secret key (never commit it)
export DEID_KEY="your-secret-key"      # macOS/Linux
$env:DEID_KEY = "your-secret-key"      # Windows PowerShell

python deidentify_patients.py
```
This creates `patients_deidentified.csv` in the same folder when run. Without `DEID_KEY`, the script uses a demo key.

## What I learned
- The difference between direct identifiers and quasi-identifiers, and why removing names alone isn't enough
- Creating pseudonyms with `hmac` and `hashlib`, and why a plain hash of sequential IDs would be easy to reverse
- Reading a secret from an environment variable with `os.environ.get()`
- Scrubbing free text with `re.sub()`, and ordering the patterns so emails are replaced before names
- Generalizing data with `pd.cut()` (age bands), string slicing (ZIP prefix), and date arithmetic
- Measuring k-anonymity with `groupby(...).transform("size")` and suppressing small groups
- Working on a copy of the data (`raw.copy()`) so the original stays untouched
- Writing an automatic leak test instead of assuming the cleaning worked

## Limitations
- **Educational demo, not a certified de-identification tool.** Real projects need expert review. All data here is fictional, and real patient data must never be committed to a public repository (HIPAA, GDPR, LGPD).
- Pseudonymized data that can be re-linked with a key is generally still treated as personal data under laws like GDPR and LGPD.
- The demo key in the code is for demonstration only. A real key must be kept secret and out of the repository.
- Name scrubbing only knows names that appear in the dataset, so other names in a note (a relative, a doctor) would be missed.
- k-anonymity stops someone from singling out a row, but not from learning a sensitive value: in the sample output, every patient in two of the three groups shares the same diagnosis.
- Suppressing small groups removes data, and the people removed are the unusual ones (here, the youngest and oldest patients).
- The list of small-population ZIP areas is a placeholder. Real lists come from census data.

## Dependencies
Requires pandas (the other modules are in Python's standard library):
```bash
pip install pandas
```

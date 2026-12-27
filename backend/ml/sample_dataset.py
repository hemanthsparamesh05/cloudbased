"""Generate a sample dataset of fake people and their health insurance claims.

Everything here is invented: names are random combinations, and prices are
rough illustrative ranges, not real hospital tariffs.

Usage (from backend/):
  python -m ml.sample_dataset                 # 1,500 people
  python -m ml.sample_dataset --people 3000
  python -m ml.train                          # trains gradient boosting on it

Writes:
  data/raw/sample_people.csv   one row per person
  data/raw/claims_train.csv    one row per claim (ml.train picks this up first)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

FIRST_NAMES = {
    "Female": ["Aarti", "Bhavna", "Chitra", "Deepa", "Esha", "Farida", "Gauri", "Hema", "Isha",
               "Jyoti", "Kavya", "Lata", "Mary", "Nisha", "Pallavi", "Rekha", "Sana", "Tara",
               "Uma", "Zoya"],
    "Male": ["Abhay", "Bharat", "Chetan", "Dinesh", "Faisal", "Ganesh", "Hari", "Imran", "Jatin",
             "Kiran", "Lokesh", "Mohan", "Naveen", "Om", "Prakash", "Ravi", "Sameer", "Tarun",
             "Uday", "Yusuf"],
}
LAST_NAMES = ["Bose", "Chauhan", "Das", "Fernandes", "Gowda", "Hegde", "Jain", "Kaur", "Khan",
              "Kumar", "Mathew", "Mishra", "Naidu", "Patil", "Rao", "Saxena", "Shetty", "Thomas",
              "Verma", "Yadav"]
CITIES = ["Bengaluru", "Mysuru", "Hubballi", "Mangaluru", "Chennai", "Hyderabad", "Pune", "Kochi"]
COVERAGE = ["Family Floater Gold", "Corporate Group Mediclaim", "Senior Citizen Plan",
            "Individual Health Plus", "Employee Health Scheme"]
HOSPITALS = [f"HSP-{i:03d}" for i in range(1, 6)]  # same IDs the app seeds

# treatment, diagnosis, typical price (INR), typical stay (days), min age, max age, sex
TREATMENTS = [
    ("Laparoscopic cholecystectomy", "Cholelithiasis", 90_000, 3, 20, 80, None),
    ("Total knee replacement (TKR)", "Osteoarthritis knee", 250_000, 5, 50, 85, None),
    ("MRI lumbar spine without contrast", "Lumbar disc disease", 9_000, 1, 18, 85, None),
    ("Coronary angioplasty with stent", "CAD — ACS", 220_000, 3, 40, 85, None),
    ("Caesarean section delivery", "Pregnancy — term", 95_000, 4, 20, 42, "Female"),
    ("Dialysis session (hemodialysis)", "ESRD", 3_500, 1, 25, 85, None),
    ("Appendectomy (open)", "Acute appendicitis", 70_000, 3, 18, 65, None),
    ("Cataract surgery (phaco + IOL)", "Senile cataract", 45_000, 1, 50, 89, None),
    ("Hernia repair (mesh)", "Inguinal hernia", 85_000, 2, 25, 80, None),
    ("Chemotherapy day-care cycle", "Breast carcinoma", 60_000, 1, 30, 80, "Female"),
    ("ACL reconstruction", "ACL tear", 180_000, 2, 18, 50, None),
    ("Pneumonia — inpatient ward care", "CAP", 65_000, 5, 18, 89, None),
    ("Thyroidectomy", "Multinodular goitre", 90_000, 3, 25, 75, None),
    ("Fracture femur — ORIF", "Femur shaft fracture", 170_000, 6, 18, 89, None),
    ("Pacemaker dual-chamber implant", "Complete heart block", 300_000, 4, 50, 89, None),
]


def generate_people(n: int, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for i in range(n):
        gender = str(rng.choice(["Female", "Male"]))
        rows.append(
            {
                "person_id": f"PER-{i + 1:05d}",
                "name": f"{rng.choice(FIRST_NAMES[gender])} {rng.choice(LAST_NAMES)}",
                "age": int(rng.integers(18, 90)),
                "gender": gender,
                "city": str(rng.choice(CITIES)),
                "policy_id": f"POL-SMP-{i + 1:05d}",
                "coverage_type": str(rng.choice(COVERAGE)),
                "sum_insured": int(rng.choice([300_000, 500_000, 750_000, 1_000_000])),
            }
        )
    return pd.DataFrame(rows)


def generate_claims(
    people: pd.DataFrame, rng: np.random.Generator, fraud_rate: float = 0.12
) -> pd.DataFrame:
    rows = []
    for person in people.itertuples():
        options = [
            t for t in TREATMENTS
            if t[4] <= person.age <= t[5] and t[6] in (None, person.gender)
        ]
        for _ in range(int(rng.integers(2, 7))):
            name, diagnosis, price, stay, *_rest = options[int(rng.integers(len(options)))]
            days = max(1, stay + int(rng.integers(-1, 3))) if stay > 1 else 1
            # Genuine bills vary around the typical price; longer stays cost more.
            amount = price * float(rng.lognormal(0, 0.22)) * (1 + 0.06 * (days - stay))
            fee_share = float(rng.uniform(0.08, 0.28))

            is_fraud = int(rng.random() < fraud_rate)
            pattern = "none"
            if is_fraud:
                pattern = str(rng.choice(["inflated_bill", "fee_padding", "padded_stay"],
                                         p=[0.5, 0.25, 0.25]))
                if pattern == "inflated_bill":
                    amount *= float(rng.uniform(1.5, 4.0))
                elif pattern == "fee_padding":
                    fee_share = float(rng.uniform(0.27, 0.60))
                    amount *= float(rng.uniform(1.0, 1.4))
                else:
                    extra = int(rng.integers(3, 10))
                    days += extra
                    amount *= 1 + 0.10 * extra
            elif rng.random() < 0.04:
                # Genuine complications: expensive but not fraud.
                days += int(rng.integers(1, 6))
                amount *= float(rng.uniform(1.4, 2.2))

            # The fee is taken from the final bill, so inflating a bill does not
            # leave a tell-tale low doctor-fee share behind.
            rows.append(
                {
                    "claim_id": f"CLM-SMP-{len(rows) + 1:06d}",
                    "person_id": person.person_id,
                    "amount": round(amount, 2),
                    "patient_age": person.age,
                    "patient_gender": person.gender,
                    "claim_duration_days": days,
                    "doctor_fee": round(amount * fee_share, 2),
                    "hospital_id": str(rng.choice(HOSPITALS)),
                    "treatment_type": name,
                    "diagnosis": diagnosis,
                    "fraud_pattern": pattern,  # for analysis only, never a model input
                    "is_fraud": is_fraud,
                }
            )
    return pd.DataFrame(rows)


def write_dataset(out_dir: Path, people: int = 1500, seed: int = 42) -> tuple[Path, Path]:
    rng = np.random.default_rng(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    people_df = generate_people(people, rng)
    claims_df = generate_claims(people_df, rng)
    people_path = out_dir / "sample_people.csv"
    claims_path = out_dir / "claims_train.csv"
    people_df.to_csv(people_path, index=False, encoding="utf-8")
    claims_df.to_csv(claims_path, index=False, encoding="utf-8")
    print(f"{len(people_df)} people -> {people_path}")
    print(f"{len(claims_df)} claims ({claims_df['is_fraud'].mean():.1%} fraud) -> {claims_path}")
    return people_path, claims_path


def main() -> None:
    from app.config import DATA_DIR

    parser = argparse.ArgumentParser(description="Generate fake people and claims")
    parser.add_argument("--people", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.people < 1:
        parser.error("--people must be at least 1")
    write_dataset(DATA_DIR / "raw", args.people, args.seed)


if __name__ == "__main__":
    main()

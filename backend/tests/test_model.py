from app.seed import score_claim_fields
from ml import fraud_model


def score(amount, days=3, fee=0.15, treatment="Laparoscopic cholecystectomy"):
    return score_claim_fields(
        amount=amount,
        patient_age=40,
        patient_gender="Female",
        claim_duration_days=days,
        doctor_fee=amount * fee,
        hospital_id="HSP-001",
        treatment_type=treatment,
        diagnosis="Cholelithiasis",
    )


def test_model_file_is_present():
    assert fraud_model.loaded, "Run: python -m ml.sample_dataset, then python -m ml.train"


def test_normal_bill_is_low_risk():
    assert score(92_000)["risk_level"] == "low"


def test_very_high_bill_is_high_risk_and_says_why():
    result = score(950_000)
    assert result["risk_level"] == "high"
    assert any("normal price" in text for text in result["findings"])


def test_padded_doctor_fee_is_caught():
    assert score(90_000, fee=0.55)["risk_level"] == "high"


def test_unknown_treatment_goes_to_manual_review():
    assert score(50_000, treatment="Something new")["risk_level"] != "low"

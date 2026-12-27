from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    GroupKFold,
    GroupShuffleSplit,
    cross_val_predict,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.config import ARTIFACTS_DIR, settings
from ml.reference import TreatmentReference

NUMERIC_FEATURES = [
    "amount",
    "patient_age",
    "claim_duration_days",
    "doctor_fee",
    "amount_per_day",
    "fee_ratio",
]

CATEGORICAL_FEATURES = [
    "patient_gender",
    "hospital_id",
    "treatment_type",
    "diagnosis_group",
]

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Added inside the pipeline by TreatmentReference, not supplied by callers.
REFERENCE_FEATURES = ["price_ratio", "stay_ratio"]

DEFAULT_CUTOFF = 0.5
MAX_FALSE_ALARM_RATE = 0.02  # flag at most ~2% of genuine claims

# Safety rule on top of the model: trees extrapolate poorly to extreme bills,
# so a bill this many times the normal price is always high risk.
EXTREME_PRICE_RATIO = 3.0


def diagnosis_group(diagnosis: str) -> str:
    d = (diagnosis or "unknown").lower()
    if any(k in d for k in ("cardio", "heart", "coronary", "angio", "pacemaker")):
        return "cardiac"
    if any(k in d for k in ("ortho", "knee", "fracture", "acl", "hernia", "spine")):
        return "ortho"
    if any(k in d for k in ("cancer", "chemo", "onco", "tumor")):
        return "oncology"
    if any(k in d for k in ("pregnan", "caesarean", "delivery", "obstetric")):
        return "maternity"
    if any(k in d for k in ("dialysis", "renal", "kidney", "nephro")):
        return "renal"
    if any(k in d for k in ("infect", "pneumonia", "dengue", "covid", "fever")):
        return "infectious"
    return "general"


def enrich_frame(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["claim_duration_days"] = out["claim_duration_days"].clip(lower=1)
    out["amount_per_day"] = out["amount"] / out["claim_duration_days"]
    out["fee_ratio"] = np.where(out["amount"] > 0, out["doctor_fee"] / out["amount"], 0.0)
    if "diagnosis_group" not in out.columns:
        out["diagnosis_group"] = out.get("diagnosis", pd.Series(["unknown"] * len(out))).map(
            diagnosis_group
        )
    out["patient_gender"] = out["patient_gender"].fillna("Other").astype(str)
    out["hospital_id"] = out["hospital_id"].fillna("UNKNOWN").astype(str)
    out["treatment_type"] = out["treatment_type"].fillna("General").astype(str)
    return out


def build_pipeline(algorithm: str = "gradient_boosting") -> Pipeline:
    categorical = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES + REFERENCE_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    if algorithm == "random_forest":
        clf = RandomForestClassifier(
            n_estimators=200,
            max_depth=12,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
    else:
        clf = GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.06,
            max_depth=3,
            subsample=0.7,
            min_samples_leaf=20,
            random_state=42,
        )
    return Pipeline(
        [("reference", TreatmentReference()), ("preprocess", categorical), ("clf", clf)]
    )


def choose_cutoff(y: np.ndarray, proba: np.ndarray) -> float:
    """Lowest cut-off (0.20-0.50) that keeps false alarms within the limit."""
    genuine = proba[np.asarray(y) == 0]
    for cutoff in np.arange(0.20, 0.50, 0.05):
        if (genuine >= cutoff).mean() <= MAX_FALSE_ALARM_RATE:
            return round(float(cutoff), 2)
    return DEFAULT_CUTOFF


def train_from_csv(
    csv_path: Path,
    algorithm: str = "gradient_boosting",
    test_size: float = 0.2,
) -> dict[str, Any]:
    df = pd.read_csv(csv_path)
    required = {
        "amount",
        "patient_age",
        "patient_gender",
        "claim_duration_days",
        "doctor_fee",
        "hospital_id",
        "treatment_type",
        "diagnosis",
        "is_fraud",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Training CSV missing columns: {sorted(missing)}")

    df = enrich_frame(df)
    X = df[FEATURE_COLUMNS]
    y = df["is_fraud"].astype(int)

    # Keep all of a person's claims on the same side of the split, so the test
    # only contains people the model has never seen.
    people = df["person_id"] if "person_id" in df.columns else pd.Series(df.index, index=df.index)
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=42)
    train_idx, test_idx = next(splitter.split(X, y, groups=people))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    # The cut-off is chosen by cross-validation on training people only.
    cv_proba = cross_val_predict(
        build_pipeline(algorithm),
        X_train,
        y_train,
        groups=people.iloc[train_idx],
        cv=GroupKFold(n_splits=5),
        method="predict_proba",
    )[:, 1]
    cutoff = choose_cutoff(y_train.to_numpy(), cv_proba)

    pipe = build_pipeline(algorithm)
    pipe.fit(X_train, y_train)

    proba = pipe.predict_proba(X_test)[:, 1]
    pred = (proba >= cutoff).astype(int)

    metrics = {
        "accuracy": float(accuracy_score(y_test, pred)),
        "precision": float(precision_score(y_test, pred, zero_division=0)),
        "recall": float(recall_score(y_test, pred, zero_division=0)),
        "f1": float(f1_score(y_test, pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, proba)),
        "false_alarm_rate": float(pred[y_test.to_numpy() == 0].mean()),
        "fraud_rate_train": float(y_train.mean()),
        "n_train": int(len(y_train)),
        "n_test": int(len(y_test)),
    }

    from datetime import datetime, timezone

    version = datetime.now(timezone.utc).strftime("v%Y%m%d%H%M%S")
    meta = {
        "model_version": version,
        "algorithm": algorithm,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "cutoff": cutoff,
        "metrics": metrics,
        "feature_columns": FEATURE_COLUMNS + REFERENCE_FEATURES,
        "source_csv": str(csv_path),
        "feature_count": len(FEATURE_COLUMNS + REFERENCE_FEATURES),
    }

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, settings.model_path)
    settings.meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


class FraudModelService:
    def __init__(self) -> None:
        self._pipe: Pipeline | None = None
        self._meta: dict[str, Any] = {}
        self._cache: dict[tuple, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        self._cache = {}
        if settings.model_path.exists():
            self._pipe = joblib.load(settings.model_path)
        else:
            self._pipe = None
        if settings.meta_path.exists():
            self._meta = json.loads(settings.meta_path.read_text(encoding="utf-8"))
        else:
            self._meta = {}

    @property
    def loaded(self) -> bool:
        return self._pipe is not None

    @property
    def meta(self) -> dict[str, Any]:
        return self._meta

    @property
    def cutoff(self) -> float:
        return float(self._meta.get("cutoff", DEFAULT_CUTOFF))

    def normal_for(self, treatment: str) -> tuple[float, float] | None:
        """Typical price and stay (days) the model learned for this treatment."""
        reference = self._pipe.named_steps.get("reference") if self._pipe else None
        return reference.normal_for(treatment) if reference else None

    def predict_row(self, row: dict[str, Any]) -> dict[str, Any]:
        if self._pipe is None:
            raise RuntimeError("Fraud model is not trained. Run `python -m ml.train`.")

        key = tuple(sorted((k, str(v)) for k, v in row.items()))
        hit = self._cache.get(key)
        if hit is not None:
            return dict(hit)

        frame = enrich_frame(pd.DataFrame([row]))
        X = frame[FEATURE_COLUMNS]
        probability = float(self._pipe.predict_proba(X)[0, 1])
        reference = self._pipe.named_steps.get("reference")
        normal = reference.normal_for(row["treatment_type"]) if reference else None
        extreme_price = bool(normal) and row["amount"] >= EXTREME_PRICE_RATIO * normal[0]
        unknown_treatment = reference is not None and normal is None

        # `probability` stays the model's own output; the rules only raise the score.
        medium_from = min(self.cutoff, 0.4)
        floor = 0.7 if extreme_price else medium_from if unknown_treatment else 0.0
        effective = max(probability, floor)
        risk_score = round(effective * 100, 1)
        risk_level = "high" if effective >= 0.7 else "medium" if effective >= medium_from else "low"

        findings = self._build_findings(frame.iloc[0], probability, normal, unknown_treatment)
        result = {
            "probability": round(probability, 4),
            "risk_score": risk_score,
            "risk_level": risk_level,
            "label": "fraud" if extreme_price or probability >= self.cutoff else "legitimate",
            "findings": findings,
            "model_version": self._meta.get("model_version", "unknown"),
        }
        if len(self._cache) > 2048:
            self._cache.clear()
        self._cache[key] = result
        return dict(result)

    def _build_findings(
        self,
        row: pd.Series,
        probability: float,
        normal: tuple[float, float] | None,
        unknown_treatment: bool,
    ) -> list[str]:
        findings: list[str] = []
        if normal:
            price, stay = normal
            ratio = row["amount"] / price
            days = int(row["claim_duration_days"])
            if ratio >= 1.5:
                findings.append(
                    f"Bill is {ratio:.1f}x the normal price for this treatment (about Rs {price:,.0f})."
                )
            if days >= stay + 2 and days >= stay * 1.6:
                findings.append(f"Stay of {days} days is longer than the usual {stay:.0f}.")
        elif unknown_treatment:
            findings.append("No normal price on record for this treatment - check the amount manually.")
        if row["fee_ratio"] > 0.30:
            findings.append(f"Doctor fee is {row['fee_ratio']:.0%} of the bill, which is unusually high.")
        if probability >= 0.7:
            findings.append("Model confidence high for fraud-like pattern.")
        elif probability >= min(self.cutoff, 0.4):
            findings.append("Moderate anomaly score - recommend manual review.")
        if not findings:
            findings.append("No strong fraud indicators; claim pattern looks typical.")
        return findings


fraud_model = FraudModelService()

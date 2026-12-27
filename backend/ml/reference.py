"""Compare each claim with what is normal for its treatment."""

from __future__ import annotations

import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


def _key(treatment: pd.Series) -> pd.Series:
    return treatment.astype(str).str.strip().str.casefold()


class TreatmentReference(BaseEstimator, TransformerMixin):
    """Adds price_ratio and stay_ratio columns.

    The normal price and stay are the medians per treatment, learned in fit().
    Being a pipeline step, it only ever sees training claims, so nothing leaks
    from the test set, and the values are saved inside the model file.
    Treatments not seen in training get a neutral ratio of 1.
    """

    def fit(self, X: pd.DataFrame, y=None) -> "TreatmentReference":
        groups = X.groupby(_key(X["treatment_type"]))
        self.normal_price_ = groups["amount"].median().to_dict()
        self.normal_stay_ = groups["claim_duration_days"].median().to_dict()
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        out = X.copy()
        key = _key(out["treatment_type"])
        out["price_ratio"] = (out["amount"] / key.map(self.normal_price_)).fillna(1.0)
        out["stay_ratio"] = (out["claim_duration_days"] / key.map(self.normal_stay_)).fillna(1.0)
        return out

    def normal_for(self, treatment: str) -> tuple[float, float] | None:
        key = str(treatment).strip().casefold()
        if key not in self.normal_price_:
            return None
        return float(self.normal_price_[key]), float(self.normal_stay_[key])

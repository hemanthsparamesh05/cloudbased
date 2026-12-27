"""Test the trained model on newly generated people and draw the result charts.

Usage (from backend/, after `pip install -r requirements-dev.txt`):
  python -m ml.evaluate

Writes PNG charts to ../presentation/. All data is invented, so the results show
how well the model finds the patterns in that data, not real fraud.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_curve

from app.config import BACKEND_ROOT
from ml import EXTREME_PRICE_RATIO, FEATURE_COLUMNS, enrich_frame, fraud_model
from ml.sample_dataset import generate_claims, generate_people

OUT = BACKEND_ROOT.parent / "presentation"
BLUE, INK, MUTED, GRID = "#2a78d6", "#0b0b0b", "#52514e", "#e6e5e0"
PEOPLE, SEED = 15_000, 2027  # a different seed from training, so every person is new

plt.rcParams.update(
    {"font.size": 13, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
     "ytick.color": MUTED, "axes.edgecolor": GRID, "axes.titleweight": "bold",
     "axes.titlelocation": "left", "axes.titlepad": 14, "savefig.dpi": 200}
)


def save(fig, name: str, note: str) -> None:
    fig.text(0.01, 0.01, note, fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(OUT / name, facecolor="#ffffff")
    plt.close(fig)
    print(f"  {OUT / name}")


def bars(names, values, title, name, note) -> None:
    fig, ax = plt.subplots(figsize=(9, 0.55 * len(names) + 1.8))
    rows = np.arange(len(names))[::-1]
    ax.barh(rows, values, color=BLUE, height=0.6)
    ax.set_yticks(rows, names)
    ax.tick_params(length=0)
    ax.set_xticks([])
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    for row, value in zip(rows, values):
        ax.text(value, row, f"  {value:.0%}", va="center", color=INK)
    ax.set_xlim(0, max(values) * 1.15)
    ax.set_title(title)
    save(fig, name, note)


def main() -> None:
    if not fraud_model.loaded:
        raise SystemExit("No model yet. Run: python -m ml.train")
    OUT.mkdir(exist_ok=True)

    rng = np.random.default_rng(SEED)
    claims = generate_claims(generate_people(PEOPLE, rng), rng)
    pipe = fraud_model._pipe
    frame = enrich_frame(claims)
    proba = pipe.predict_proba(frame[FEATURE_COLUMNS])[:, 1]
    reference = pipe.named_steps["reference"]
    price = claims["treatment_type"].map(lambda t: reference.normal_for(t)[0])
    # The same decision the app makes: the model's cut-off plus the extreme-price rule.
    caught = (proba >= fraud_model.cutoff) | (claims["amount"] >= EXTREME_PRICE_RATIO * price).to_numpy()
    truth = claims["is_fraud"].to_numpy().astype(bool)

    note = f"Invented data: {len(claims):,} claims from {PEOPLE:,} people the model never saw."
    tn, fp, fn, tp = confusion_matrix(truth, caught).ravel()
    precision, recall = tp / (tp + fp), tp / (tp + fn)

    fig, ax = plt.subplots(figsize=(8, 5.4))
    share = np.array([[tn / (tn + fp), fp / (tn + fp)], [fn / (fn + tp), tp / (fn + tp)]])
    counts = np.array([[tn, fp], [fn, tp]])
    ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
    for r in range(2):
        for c in range(2):
            ax.text(c, r, f"{counts[r, c]:,}\n{share[r, c]:.1%}", ha="center", va="center",
                    color="white" if share[r, c] > 0.55 else INK)
    ax.set_xticks([0, 1], ["Passed", "Flagged"])
    ax.set_yticks([0, 1], ["Genuine", "Fraud"])
    ax.set_xlabel("What the system said")
    ax.set_ylabel("What the claim really was")
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    ax.set_title("Results on unseen claims")
    save(fig, "1-results.png", note)

    patterns = [("inflated_bill", "Inflated bill"), ("fee_padding", "Padded doctor's fee"),
                ("padded_stay", "Padded hospital stay")]
    rates = [caught[(claims["fraud_pattern"] == key).to_numpy()].mean() for key, _ in patterns]
    bars([label for _, label in patterns], rates, "Share of each fraud type caught",
         "2-catch-rate.png", note)

    p, r, _ = precision_recall_curve(truth, proba)
    fig, ax = plt.subplots(figsize=(8, 5.4))
    ax.plot(r, p, color=BLUE, linewidth=2)
    ax.plot(recall, precision, "o", color=BLUE, markersize=10, markeredgecolor="white", markeredgewidth=2)
    ax.annotate(f"In use: catches {recall:.0%} of fraud,\n{precision:.0%} of flags are right",
                (recall, precision), xytext=(-20, -60), textcoords="offset points", ha="right",
                arrowprops={"arrowstyle": "-", "color": MUTED})
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.04)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_xlabel("Fraud caught (recall)")
    ax.set_ylabel("Flags that are right (precision)")
    ax.grid(color=GRID, linewidth=0.8)
    ax.tick_params(length=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(f"Catching more fraud means more false flags (AP {average_precision_score(truth, proba):.2f})")
    save(fig, "3-precision-recall.png", note + " Curve shows the model alone.")

    # Add up the one-hot columns that came from the same input.
    labels = {"price_ratio": "Bill vs normal price", "stay_ratio": "Stay vs usual stay",
              "fee_ratio": "Doctor fee share", "amount": "Bill amount", "doctor_fee": "Doctor fee",
              "amount_per_day": "Bill per day", "claim_duration_days": "Days in hospital",
              "patient_age": "Patient age", "treatment_type": "Treatment", "hospital_id": "Hospital",
              "diagnosis_group": "Diagnosis group", "patient_gender": "Patient gender"}
    totals: dict[str, float] = {}
    for column, weight in zip(pipe.named_steps["preprocess"].get_feature_names_out(),
                              pipe.named_steps["clf"].feature_importances_):
        column = column.split("__", 1)[1]
        key = next(k for k in sorted(labels, key=len, reverse=True) if column.startswith(k))
        totals[key] = totals.get(key, 0.0) + float(weight)
    top = sorted(totals.items(), key=lambda item: -item[1])[:4]
    bars([labels[k] for k, _ in top], [v for _, v in top], "What the model relies on most",
         "4-what-matters.png", "Relative importance of each input. All inputs together add up to 100%.")

    print(f"Caught {recall:.1%} of fraud; {precision:.1%} of flags were right; "
          f"{fp / (fp + tn):.1%} of genuine claims flagged.")


if __name__ == "__main__":
    main()

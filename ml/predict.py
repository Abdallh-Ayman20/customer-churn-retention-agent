"""Prediction function used by the agent's `predict_churn` tool.

`predict_churn(features)` takes raw customer values and returns a structured
dict. It never raises on bad input: it returns status "missing_input" or
"invalid_input" so the agent can ask the user for what is missing.
"""
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent / "churn_pipeline.joblib"

# tool argument name -> (dataset column, type, allowed values or (min, max))
FIELDS = {
    "age":               ("Age", int, (10, 100)),
    "gender":            ("Gender", str, {"Male", "Female"}),
    "tenure":            ("Tenure", int, (0, 120)),
    "usage_frequency":   ("Usage Frequency", int, (0, 60)),
    "support_calls":     ("Support Calls", int, (0, 50)),
    "payment_delay":     ("Payment Delay", int, (0, 60)),
    "subscription_type": ("Subscription Type", str, {"Basic", "Standard", "Premium"}),
    "contract_length":   ("Contract Length", str, {"Monthly", "Quarterly", "Annual"}),
    "total_spend":       ("Total Spend", float, (0, 100000)),
    "last_interaction":  ("Last Interaction", int, (0, 365)),
}


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Model not found at {MODEL_PATH}. Run: python ml/train.py --csv <path>"
        )
    return joblib.load(MODEL_PATH)


def validate(features):
    """Return (clean_row, missing, errors)."""
    clean, missing, errors = {}, [], []
    for name, (column, kind, rule) in FIELDS.items():
        value = features.get(name)
        if value is None or value == "":
            missing.append(name)
            continue
        try:
            if kind is str:
                value = str(value).strip().title()
                if value not in rule:
                    raise ValueError(f"must be one of {sorted(rule)}")
            else:
                value = kind(float(value))
                low, high = rule
                if not low <= value <= high:
                    raise ValueError(f"must be between {low} and {high}")
        except (TypeError, ValueError) as error:
            errors.append(f"{name}: {error}")
            continue
        clean[column] = value
    return clean, missing, errors


def predict_churn(features: dict) -> dict:
    clean, missing, errors = validate(features or {})
    if errors:
        return {"status": "invalid_input", "errors": errors}
    if missing:
        return {
            "status": "missing_input",
            "missing_fields": missing,
            "message": "Ask the user for these values before predicting.",
        }
    try:
        model = load_model()
        row = pd.DataFrame([clean])
        probability = float(model.predict_proba(row)[0][1])
    except Exception as error:  # model file missing/corrupt etc.
        return {"status": "error", "error": str(error)}

    label = int(probability >= 0.5)
    return {
        "status": "ok",
        "prediction": label,
        "prediction_label": "likely to churn" if label else "likely to stay",
        "churn_probability": round(probability, 4),
        "risk_level": "high" if probability >= 0.7 else "medium" if probability >= 0.4 else "low",
        "inputs_used": clean,
        "model": "RandomForest pipeline (ml/churn_pipeline.joblib)",
    }


if __name__ == "__main__":
    example = dict(age=30, gender="Female", tenure=5, usage_frequency=3, support_calls=8,
                   payment_delay=25, subscription_type="Basic", contract_length="Monthly",
                   total_spend=300, last_interaction=25)
    print(predict_churn(example))
    print(predict_churn({"age": 30}))

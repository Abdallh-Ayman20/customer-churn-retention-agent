"""Train the churn classifier and save it as ONE sklearn Pipeline.

Why a Pipeline: the old notebook scaled the data and label-encoded the
categorical columns, but saved only the Random Forest. The scaler and the
encoders were lost, so the saved model could not be used on new inputs.
A Pipeline stores preprocessing + model together, so `predict.py` can pass
raw customer values (e.g. "Monthly", 25 days late) and get a correct answer.

Usage:
    python ml/train.py --csv data/customer_churn_dataset-training-master.csv
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ML_DIR = Path(__file__).resolve().parent
MODEL_PATH = ML_DIR / "churn_pipeline.joblib"
METRICS_PATH = ML_DIR / "metrics.json"

NUMERIC_FEATURES = [
    "Age", "Tenure", "Usage Frequency", "Support Calls",
    "Payment Delay", "Total Spend", "Last Interaction",
]
CATEGORICAL_FEATURES = ["Gender", "Subscription Type", "Contract Length"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "Churn"


def load_and_clean(csv_path):
    df = pd.read_csv(csv_path)
    before = len(df)
    # CustomerID is an identifier, not a behaviour -> never a feature.
    df = df.drop(columns=["CustomerID"], errors="ignore")
    df = df.dropna(subset=FEATURES + [TARGET]).drop_duplicates()
    df[TARGET] = df[TARGET].astype(int)
    print(f"[INFO] Rows: {before:,} -> {len(df):,} after cleaning")
    return df


def build_pipeline():
    preprocess = ColumnTransformer([
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ("numeric", "passthrough", NUMERIC_FEATURES),  # trees do not need scaling
    ])
    model = RandomForestClassifier(
        n_estimators=100, max_depth=10, n_jobs=-1, random_state=42,
    )
    return Pipeline([("preprocess", preprocess), ("model", model)])


def train(csv_path):
    df = load_and_clean(csv_path)
    X, y = df[FEATURES], df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y,
    )
    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    metrics = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows_used": int(len(df)),
        "train_accuracy": round(accuracy_score(y_train, pipeline.predict(X_train)), 4),
        "test_accuracy": round(accuracy_score(y_test, y_pred), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "features": FEATURES,
    }
    print(classification_report(y_test, y_pred))
    print(json.dumps(metrics, indent=2))

    joblib.dump(pipeline, MODEL_PATH, compress=3)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    print(f"[INFO] Saved pipeline -> {MODEL_PATH}")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train the churn model.")
    parser.add_argument("--csv", required=True, help="Path to the training CSV")
    train(parser.parse_args().csv)

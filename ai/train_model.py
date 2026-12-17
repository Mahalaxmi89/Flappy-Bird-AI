"""
Scikit-learn training pipeline for classifying player skill into
Beginner, Intermediate, or Advanced.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import config
from ai.data_collector import DataCollector

FEATURE_COLUMNS = ["score", "survival_time", "flaps", "flap_rate", "score_per_sec"]
MIN_TRAINING_SAMPLES = 12


@dataclass
class TrainingReport:
    """Summary returned after training or attempting to train the AI classifier."""
    success: bool
    sample_count: int
    player_sample_count: int
    cv_accuracy: Optional[float]
    message: str
    model_path: Path


def prepare_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract and clean numeric feature columns required by the classifier."""
    work = df.copy()
    if "flap_rate" not in work.columns:
        work["flap_rate"] = work["flaps"] / work["survival_time"].clip(lower=0.5)
    if "score_per_sec" not in work.columns:
        work["score_per_sec"] = work["score"] / work["survival_time"].clip(lower=0.5)

    for col in FEATURE_COLUMNS:
        work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0.0)
    return work[FEATURE_COLUMNS]


def train_skill_model(
    data_collector: Optional[DataCollector] = None,
    model_path: Path = config.MODEL_PATH,
) -> TrainingReport:
    """
    Train a Scikit-learn Pipeline(StandardScaler + RandomForestClassifier)
    on baseline + recorded player gameplay data and persist it with joblib.
    """
    collector = data_collector or DataCollector()
    df = collector.get_training_dataframe()
    df = df.dropna(subset=["skill_label"])
    df = df[df["skill_label"].isin(config.SKILL_LEVELS)]

    sample_count = len(df)
    player_count = int((df["source"] == "player").sum()) if "source" in df.columns else 0

    if sample_count < MIN_TRAINING_SAMPLES or df["skill_label"].nunique() < 2:
        return TrainingReport(
            success=False,
            sample_count=sample_count,
            player_sample_count=player_count,
            cv_accuracy=None,
            message=(
                f"Insufficient training data ({sample_count} rows, need >= {MIN_TRAINING_SAMPLES} "
                f"and at least 2 skill classes). Using rule-based baseline."
            ),
            model_path=model_path,
        )

    X = prepare_features(df)
    y = df["skill_label"].astype(str)

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=100,
                    max_depth=6,
                    min_samples_leaf=2,
                    random_state=42,
                ),
            ),
        ]
    )

    cv_accuracy: Optional[float] = None
    min_class_count = int(y.value_counts().min())
    if min_class_count >= 3:
        folds = min(5, min_class_count)
        scores = cross_val_score(pipeline, X, y, cv=folds)
        cv_accuracy = round(float(np.mean(scores)), 3)

    pipeline.fit(X, y)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "pipeline": pipeline,
            "features": FEATURE_COLUMNS,
            "sample_count": sample_count,
            "player_sample_count": player_count,
            "cv_accuracy": cv_accuracy,
        },
        model_path,
    )

    acc_text = f" | CV Accuracy: {cv_accuracy * 100:.1f}%" if cv_accuracy is not None else ""
    return TrainingReport(
        success=True,
        sample_count=sample_count,
        player_sample_count=player_count,
        cv_accuracy=cv_accuracy,
        message=f"Trained RandomForest on {sample_count} runs ({player_count} player){acc_text}.",
        model_path=model_path,
    )


if __name__ == "__main__":
    report = train_skill_model()
    print(report.message)

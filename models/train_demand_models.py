import pandas as pd
import numpy as np

from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline

from sklearn.ensemble import (
    RandomForestRegressor,
    HistGradientBoostingRegressor
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)


# =========================================================
# PATHS
# =========================================================

DATA_DIR = Path(
    "data/processed/dataco/demand_split"
)

OUTPUT_DIR = Path(
    "models/demand"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("DEMAND FORECASTING MODEL TRAINING")
print("=" * 70)

print("\nLoading datasets...")

train = pd.read_csv(
    DATA_DIR / "train.csv"
)

validation = pd.read_csv(
    DATA_DIR / "validation.csv"
)

test = pd.read_csv(
    DATA_DIR / "test.csv"
)

print(
    f"Training rows   : {len(train):,}"
)

print(
    f"Validation rows : {len(validation):,}"
)

print(
    f"Test rows       : {len(test):,}"
)


# =========================================================
# TARGET
# =========================================================

TARGET = "demand"


# =========================================================
# FEATURES
# =========================================================

NUMERIC_FEATURES = [
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_mean_28",
    "day_of_week",
    "day_of_month",
    "week_of_year",
    "month",
    "quarter",
    "year",
    "is_weekend"
]

CATEGORICAL_FEATURES = [
    "Product Card Id"
]


FEATURES = (
    NUMERIC_FEATURES
    + CATEGORICAL_FEATURES
)


# =========================================================
# CREATE X / y
# =========================================================

X_train = train[FEATURES]
y_train = train[TARGET]

X_validation = validation[FEATURES]
y_validation = validation[TARGET]

X_test = test[FEATURES]
y_test = test[TARGET]


# =========================================================
# PREPROCESSING
# =========================================================

print("\nPreparing feature preprocessing...")

preprocessor = ColumnTransformer(
    transformers=[
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore",
                sparse_output=False
            ),
            CATEGORICAL_FEATURES
        ),
        (
            "numeric",
            "passthrough",
            NUMERIC_FEATURES
        )
    ]
)


# =========================================================
# METRIC FUNCTION
# =========================================================

def evaluate_model(
    model_name,
    model,
    X,
    y
):

    predictions = model.predict(X)

    mae = mean_absolute_error(
        y,
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            y,
            predictions
        )
    )

    return {
        "model": model_name,
        "MAE": mae,
        "RMSE": rmse
    }


# =========================================================
# MODEL 1 — RANDOM FOREST
# =========================================================

print("\n" + "=" * 70)
print("MODEL 1: RANDOM FOREST REGRESSOR")
print("=" * 70)

rf = RandomForestRegressor(
    n_estimators=200,
    max_depth=20,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1
)

rf_pipeline = Pipeline(
    steps=[
        (
            "preprocessor",
            preprocessor
        ),
        (
            "model",
            rf
        )
    ]
)

print("\nTraining Random Forest...")

rf_pipeline.fit(
    X_train,
    y_train
)

print(
    "Random Forest training completed."
)


# =========================================================
# RANDOM FOREST VALIDATION
# =========================================================

rf_validation = evaluate_model(
    "Random Forest",
    rf_pipeline,
    X_validation,
    y_validation
)

print("\nRandom Forest validation results:")

print(
    f"MAE : {rf_validation['MAE']:.4f}"
)

print(
    f"RMSE: {rf_validation['RMSE']:.4f}"
)


# =========================================================
# MODEL 2 — HIST GRADIENT BOOSTING
# =========================================================

print("\n" + "=" * 70)
print("MODEL 2: HISTOGRAM GRADIENT BOOSTING")
print("=" * 70)

# HistGradientBoosting needs numerical input.
# We therefore use one-hot encoded product IDs.

preprocessor_hgb = ColumnTransformer(
    transformers=[
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore",
                sparse_output=False
            ),
            CATEGORICAL_FEATURES
        ),
        (
            "numeric",
            "passthrough",
            NUMERIC_FEATURES
        )
    ]
)

hgb = HistGradientBoostingRegressor(
    max_iter=300,
    learning_rate=0.05,
    max_leaf_nodes=31,
    l2_regularization=1.0,
    random_state=42
)

hgb_pipeline = Pipeline(
    steps=[
        (
            "preprocessor",
            preprocessor_hgb
        ),
        (
            "model",
            hgb
        )
    ]
)

print("\nTraining HistGradientBoosting...")

hgb_pipeline.fit(
    X_train,
    y_train
)

print(
    "HistGradientBoosting training completed."
)


# =========================================================
# HGB VALIDATION
# =========================================================

hgb_validation = evaluate_model(
    "HistGradientBoosting",
    hgb_pipeline,
    X_validation,
    y_validation
)

print("\nHistGradientBoosting validation results:")

print(
    f"MAE : {hgb_validation['MAE']:.4f}"
)

print(
    f"RMSE: {hgb_validation['RMSE']:.4f}"
)


# =========================================================
# VALIDATION RESULTS
# =========================================================

validation_results = pd.DataFrame(
    [
        rf_validation,
        hgb_validation
    ]
)

print("\n" + "=" * 70)
print("VALIDATION RESULTS")
print("=" * 70)

print(
    validation_results.to_string(
        index=False
    )
)


# =========================================================
# TEST EVALUATION
# =========================================================

print("\n" + "=" * 70)
print("FINAL TEST EVALUATION")
print("=" * 70)

rf_test = evaluate_model(
    "Random Forest",
    rf_pipeline,
    X_test,
    y_test
)

hgb_test = evaluate_model(
    "HistGradientBoosting",
    hgb_pipeline,
    X_test,
    y_test
)

test_results = pd.DataFrame(
    [
        rf_test,
        hgb_test
    ]
)

print(
    test_results.to_string(
        index=False
    )
)


# =========================================================
# SAVE RESULTS
# =========================================================

validation_results.to_csv(
    OUTPUT_DIR / "validation_results.csv",
    index=False
)

test_results.to_csv(
    OUTPUT_DIR / "test_results.csv",
    index=False
)


# =========================================================
# SAVE MODELS
# =========================================================

import joblib

joblib.dump(
    rf_pipeline,
    OUTPUT_DIR / "random_forest_demand.joblib"
)

joblib.dump(
    hgb_pipeline,
    OUTPUT_DIR / "hist_gradient_boosting_demand.joblib"
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DEMAND MODEL TRAINING COMPLETED")
print("=" * 70)

print(
    f"Models saved in: {OUTPUT_DIR}"
)

print("=" * 70)
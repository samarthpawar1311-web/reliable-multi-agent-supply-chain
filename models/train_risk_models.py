import pandas as pd
import numpy as np

from pathlib import Path

from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix
)

import joblib


# =========================================================
# CONFIGURATION
# =========================================================

DATA_DIR = Path(
    "data/processed/dataco/risk_split"
)

MODEL_DIR = Path(
    "models/risk"
)

TARGET = "Late_delivery_risk"
DATE_COLUMN = "order_date"


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("DELIVERY RISK MODEL TRAINING")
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
# SEPARATE TARGET
# =========================================================

y_train = train[TARGET].astype(int)
y_validation = validation[TARGET].astype(int)
y_test = test[TARGET].astype(int)


X_train = train.drop(
    columns=[TARGET, DATE_COLUMN]
).copy()

X_validation = validation.drop(
    columns=[TARGET, DATE_COLUMN]
).copy()

X_test = test.drop(
    columns=[TARGET, DATE_COLUMN]
).copy()


# =========================================================
# IDENTIFY CATEGORICAL FEATURES
# =========================================================

categorical_features = X_train.select_dtypes(
    include=["object", "string"]
).columns.tolist()

numeric_features = X_train.select_dtypes(
    exclude=["object", "string"]
).columns.tolist()


print("\nFeature information:")

print(
    f"Numerical features   : {len(numeric_features)}"
)

print(
    f"Categorical features : {len(categorical_features)}"
)


# =========================================================
# FREQUENCY ENCODING
# =========================================================

print("\nApplying frequency encoding...")


def frequency_encode(
    train_df,
    validation_df,
    test_df,
    categorical_columns
):

    train_result = train_df.copy()
    validation_result = validation_df.copy()
    test_result = test_df.copy()

    frequency_maps = {}

    for column in categorical_columns:

        train_values = (
            train_result[column]
            .astype("string")
            .fillna("MISSING")
        )

        validation_values = (
            validation_result[column]
            .astype("string")
            .fillna("MISSING")
        )

        test_values = (
            test_result[column]
            .astype("string")
            .fillna("MISSING")
        )

        frequencies = (
            train_values
            .value_counts(
                normalize=True
            )
        )

        frequency_maps[column] = (
            frequencies.to_dict()
        )

        train_result[column] = (
            train_values
            .map(frequencies)
            .fillna(0.0)
            .astype(float)
        )

        validation_result[column] = (
            validation_values
            .map(frequencies)
            .fillna(0.0)
            .astype(float)
        )

        test_result[column] = (
            test_values
            .map(frequencies)
            .fillna(0.0)
            .astype(float)
        )

    return (
        train_result,
        validation_result,
        test_result,
        frequency_maps
    )


(
    X_train,
    X_validation,
    X_test,
    frequency_maps
) = frequency_encode(
    X_train,
    X_validation,
    X_test,
    categorical_features
)


# =========================================================
# CONVERT EVERYTHING TO NUMERIC
# =========================================================

X_train = X_train.apply(
    pd.to_numeric,
    errors="coerce"
)

X_validation = X_validation.apply(
    pd.to_numeric,
    errors="coerce"
)

X_test = X_test.apply(
    pd.to_numeric,
    errors="coerce"
)


# =========================================================
# HANDLE MISSING VALUES
# =========================================================

imputer = SimpleImputer(
    strategy="median"
)

X_train = imputer.fit_transform(
    X_train
)

X_validation = imputer.transform(
    X_validation
)

X_test = imputer.transform(
    X_test
)


print(
    f"Final numerical feature count: {X_train.shape[1]}"
)


# =========================================================
# STANDARDIZATION
# =========================================================

scaler = StandardScaler()

X_train_scaled = scaler.fit_transform(
    X_train
)

X_validation_scaled = scaler.transform(
    X_validation
)

X_test_scaled = scaler.transform(
    X_test
)


# =========================================================
# MODEL EVALUATION FUNCTION
# =========================================================

def evaluate_model(
    model,
    X,
    y,
    model_name
):

    predictions = model.predict(
        X
    )

    probabilities = model.predict_proba(
        X
    )[:, 1]

    accuracy = accuracy_score(
        y,
        predictions
    )

    precision = precision_score(
        y,
        predictions,
        zero_division=0
    )

    recall = recall_score(
        y,
        predictions,
        zero_division=0
    )

    f1 = f1_score(
        y,
        predictions,
        zero_division=0
    )

    roc_auc = roc_auc_score(
        y,
        probabilities
    )

    cm = confusion_matrix(
        y,
        predictions
    )

    print(
        f"\n{model_name} results:"
    )

    print(
        f"Accuracy : {accuracy:.4f}"
    )

    print(
        f"Precision: {precision:.4f}"
    )

    print(
        f"Recall   : {recall:.4f}"
    )

    print(
        f"F1-score : {f1:.4f}"
    )

    print(
        f"ROC-AUC  : {roc_auc:.4f}"
    )

    print("\nConfusion Matrix:")

    print(cm)

    return {
        "model": model_name,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "roc_auc": roc_auc
    }


# =========================================================
# MODEL 1 — LOGISTIC REGRESSION
# =========================================================

print("\n" + "=" * 70)
print("MODEL 1: LOGISTIC REGRESSION")
print("=" * 70)

print("\nTraining Logistic Regression...")

logistic_model = LogisticRegression(
    max_iter=500,
    class_weight="balanced",
    solver="lbfgs",
    random_state=42
)

logistic_model.fit(
    X_train_scaled,
    y_train
)

print(
    "Logistic Regression training completed."
)


# =========================================================
# LOGISTIC VALIDATION
# =========================================================

logistic_validation = evaluate_model(
    logistic_model,
    X_validation_scaled,
    y_validation,
    "Logistic Regression"
)


# =========================================================
# MODEL 2 — HISTOGRAM GRADIENT BOOSTING
# =========================================================

print("\n" + "=" * 70)
print("MODEL 2: HISTOGRAM GRADIENT BOOSTING")
print("=" * 70)

print("\nTraining HistGradientBoosting...")

hist_model = HistGradientBoostingClassifier(
    max_iter=150,
    learning_rate=0.08,
    max_leaf_nodes=31,
    l2_regularization=1.0,
    random_state=42
)

hist_model.fit(
    X_train,
    y_train
)

print(
    "HistGradientBoosting training completed."
)


# =========================================================
# HISTOGRAM VALIDATION
# =========================================================

hist_validation = evaluate_model(
    hist_model,
    X_validation,
    y_validation,
    "HistGradientBoosting"
)


# =========================================================
# VALIDATION RESULTS
# =========================================================

validation_results = pd.DataFrame(
    [
        logistic_validation,
        hist_validation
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

logistic_test = evaluate_model(
    logistic_model,
    X_test_scaled,
    y_test,
    "Logistic Regression"
)

hist_test = evaluate_model(
    hist_model,
    X_test,
    y_test,
    "HistGradientBoosting"
)


test_results = pd.DataFrame(
    [
        logistic_test,
        hist_test
    ]
)


print("\n" + "=" * 70)
print("TEST RESULTS")
print("=" * 70)

print(
    test_results.to_string(
        index=False
    )
)


# =========================================================
# SAVE DIRECTORY
# =========================================================

MODEL_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =========================================================
# SAVE RESULTS
# =========================================================

validation_results.to_csv(
    MODEL_DIR / "validation_results.csv",
    index=False
)

test_results.to_csv(
    MODEL_DIR / "test_results.csv",
    index=False
)


# =========================================================
# SAVE MODELS + PREPROCESSING
# =========================================================

joblib.dump(
    logistic_model,
    MODEL_DIR / "logistic_risk_model.joblib"
)

joblib.dump(
    hist_model,
    MODEL_DIR / "hist_gradient_boosting_risk_model.joblib"
)

joblib.dump(
    imputer,
    MODEL_DIR / "risk_imputer.joblib"
)

joblib.dump(
    scaler,
    MODEL_DIR / "risk_scaler.joblib"
)

joblib.dump(
    frequency_maps,
    MODEL_DIR / "risk_frequency_maps.joblib"
)

# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("RISK MODEL TRAINING COMPLETED")
print("=" * 70)

print(
    "Models saved in:",
    MODEL_DIR
)

print("=" * 70)
import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/demand_daily_continuous.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/demand_features.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CREATING DEMAND FORECASTING FEATURES")
print("=" * 70)

print("\nLoading continuous demand dataset...")

df = pd.read_csv(
    INPUT_PATH
)

df["date"] = pd.to_datetime(
    df["date"]
)

print(
    f"Rows loaded: {len(df):,}"
)


# =========================================================
# SORT DATA
# =========================================================

df = df.sort_values(
    [
        "Product Card Id",
        "date"
    ]
).reset_index(drop=True)


# =========================================================
# LAG FEATURES
# =========================================================

print("\nCreating lag features...")

product_group = df.groupby(
    "Product Card Id"
)

df["lag_1"] = product_group[
    "demand"
].shift(1)

df["lag_7"] = product_group[
    "demand"
].shift(7)

df["lag_14"] = product_group[
    "demand"
].shift(14)

df["lag_28"] = product_group[
    "demand"
].shift(28)


# =========================================================
# ROLLING FEATURES
# =========================================================

print("Creating rolling demand features...")

df["rolling_mean_7"] = (
    product_group["demand"]
    .shift(1)
    .rolling(
        window=7,
        min_periods=7
    )
    .mean()
    .reset_index(
        level=0,
        drop=True
    )
)

df["rolling_mean_14"] = (
    product_group["demand"]
    .shift(1)
    .rolling(
        window=14,
        min_periods=14
    )
    .mean()
    .reset_index(
        level=0,
        drop=True
    )
)

df["rolling_mean_28"] = (
    product_group["demand"]
    .shift(1)
    .rolling(
        window=28,
        min_periods=28
    )
    .mean()
    .reset_index(
        level=0,
        drop=True
    )
)


# =========================================================
# CALENDAR FEATURES
# =========================================================

print("Creating calendar features...")

df["day_of_week"] = (
    df["date"].dt.dayofweek
)

df["day_of_month"] = (
    df["date"].dt.day
)

df["week_of_year"] = (
    df["date"].dt.isocalendar().week.astype(int)
)

df["month"] = (
    df["date"].dt.month
)

df["quarter"] = (
    df["date"].dt.quarter
)

df["year"] = (
    df["date"].dt.year
)


# =========================================================
# WEEKEND FEATURE
# =========================================================

df["is_weekend"] = (
    df["day_of_week"] >= 5
).astype(int)


# =========================================================
# REMOVE ROWS WITHOUT HISTORY
# =========================================================

print("\nRemoving rows without sufficient historical data...")

before = len(df)

df = df.dropna(
    subset=[
        "lag_1",
        "lag_7",
        "lag_14",
        "lag_28",
        "rolling_mean_7",
        "rolling_mean_14",
        "rolling_mean_28"
    ]
)

after = len(df)

print(
    f"Rows removed: {before - after:,}"
)


# =========================================================
# SORT AGAIN
# =========================================================

df = df.sort_values(
    [
        "date",
        "Product Card Id"
    ]
).reset_index(drop=True)


# =========================================================
# INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("FEATURE DATASET INFORMATION")
print("=" * 70)

print(
    f"Rows    : {len(df):,}"
)

print(
    f"Columns : {len(df.columns)}"
)

print(
    f"Products: {df['Product Card Id'].nunique()}"
)

print(
    f"Date range: {df['date'].min()} "
    f"to {df['date'].max()}"
)


# =========================================================
# FEATURE LIST
# =========================================================

print("\nFeatures created:")

feature_columns = [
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

for feature in feature_columns:
    print(
        f"  - {feature}"
    )


# =========================================================
# SAVE
# =========================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(
    OUTPUT_PATH,
    index=False
)


# =========================================================
# SAMPLE
# =========================================================

print("\nSample feature records:")

print(
    df[
        [
            "date",
            "Product Card Id",
            "demand",
            "lag_1",
            "lag_7",
            "lag_14",
            "lag_28",
            "rolling_mean_7",
            "rolling_mean_14",
            "rolling_mean_28"
        ]
    ]
    .head(10)
    .to_string(index=False)
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DEMAND FEATURE CREATION COMPLETED")
print("=" * 70)

print(
    f"Saved to: {OUTPUT_PATH}"
)

print("=" * 70)
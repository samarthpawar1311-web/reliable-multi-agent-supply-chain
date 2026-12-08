import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/dataco_clean.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/risk_dataset.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CREATING DELIVERY RISK DATASET")
print("=" * 70)

print("\nLoading cleaned DataCo dataset...")

df = pd.read_csv(
    INPUT_PATH,
    encoding="latin1"
)

print(
    f"Rows loaded: {len(df):,}"
)


# =========================================================
# TARGET
# =========================================================

TARGET = "Late_delivery_risk"


# =========================================================
# REMOVE LEAKAGE COLUMNS
# =========================================================

print("\nRemoving target and leakage columns...")

leakage_columns = [
    "Late_delivery_risk",
    "Days for shipping (real)",
    "Delivery Status",
    "shipping date (DateOrders)"
]

df_model = df.drop(
    columns=leakage_columns,
    errors="ignore"
).copy()


# =========================================================
# REMOVE IDENTIFIER / NON-PREDICTIVE COLUMNS
# =========================================================

identifier_columns = [
    "Order Id",
    "Order Item Id",
    "Customer Id",
    "Order Customer Id",
    "Customer Email",
    "Customer Fname",
    "Customer Lname",
    "Customer Street",
    "Product Image"
]

df_model = df_model.drop(
    columns=identifier_columns,
    errors="ignore"
)


# =========================================================
# DATE FEATURES
# =========================================================

print("\nCreating order-date features...")

df_model["order date (DateOrders)"] = pd.to_datetime(
    df_model["order date (DateOrders)"],
    errors="coerce"
)

df_model["order_year"] = (
    df_model["order date (DateOrders)"]
    .dt.year
)

df_model["order_month"] = (
    df_model["order date (DateOrders)"]
    .dt.month
)

df_model["order_day_of_week"] = (
    df_model["order date (DateOrders)"]
    .dt.dayofweek
)

df_model["order_week_of_year"] = (
    df_model["order date (DateOrders)"]
    .dt.isocalendar()
    .week
    .astype("float")
)

# Original timestamp is no longer required.
df_model = df_model.drop(
    columns=["order date (DateOrders)"]
)


# =========================================================
# TARGET
# =========================================================

df_model[TARGET] = df[TARGET].astype(int)


# =========================================================
# HANDLE MISSING VALUES
# =========================================================

print("\nChecking missing values...")

missing = (
    df_model.isna()
    .sum()
    .sort_values(
        ascending=False
    )
)

missing = missing[
    missing > 0
]

if len(missing) == 0:

    print(
        "No missing values found."
    )

else:

    print(
        missing.to_string()
    )


# =========================================================
# REMOVE ROWS WITH MISSING TARGET
# =========================================================

df_model = df_model.dropna(
    subset=[TARGET]
)


# =========================================================
# BASIC INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("RISK DATASET INFORMATION")
print("=" * 70)

print(
    f"Rows    : {len(df_model):,}"
)

print(
    f"Columns : {len(df_model.columns)}"
)

print(
    f"Target  : {TARGET}"
)


# =========================================================
# TARGET DISTRIBUTION
# =========================================================

print("\nTarget distribution:")

print(
    df_model[TARGET]
    .value_counts()
    .sort_index()
    .to_string()
)

print("\nTarget percentages:")

print(
    (
        df_model[TARGET]
        .value_counts(
            normalize=True
        )
        .sort_index()
        * 100
    )
    .round(2)
    .to_string()
)


# =========================================================
# FEATURE LIST
# =========================================================

print("\nModel columns:")

for column in df_model.columns:
    print(
        f"  - {column}"
    )


# =========================================================
# SAVE DATASET
# =========================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

df_model.to_csv(
    OUTPUT_PATH,
    index=False
)


# =========================================================
# SAMPLE
# =========================================================

print("\nSample records:")

print(
    df_model.head(10).to_string(
        index=False
    )
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DELIVERY RISK DATASET CREATED")
print("=" * 70)

print(
    f"Saved to: {OUTPUT_PATH}"
)

print("=" * 70)
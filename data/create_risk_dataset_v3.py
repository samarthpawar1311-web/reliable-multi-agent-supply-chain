import pandas as pd
from pathlib import Path


INPUT_PATH = Path(
    "data/processed/dataco/dataco_clean.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/risk_dataset_v3.csv"
)


print("=" * 70)
print("CREATING LEAKAGE-SAFE DELIVERY RISK DATASET")
print("=" * 70)


# =========================================================
# LOAD
# =========================================================

print("\nLoading DataCo dataset...")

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
# DROP LEAKAGE / POST-ORDER VARIABLES
# =========================================================

columns_to_drop = [
    # Target
    "Late_delivery_risk",

    # Direct delivery outcome
    "Days for shipping (real)",
    "Delivery Status",
    "shipping date (DateOrders)",

    # Potentially post-transaction / unnecessary financial fields
    "Benefit per order",
    "Sales per customer",
    "Order Item Total",
    "Order Profit Per Order",

    # Order status can change during fulfillment
    "Order Status",

    # Identifiers / non-predictive fields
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


features = df.drop(
    columns=columns_to_drop,
    errors="ignore"
).copy()


# =========================================================
# DATE FEATURES
# =========================================================

print("\nCreating order-date features...")

date_column = "order date (DateOrders)"

features[date_column] = pd.to_datetime(
    features[date_column],
    errors="coerce"
)

features["order_year"] = (
    features[date_column].dt.year
)

features["order_month"] = (
    features[date_column].dt.month
)

features["order_day_of_week"] = (
    features[date_column].dt.dayofweek
)

features["order_week_of_year"] = (
    features[date_column]
    .dt.isocalendar()
    .week
    .astype(float)
)

features["order_date"] = features[date_column].dt.floor("D")

features = features.drop(
    columns=[date_column]
)


# =========================================================
# ADD TARGET
# =========================================================

features[TARGET] = df[TARGET].astype(int)


# =========================================================
# REMOVE MISSING VALUES
# =========================================================

print("\nChecking missing values...")

missing = features.isna().sum()

missing = missing[
    missing > 0
]

if len(missing) > 0:

    print(
        missing.to_string()
    )

    print(
        "\nRemoving rows containing missing values..."
    )

    features = features.dropna()

else:

    print(
        "No missing values found."
    )


# =========================================================
# INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("LEAKAGE-SAFE RISK DATASET")
print("=" * 70)

print(
    f"Rows    : {len(features):,}"
)

print(
    f"Columns : {len(features.columns)}"
)

print(
    f"Target  : {TARGET}"
)


# =========================================================
# TARGET DISTRIBUTION
# =========================================================

print("\nTarget distribution:")

print(
    features[TARGET]
    .value_counts()
    .sort_index()
    .to_string()
)

print("\nTarget percentages:")

print(
    (
        features[TARGET]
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

print("\nFeatures:")

for column in features.columns:

    print(
        f"  - {column}"
    )


# =========================================================
# SAVE
# =========================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

features.to_csv(
    OUTPUT_PATH,
    index=False
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("LEAKAGE-SAFE RISK DATASET CREATED")
print("=" * 70)

print(
    f"Saved to: {OUTPUT_PATH}"
)

print("=" * 70)
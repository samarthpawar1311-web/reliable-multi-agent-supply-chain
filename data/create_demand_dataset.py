import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/dataco_clean.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/demand_daily.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CREATING DAILY DEMAND DATASET")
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
# CONVERT DATE
# =========================================================

print("\nConverting order date...")

df["order date (DateOrders)"] = pd.to_datetime(
    df["order date (DateOrders)"],
    errors="coerce"
)


# =========================================================
# REMOVE INVALID DATES
# =========================================================

before = len(df)

df = df.dropna(
    subset=["order date (DateOrders)"]
)

after = len(df)

print(
    f"Rows removed because of invalid dates: "
    f"{before - after:,}"
)


# =========================================================
# CREATE DATE COLUMN
# =========================================================

df["date"] = (
    df["order date (DateOrders)"]
    .dt.normalize()
)


# =========================================================
# CHECK PRODUCT IDENTIFICATION
# =========================================================

print("\nChecking product information...")

print(
    "Unique product IDs:",
    df["Product Card Id"].nunique()
)

print(
    "Unique product names:",
    df["Product Name"].nunique()
)


# =========================================================
# AGGREGATE ORDER ITEMS
# =========================================================

print("\nAggregating orders into daily product demand...")

daily = (
    df.groupby(
        [
            "date",
            "Product Card Id",
            "Product Name",
            "Category Name",
            "Department Name"
        ],
        as_index=False
    )
    .agg(
        demand=(
            "Order Item Quantity",
            "sum"
        ),

        order_count=(
            "Order Id",
            "nunique"
        ),

        sales=(
            "Sales",
            "sum"
        ),

        avg_product_price=(
            "Product Price",
            "mean"
        ),

        avg_discount=(
            "Order Item Discount",
            "mean"
        )
    )
)


# =========================================================
# SORT DATA
# =========================================================

daily = daily.sort_values(
    [
        "Product Card Id",
        "date"
    ]
).reset_index(drop=True)


# =========================================================
# INFORMATION
# =========================================================

print("\nDaily demand records created:")

print(
    f"Rows    : {len(daily):,}"
)

print(
    f"Columns : {len(daily.columns)}"
)

print(
    "Products:",
    daily["Product Card Id"].nunique()
)

print(
    "Dates:",
    daily["date"].min(),
    "to",
    daily["date"].max()
)


# =========================================================
# SAVE DATASET
# =========================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

daily.to_csv(
    OUTPUT_PATH,
    index=False
)


# =========================================================
# SAMPLE
# =========================================================

print("\nSample records:")

print(
    daily.head(10).to_string(
        index=False
    )
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DAILY DEMAND DATASET CREATED")
print("=" * 70)

print(
    f"Saved to: {OUTPUT_PATH}"
)

print("=" * 70)
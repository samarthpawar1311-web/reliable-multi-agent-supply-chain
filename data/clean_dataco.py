import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/raw/dataco/DataCoSupplyChainDataset.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/dataco_clean.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("DATACO DATA CLEANING")
print("=" * 70)

print("\nLoading dataset...")

df = pd.read_csv(
    INPUT_PATH,
    encoding="latin1"
)

print(f"Original rows    : {len(df):,}")
print(f"Original columns : {len(df.columns)}")


# =========================================================
# REMOVE COMPLETELY MISSING / HIGHLY MISSING COLUMNS
# =========================================================

print("\nRemoving unnecessary missing-value columns...")

columns_to_remove = [
    "Product Description",
    "Order Zipcode",
    "Customer Zipcode"
]

df = df.drop(
    columns=columns_to_remove,
    errors="ignore"
)

print("Removed:")
for column in columns_to_remove:
    print(f"  - {column}")


# =========================================================
# REMOVE PERSONAL / SENSITIVE CUSTOMER INFORMATION
# =========================================================

print("\nRemoving customer personal information...")

personal_columns = [
    "Customer Email",
    "Customer Fname",
    "Customer Lname",
    "Customer Password",
    "Customer Street"
]

df = df.drop(
    columns=personal_columns,
    errors="ignore"
)

print("Removed:")
for column in personal_columns:
    print(f"  - {column}")


# =========================================================
# CONVERT DATE COLUMNS
# =========================================================

print("\nConverting date columns...")

df["order date (DateOrders)"] = pd.to_datetime(
    df["order date (DateOrders)"],
    errors="coerce"
)

df["shipping date (DateOrders)"] = pd.to_datetime(
    df["shipping date (DateOrders)"],
    errors="coerce"
)


# =========================================================
# CHECK INVALID DATES
# =========================================================

invalid_order_dates = df[
    df["order date (DateOrders)"].isna()
].shape[0]

invalid_shipping_dates = df[
    df["shipping date (DateOrders)"].isna()
].shape[0]

print(
    f"Invalid order dates    : {invalid_order_dates}"
)

print(
    f"Invalid shipping dates : {invalid_shipping_dates}"
)


# =========================================================
# REMOVE ROWS WITH INVALID REQUIRED DATES
# =========================================================

before = len(df)

df = df.dropna(
    subset=[
        "order date (DateOrders)"
    ]
)

after = len(df)

print(
    f"\nRows removed because of invalid order date: "
    f"{before - after:,}"
)


# =========================================================
# REMOVE EXACT DUPLICATES
# =========================================================

before = len(df)

df = df.drop_duplicates()

after = len(df)

print(
    f"Duplicate rows removed: {before - after:,}"
)


# =========================================================
# SORT BY ORDER DATE
# =========================================================

df = df.sort_values(
    by="order date (DateOrders)"
).reset_index(drop=True)


# =========================================================
# BASIC NUMERIC VALIDATION
# =========================================================

print("\nChecking important numeric fields...")

numeric_columns = [
    "Order Item Quantity",
    "Sales",
    "Product Price",
    "Order Item Product Price",
    "Days for shipping (real)",
    "Days for shipment (scheduled)"
]

for column in numeric_columns:

    if column in df.columns:

        negative_count = (
            df[column] < 0
        ).sum()

        print(
            f"{column}: "
            f"{negative_count} negative values"
        )


# =========================================================
# SAVE CLEAN DATA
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
# FINAL INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("CLEANING COMPLETED")
print("=" * 70)

print(
    f"Final rows    : {len(df):,}"
)

print(
    f"Final columns : {len(df.columns)}"
)

print(
    f"Saved to      : {OUTPUT_PATH}"
)

print("=" * 70)
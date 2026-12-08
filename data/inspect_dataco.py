import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

DATASET_PATH = Path(
    "data/raw/dataco/DataCoSupplyChainDataset.csv"
)


# =========================================================
# LOAD DATASET
# =========================================================

print("=" * 70)
print("LOADING DATACO SUPPLY CHAIN DATASET")
print("=" * 70)

df = pd.read_csv(
    DATASET_PATH,
    encoding="latin1"
)

print("\nDataset loaded successfully.")


# =========================================================
# BASIC INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("1. BASIC DATASET INFORMATION")
print("=" * 70)

print(f"Rows    : {df.shape[0]:,}")
print(f"Columns : {df.shape[1]}")


# =========================================================
# COLUMN NAMES
# =========================================================

print("\n" + "=" * 70)
print("2. COLUMN NAMES")
print("=" * 70)

for number, column in enumerate(df.columns, start=1):
    print(f"{number:2}. {column}")


# =========================================================
# DATA TYPES
# =========================================================

print("\n" + "=" * 70)
print("3. DATA TYPES")
print("=" * 70)

print(df.dtypes.to_string())


# =========================================================
# MISSING VALUES
# =========================================================

print("\n" + "=" * 70)
print("4. MISSING VALUES")
print("=" * 70)

missing = df.isnull().sum()

missing = missing[missing > 0].sort_values(
    ascending=False
)

if len(missing) == 0:
    print("No missing values found.")
else:
    print(missing.to_string())


# =========================================================
# DUPLICATE ROWS
# =========================================================

print("\n" + "=" * 70)
print("5. DUPLICATE ROWS")
print("=" * 70)

duplicates = df.duplicated().sum()

print(f"Duplicate rows: {duplicates:,}")


# =========================================================
# DATE INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("6. DATE INFORMATION")
print("=" * 70)

order_dates = pd.to_datetime(
    df["order date (DateOrders)"],
    errors="coerce"
)

shipping_dates = pd.to_datetime(
    df["shipping date (DateOrders)"],
    errors="coerce"
)

print(
    "Order date range:",
    order_dates.min(),
    "to",
    order_dates.max()
)

print(
    "Shipping date range:",
    shipping_dates.min(),
    "to",
    shipping_dates.max()
)


# =========================================================
# PRODUCT INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("7. PRODUCT INFORMATION")
print("=" * 70)

print(
    "Unique products:",
    df["Product Name"].nunique()
)

print(
    "Unique categories:",
    df["Category Name"].nunique()
)

print(
    "Unique departments:",
    df["Department Name"].nunique()
)


# =========================================================
# ORDER INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("8. ORDER INFORMATION")
print("=" * 70)

print(
    "Unique orders:",
    df["Order Id"].nunique()
)

print(
    "Unique customers:",
    df["Customer Id"].nunique()
)


# =========================================================
# SHIPPING INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("9. SHIPPING INFORMATION")
print("=" * 70)

print("\nShipping modes:")

print(
    df["Shipping Mode"]
    .value_counts()
    .to_string()
)

print("\nDelivery status:")

print(
    df["Delivery Status"]
    .value_counts()
    .to_string()
)


# =========================================================
# DEMAND INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("10. DEMAND / QUANTITY INFORMATION")
print("=" * 70)

print(
    df["Order Item Quantity"].describe()
)


# =========================================================
# LATE DELIVERY INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("11. LATE DELIVERY INFORMATION")
print("=" * 70)

print(
    df["Late_delivery_risk"]
    .value_counts()
    .sort_index()
    .to_string()
)


# =========================================================
# SAMPLE RECORDS
# =========================================================

print("\n" + "=" * 70)
print("12. SAMPLE RECORDS")
print("=" * 70)

print(
    df[
        [
            "Order Id",
            "Product Name",
            "order date (DateOrders)",
            "Order Item Quantity",
            "Sales",
            "Days for shipping (real)",
            "Days for shipment (scheduled)",
            "Late_delivery_risk",
            "Shipping Mode"
        ]
    ].head(10).to_string(index=False)
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DATASET INSPECTION COMPLETED")
print("=" * 70)
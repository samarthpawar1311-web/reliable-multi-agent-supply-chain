import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/dataco_clean.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("DATACO EXPLORATORY DATA ANALYSIS")
print("=" * 70)

df = pd.read_csv(
    INPUT_PATH,
    encoding="latin1"
)

# Convert dates again after reading CSV
df["order date (DateOrders)"] = pd.to_datetime(
    df["order date (DateOrders)"],
    errors="coerce"
)

print("\nDataset loaded successfully.")

print(
    f"Rows    : {len(df):,}"
)

print(
    f"Columns : {len(df.columns)}"
)


# =========================================================
# 1. DATE RANGE
# =========================================================

print("\n" + "=" * 70)
print("1. DATE RANGE")
print("=" * 70)

print(
    "Start:",
    df["order date (DateOrders)"].min()
)

print(
    "End:",
    df["order date (DateOrders)"].max()
)


# =========================================================
# 2. DAILY ORDER VOLUME
# =========================================================

print("\n" + "=" * 70)
print("2. DAILY ORDER VOLUME")
print("=" * 70)

daily_orders = (
    df.groupby(
        df["order date (DateOrders)"].dt.date
    )["Order Id"]
    .nunique()
)

print(
    "Number of days:",
    len(daily_orders)
)

print(
    "\nAverage daily orders:",
    round(daily_orders.mean(), 2)
)

print(
    "Minimum daily orders:",
    daily_orders.min()
)

print(
    "Maximum daily orders:",
    daily_orders.max()
)


# =========================================================
# 3. DAILY DEMAND
# =========================================================

print("\n" + "=" * 70)
print("3. DAILY DEMAND")
print("=" * 70)

daily_demand = (
    df.groupby(
        df["order date (DateOrders)"].dt.date
    )["Order Item Quantity"]
    .sum()
)

print(
    "Average daily quantity:",
    round(daily_demand.mean(), 2)
)

print(
    "Minimum daily quantity:",
    daily_demand.min()
)

print(
    "Maximum daily quantity:",
    daily_demand.max()
)


# =========================================================
# 4. PRODUCT DEMAND
# =========================================================

print("\n" + "=" * 70)
print("4. PRODUCT DEMAND")
print("=" * 70)

product_demand = (
    df.groupby("Product Name")["Order Item Quantity"]
    .sum()
    .sort_values(ascending=False)
)

print("\nTop 20 products by total quantity:")

print(
    product_demand.head(20).to_string()
)


# =========================================================
# 5. PRODUCT FREQUENCY
# =========================================================

print("\n" + "=" * 70)
print("5. PRODUCT FREQUENCY")
print("=" * 70)

product_frequency = (
    df["Product Name"]
    .value_counts()
)

print(
    product_frequency.describe()
)

print(
    "\nTop 20 products by number of order items:"
)

print(
    product_frequency.head(20).to_string()
)


# =========================================================
# 6. CATEGORY DEMAND
# =========================================================

print("\n" + "=" * 70)
print("6. CATEGORY DEMAND")
print("=" * 70)

category_demand = (
    df.groupby("Category Name")["Order Item Quantity"]
    .sum()
    .sort_values(ascending=False)
)

print(
    category_demand.head(20).to_string()
)


# =========================================================
# 7. MONTHLY DEMAND
# =========================================================

print("\n" + "=" * 70)
print("7. MONTHLY DEMAND")
print("=" * 70)

df["year_month"] = (
    df["order date (DateOrders)"]
    .dt.to_period("M")
)

monthly_demand = (
    df.groupby("year_month")["Order Item Quantity"]
    .sum()
)

print(
    monthly_demand.to_string()
)


# =========================================================
# 8. DAY OF WEEK DEMAND
# =========================================================

print("\n" + "=" * 70)
print("8. DAY OF WEEK DEMAND")
print("=" * 70)

df["day_of_week"] = (
    df["order date (DateOrders)"]
    .dt.day_name()
)

weekday_demand = (
    df.groupby("day_of_week")["Order Item Quantity"]
    .sum()
)

weekday_order = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday"
]

weekday_demand = weekday_demand.reindex(
    weekday_order
)

print(
    weekday_demand.to_string()
)


# =========================================================
# 9. SHIPPING MODE
# =========================================================

print("\n" + "=" * 70)
print("9. SHIPPING MODE")
print("=" * 70)

shipping_summary = (
    df.groupby("Shipping Mode")
    .agg(
        orders=("Order Id", "nunique"),
        quantity=("Order Item Quantity", "sum"),
        late_rate=("Late_delivery_risk", "mean")
    )
)

shipping_summary["late_rate_percent"] = (
    shipping_summary["late_rate"] * 100
)

shipping_summary = shipping_summary.drop(
    columns=["late_rate"]
)

print(
    shipping_summary.sort_values(
        "late_rate_percent",
        ascending=False
    ).to_string()
)


# =========================================================
# 10. MARKET RISK
# =========================================================

print("\n" + "=" * 70)
print("10. MARKET DELIVERY RISK")
print("=" * 70)

market_summary = (
    df.groupby("Market")
    .agg(
        orders=("Order Id", "nunique"),
        quantity=("Order Item Quantity", "sum"),
        late_rate=("Late_delivery_risk", "mean")
    )
)

market_summary["late_rate_percent"] = (
    market_summary["late_rate"] * 100
)

market_summary = market_summary.drop(
    columns=["late_rate"]
)

print(
    market_summary.sort_values(
        "late_rate_percent",
        ascending=False
    ).to_string()
)


# =========================================================
# 11. REGION RISK
# =========================================================

print("\n" + "=" * 70)
print("11. REGION DELIVERY RISK")
print("=" * 70)

region_summary = (
    df.groupby("Order Region")
    .agg(
        orders=("Order Id", "nunique"),
        quantity=("Order Item Quantity", "sum"),
        late_rate=("Late_delivery_risk", "mean")
    )
)

region_summary["late_rate_percent"] = (
    region_summary["late_rate"] * 100
)

region_summary = region_summary.drop(
    columns=["late_rate"]
)

print(
    region_summary.sort_values(
        "late_rate_percent",
        ascending=False
    ).to_string()
)


# =========================================================
# 12. DELIVERY RISK
# =========================================================

print("\n" + "=" * 70)
print("12. OVERALL DELIVERY RISK")
print("=" * 70)

risk_distribution = (
    df["Late_delivery_risk"]
    .value_counts()
    .sort_index()
)

print(
    risk_distribution.to_string()
)

print(
    "\nLate delivery percentage:",
    round(
        df["Late_delivery_risk"].mean() * 100,
        2
    ),
    "%"
)


# =========================================================
# 13. ACTUAL VS SCHEDULED SHIPPING
# =========================================================

print("\n" + "=" * 70)
print("13. SHIPPING TIME")
print("=" * 70)

print(
    "\nActual shipping days:"
)

print(
    df["Days for shipping (real)"]
    .describe()
    .to_string()
)

print(
    "\nScheduled shipping days:"
)

print(
    df["Days for shipment (scheduled)"]
    .describe()
    .to_string()
)


# =========================================================
# 14. SHIPPING DELAY
# =========================================================

df["shipping_delay"] = (
    df["Days for shipping (real)"]
    -
    df["Days for shipment (scheduled)"]
)

print("\n" + "=" * 70)
print("14. SHIPPING DELAY")
print("=" * 70)

print(
    df["shipping_delay"]
    .describe()
    .to_string()
)


# =========================================================
# 15. PRODUCT COUNT
# =========================================================

print("\n" + "=" * 70)
print("15. UNIQUE ENTITIES")
print("=" * 70)

print(
    "Products:",
    df["Product Name"].nunique()
)

print(
    "Categories:",
    df["Category Name"].nunique()
)

print(
    "Departments:",
    df["Department Name"].nunique()
)

print(
    "Markets:",
    df["Market"].nunique()
)

print(
    "Regions:",
    df["Order Region"].nunique()
)

print(
    "Countries:",
    df["Order Country"].nunique()
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("EDA COMPLETED")
print("=" * 70)
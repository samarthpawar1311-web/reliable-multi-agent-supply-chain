import pandas as pd
import mysql.connector
from pathlib import Path
import math


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dataco"
    / "dataco_clean.csv"
)

SUPPLIER_IDS = [1, 2, 3, 4]

BATCH_SIZE = 5000


# ============================================================
# MYSQL CONNECTION
# ============================================================

def get_connection():

    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Samarth@11",
        database="supply_chain_ai"
    )


# ============================================================
# LOAD DATACO DATASET
# ============================================================

print("=" * 70)
print("CREATING SUPPLIER PERFORMANCE DATA")
print("=" * 70)

print("\nLoading DataCo dataset...")

df = pd.read_csv(
    DATASET_PATH,
    encoding="latin1"
)

print(f"Rows loaded: {len(df):,}")


# ============================================================
# CONVERT DATES
# ============================================================

print("\nConverting dates...")

df["order_date"] = pd.to_datetime(
    df["order date (DateOrders)"],
    errors="coerce"
)

df["shipping_date"] = pd.to_datetime(
    df["shipping date (DateOrders)"],
    errors="coerce"
)


# ============================================================
# REMOVE INVALID RECORDS
# ============================================================

before = len(df)

df = df.dropna(
    subset=[
        "Order Id",
        "order_date",
        "shipping_date",
        "Order Item Quantity",
        "Days for shipment (scheduled)",
        "Days for shipping (real)"
    ]
)

removed = before - len(df)

print(f"Rows removed because of invalid data: {removed:,}")


# ============================================================
# CALCULATE SUPPLIER PERFORMANCE VALUES
# ============================================================

print("\nCreating supplier performance records...")


# ------------------------------------------------------------
# Project supplier assignment
# ------------------------------------------------------------
#
# DataCo does not contain supplier IDs.
#
# Therefore, supplier attribution is generated using a
# deterministic rule based on Order Id.
#
# This means:
#
# DataCo delivery information = REAL
# Supplier attribution       = PROJECT-SYNTHETIC
#
# This can later be replaced with a real supplier dataset.
# ------------------------------------------------------------

df["supplier_id"] = (
    df["Order Id"].astype(int) % len(SUPPLIER_IDS)
) + 1


# ------------------------------------------------------------
# Promised delivery time
# ------------------------------------------------------------

df["promised_days"] = (
    df["Days for shipment (scheduled)"]
    .astype(int)
)


# ------------------------------------------------------------
# Actual delivery time
# ------------------------------------------------------------

df["actual_days"] = (
    df["Days for shipping (real)"]
    .astype(int)
)


# ------------------------------------------------------------
# Ordered quantity
# ------------------------------------------------------------

df["promised_quantity"] = (
    df["Order Item Quantity"]
    .astype(int)
)


# ------------------------------------------------------------
# Delivered quantity
# ------------------------------------------------------------
#
# DataCo does not contain an explicit delivered quantity.
#
# We therefore use:
#
# non-cancelled order -> ordered quantity considered fulfilled
# cancelled order     -> 0
#
# This is a fulfillment proxy, not a directly observed
# delivered-quantity field.
# ------------------------------------------------------------

cancelled_mask = (
    df["Delivery Status"]
    .astype(str)
    .str.lower()
    .str.contains("canceled|cancelled", regex=True)
)

df["delivered_quantity"] = df["promised_quantity"]

df.loc[
    cancelled_mask,
    "delivered_quantity"
] = 0


# ============================================================
# DELAY FLAG
# ============================================================

df["delay_flag"] = (
    df["Late_delivery_risk"]
    .astype(int)
)


# ============================================================
# QUALITY SCORE
# ============================================================
#
# This is a fulfillment-quality proxy.
#
# 100 = quantity fulfilled
# 0   = cancelled / not fulfilled
#
# We are NOT calling this a real product-quality measurement.
# ============================================================

df["quality_score"] = 100.0

df.loc[
    cancelled_mask,
    "quality_score"
] = 0.0


# ============================================================
# SELECT DATABASE COLUMNS
# ============================================================

performance_df = df[
    [
        "supplier_id",
        "Order Id",
        "promised_days",
        "actual_days",
        "promised_quantity",
        "delivered_quantity",
        "quality_score",
        "delay_flag"
    ]
].copy()


performance_df = performance_df.rename(
    columns={
        "Order Id": "order_id"
    }
)


# ============================================================
# REMOVE DUPLICATE ORDER/SUPPLIER RECORDS
# ============================================================

performance_df = performance_df.drop_duplicates(
    subset=[
        "supplier_id",
        "order_id"
    ]
)


print("\nSupplier performance dataset:")
print(
    f"Rows    : {len(performance_df):,}"
)

print(
    f"Suppliers: "
    f"{performance_df['supplier_id'].nunique()}"
)


# ============================================================
# DISPLAY SUPPLIER DISTRIBUTION
# ============================================================

print("\nSupplier record distribution:")

print(
    performance_df["supplier_id"]
    .value_counts()
    .sort_index()
)


# ============================================================
# DISPLAY PERFORMANCE SUMMARY
# ============================================================

print("\nPerformance summary:")

summary = (
    performance_df
    .groupby("supplier_id")
    .agg(
        records=("order_id", "count"),
        avg_promised_days=("promised_days", "mean"),
        avg_actual_days=("actual_days", "mean"),
        avg_quality=("quality_score", "mean"),
        delay_rate=("delay_flag", "mean")
    )
    .reset_index()
)

summary["delay_rate"] = (
    summary["delay_rate"] * 100
)

print(summary.to_string(index=False))


# ============================================================
# MYSQL CONNECTION
# ============================================================

print("\nConnecting to MySQL...")

connection = get_connection()

cursor = connection.cursor()


# ============================================================
# CLEAR OLD PERFORMANCE DATA
# ============================================================
#
# We recreate this project's generated performance data so
# repeated execution does not create duplicate records.
# ============================================================

print("\nRemoving existing supplier performance records...")

cursor.execute(
    "DELETE FROM supplier_performance"
)

connection.commit()

print("Existing records removed.")


# ============================================================
# INSERT DATA
# ============================================================

print("\nInserting supplier performance records...")

insert_query = """
INSERT INTO supplier_performance
(
    supplier_id,
    order_id,
    promised_days,
    actual_days,
    promised_quantity,
    delivered_quantity,
    quality_score,
    delay_flag
)
VALUES
(
    %s,
    %s,
    %s,
    %s,
    %s,
    %s,
    %s,
    %s
)
"""


records = []

total_records = len(performance_df)

for row in performance_df.itertuples(index=False):

    records.append(
        (
            int(row.supplier_id),
            int(row.order_id),
            int(row.promised_days),
            int(row.actual_days),
            int(row.promised_quantity),
            int(row.delivered_quantity),
            float(row.quality_score),
            int(row.delay_flag)
        )
    )

    if len(records) >= BATCH_SIZE:

        cursor.executemany(
            insert_query,
            records
        )

        connection.commit()

        print(
            f"Inserted "
            f"{min(total_records, len(records)):,} "
            f"records..."
        )

        records = []


# ------------------------------------------------------------
# Insert remaining records
# ------------------------------------------------------------

if records:

    cursor.executemany(
        insert_query,
        records
    )

    connection.commit()


# ============================================================
# VERIFY
# ============================================================

print("\nVerifying database records...")

cursor.execute(
    """
    SELECT COUNT(*)
    FROM supplier_performance
    """
)

total_database_records = cursor.fetchone()[0]

print(
    f"Total supplier performance records: "
    f"{total_database_records:,}"
)


# ============================================================
# SUPPLIER SUMMARY FROM MYSQL
# ============================================================

print("\nDatabase supplier summary:")

cursor.execute(
    """
    SELECT
        supplier_id,
        COUNT(*) AS records,
        ROUND(AVG(promised_days), 2) AS avg_promised_days,
        ROUND(AVG(actual_days), 2) AS avg_actual_days,
        ROUND(AVG(quality_score), 2) AS avg_quality,
        ROUND(AVG(delay_flag) * 100, 2) AS delay_percentage
    FROM supplier_performance
    GROUP BY supplier_id
    ORDER BY supplier_id
    """
)

for row in cursor.fetchall():

    print(
        f"Supplier {row[0]} | "
        f"Records: {row[1]:,} | "
        f"Promised: {row[2]} days | "
        f"Actual: {row[3]} days | "
        f"Quality: {row[4]} | "
        f"Delay: {row[5]}%"
    )


# ============================================================
# CLOSE CONNECTION
# ============================================================

cursor.close()
connection.close()


print("\n" + "=" * 70)
print("SUPPLIER PERFORMANCE DATA CREATION COMPLETED")
print("=" * 70)
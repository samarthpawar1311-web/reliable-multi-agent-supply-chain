import pandas as pd
import mysql.connector
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Samarth@11",
    "database": "supply_chain_ai"
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "dataco"
    / "dataco_clean.csv"
)


# ============================================================
# LOAD DATACO DATA
# ============================================================

print("=" * 70)
print("IMPORTING DATACO PRODUCTS INTO MYSQL")
print("=" * 70)

print("\nLoading DataCo dataset...")

df = pd.read_csv(
    DATASET_PATH,
    encoding="latin1"
)

print(f"Rows loaded: {len(df):,}")


# ============================================================
# CHECK REQUIRED COLUMNS
# ============================================================

required_columns = [
    "Product Card Id",
    "Product Name",
    "Category Name",
    "Product Price"
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:

    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )


# ============================================================
# CREATE UNIQUE PRODUCT DATASET
# ============================================================

print("\nExtracting unique DataCo products...")

products_df = (
    df[
        [
            "Product Card Id",
            "Product Name",
            "Category Name",
            "Product Price"
        ]
    ]
    .drop_duplicates(
        subset=["Product Card Id"]
    )
    .copy()
)

products_df = products_df.dropna(
    subset=[
        "Product Card Id",
        "Product Name",
        "Product Price"
    ]
)

print(
    f"Unique DataCo products: "
    f"{len(products_df):,}"
)


# ============================================================
# CONNECT TO MYSQL
# ============================================================

print("\nConnecting to MySQL...")

connection = mysql.connector.connect(
    **DB_CONFIG
)

cursor = connection.cursor(
    dictionary=True
)

print("MySQL connection successful.")


# ============================================================
# LOAD EXISTING PRODUCTS
# ============================================================

cursor.execute(
    """
    SELECT
        product_id,
        product_name
    FROM products
    """
)

existing_products = cursor.fetchall()

print(
    f"Existing MySQL products: "
    f"{len(existing_products):,}"
)


# ============================================================
# CREATE EXISTING PRODUCT NAME SET
# ============================================================

existing_names = {
    row["product_name"].strip().lower()
    for row in existing_products
}


# ============================================================
# INSERT DATACO PRODUCTS
# ============================================================

insert_query = """
INSERT INTO products
(
    product_name,
    category,
    unit_cost,
    safety_stock
)
VALUES
(
    %s,
    %s,
    %s,
    %s
)
"""

inserted = 0
skipped = 0

print("\nImporting DataCo products...")

for row in products_df.itertuples(
    index=False
):

    product_name = str(
        row[1]
    ).strip()

    category = (
        None
        if pd.isna(row[2])
        else str(row[2]).strip()
    )

    unit_cost = float(
        row[3]
    )

    # --------------------------------------------------------
    # Avoid duplicate product names
    # --------------------------------------------------------

    if product_name.lower() in existing_names:

        skipped += 1

        continue

    # --------------------------------------------------------
    # Initial operational safety stock
    #
    # This is not claimed to be DataCo's actual
    # safety stock. It is an initial value for
    # the project's operational database.
    # --------------------------------------------------------

    safety_stock = 0

    cursor.execute(
        insert_query,
        (
            product_name,
            category,
            unit_cost,
            safety_stock
        )
    )

    existing_names.add(
        product_name.lower()
    )

    inserted += 1


# ============================================================
# COMMIT
# ============================================================

connection.commit()


# ============================================================
# VERIFY
# ============================================================

cursor.execute(
    "SELECT COUNT(*) AS total FROM products"
)

total_products = cursor.fetchone()["total"]


print("\n" + "=" * 70)
print("PRODUCT IMPORT COMPLETED")
print("=" * 70)

print(
    f"DataCo unique products : "
    f"{len(products_df):,}"
)

print(
    f"Products inserted      : "
    f"{inserted:,}"
)

print(
    f"Products skipped       : "
    f"{skipped:,}"
)

print(
    f"Total MySQL products   : "
    f"{total_products:,}"
)

print("=" * 70)


# ============================================================
# CLOSE CONNECTION
# ============================================================

cursor.close()
connection.close()
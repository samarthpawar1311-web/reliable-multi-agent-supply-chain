import pandas as pd
import mysql.connector

from pathlib import Path
from datetime import timedelta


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

MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Samarth@11",
    "database": "supply_chain_ai"
}

BATCH_SIZE = 1000


# ============================================================
# LOAD DATACO DATASET
# ============================================================

print("=" * 70)
print("IMPORTING DATACO ORDERS INTO MYSQL")
print("=" * 70)

print("\nLoading DataCo dataset...")

df = pd.read_csv(
    DATASET_PATH,
    encoding="latin1"
)

print(
    f"Rows loaded: {len(df):,}"
)


# ============================================================
# VALIDATE REQUIRED COLUMNS
# ============================================================

required_columns = [
    "Order Id",
    "Product Card Id",
    "Product Name",
    "Order Item Quantity",
    "Order Item Product Price",
    "Days for shipment (scheduled)",
    "order date (DateOrders)",
    "shipping date (DateOrders)",
    "Order Status"
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:

    print("\nERROR: Missing required columns:")

    for column in missing_columns:
        print(f"  - {column}")

    raise ValueError(
        "Required DataCo columns are missing."
    )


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

before_count = len(df)

df = df.dropna(
    subset=[
        "Order Id",
        "Product Card Id",
        "Order Item Quantity",
        "Order Item Product Price",
        "order_date"
    ]
)

removed = before_count - len(df)

print(
    f"Rows removed because of invalid data: "
    f"{removed:,}"
)


# ============================================================
# CONNECT TO MYSQL
# ============================================================

print("\nConnecting to MySQL...")

connection = mysql.connector.connect(
    **MYSQL_CONFIG
)

cursor = connection.cursor(
    dictionary=True
)

print("MySQL connection successful.")


# ============================================================
# LOAD PRODUCT MAPPING
# ============================================================

print("\nLoading MySQL product mapping...")

cursor.execute(
    """
    SELECT
        product_id,
        product_name
    FROM products
    """
)

mysql_products = cursor.fetchall()

print(
    f"MySQL products available: "
    f"{len(mysql_products):,}"
)


# ============================================================
# CREATE PRODUCT NAME → MYSQL ID MAPPING
# ============================================================

product_name_to_id = {}

for product in mysql_products:

    product_name = (
        str(product["product_name"])
        .strip()
        .lower()
    )

    product_name_to_id[
        product_name
    ] = product["product_id"]


# ============================================================
# CREATE DATACO PRODUCT → MYSQL PRODUCT MAPPING
# ============================================================

print("\nCreating DataCo product mapping...")

product_mapping = {}

# DataCo contains Product Card Id and Product Name.
# We use both to match the DataCo product with
# the corresponding MySQL product.

unique_products = (
    df[
        [
            "Product Card Id",
            "Product Name"
        ]
    ]
    .drop_duplicates(
        subset=["Product Card Id"]
    )
)

for _, product in unique_products.iterrows():

    dataco_product_id = int(
        product["Product Card Id"]
    )

    product_name = (
        str(product["Product Name"])
        .strip()
        .lower()
    )

    mysql_product_id = (
        product_name_to_id.get(
            product_name
        )
    )

    if mysql_product_id is not None:

        product_mapping[
            dataco_product_id
        ] = mysql_product_id


print(
    f"DataCo products matched to MySQL: "
    f"{len(product_mapping):,}"
)


# ============================================================
# LOAD ACTIVE SUPPLIERS
# ============================================================

print("\nLoading active suppliers...")

cursor.execute(
    """
    SELECT
        supplier_id,
        supplier_name
    FROM suppliers
    WHERE status = 'ACTIVE'
    ORDER BY supplier_id
    """
)

suppliers = cursor.fetchall()

if not suppliers:

    cursor.close()
    connection.close()

    raise RuntimeError(
        "No active suppliers found in MySQL."
    )

supplier_ids = [
    int(row["supplier_id"])
    for row in suppliers
]

print(
    f"Active suppliers found: "
    f"{len(supplier_ids)}"
)

print(
    f"Supplier IDs: {supplier_ids}"
)


# ============================================================
# SUPPLIER ASSIGNMENT
# ============================================================

def assign_supplier(order_id):
    """
    Assign an existing internal supplier to a DataCo order.

    DataCo does not contain our internal supplier_id.
    Therefore the application layer assigns suppliers
    deterministically.

    The same DataCo order will always receive the
    same supplier.
    """

    index = (
        int(order_id)
        % len(supplier_ids)
    )

    return supplier_ids[index]


# ============================================================
# ORDER STATUS CONVERSION
# ============================================================

def convert_status(status):
    """
    Convert DataCo order status to the ENUM values
    supported by our MySQL orders table.
    """

    if pd.isna(status):

        return "PENDING"

    status = (
        str(status)
        .strip()
        .upper()
    )

    if status in {
        "PENDING",
        "PENDING_PAYMENT"
    }:

        return "PENDING"

    if status in {
        "PROCESSING"
    }:

        return "CONFIRMED"

    if status in {
        "SHIPPED"
    }:

        return "IN_TRANSIT"

    if status in {
        "COMPLETE",
        "COMPLETED"
    }:

        return "DELIVERED"

    if status in {
        "CANCELED",
        "CANCELLED"
    }:

        return "CANCELLED"

    return "PENDING"


# ============================================================
# PREPARE ORDER RECORDS
# ============================================================

print("\nPreparing order records...")

records = []

skipped_products = 0

skipped_invalid = 0

for _, row in df.iterrows():

    # --------------------------------------------------------
    # DataCo Order ID
    # --------------------------------------------------------

    try:

        dataco_order_id = int(
            row["Order Id"]
        )

    except (
        ValueError,
        TypeError
    ):

        skipped_invalid += 1

        continue


    # --------------------------------------------------------
    # DataCo Product ID
    # --------------------------------------------------------

    try:

        dataco_product_id = int(
            row["Product Card Id"]
        )

    except (
        ValueError,
        TypeError
    ):

        skipped_invalid += 1

        continue


    # --------------------------------------------------------
    # Find corresponding MySQL product
    # --------------------------------------------------------

    mysql_product_id = (
        product_mapping.get(
            dataco_product_id
        )
    )

    if mysql_product_id is None:

        skipped_products += 1

        continue


    # --------------------------------------------------------
    # Quantity
    # --------------------------------------------------------

    try:

        quantity = int(
            row["Order Item Quantity"]
        )

    except (
        ValueError,
        TypeError
    ):

        skipped_invalid += 1

        continue


    if quantity <= 0:

        skipped_invalid += 1

        continue


    # --------------------------------------------------------
    # Product price
    # --------------------------------------------------------

    try:

        price = float(
            row["Order Item Product Price"]
        )

    except (
        ValueError,
        TypeError
    ):

        skipped_invalid += 1

        continue


    if price < 0:

        skipped_invalid += 1

        continue


    # --------------------------------------------------------
    # Order date
    # --------------------------------------------------------

    order_date = row[
        "order_date"
    ]

    if pd.isna(order_date):

        skipped_invalid += 1

        continue


    # --------------------------------------------------------
    # Shipping date
    # --------------------------------------------------------

    shipping_date = row[
        "shipping_date"
    ]


    # --------------------------------------------------------
    # Scheduled shipping days
    # --------------------------------------------------------

    scheduled_days = row[
        "Days for shipment (scheduled)"
    ]

    if pd.isna(
        scheduled_days
    ):

        scheduled_days = 0

    try:

        scheduled_days = int(
            scheduled_days
        )

    except (
        ValueError,
        TypeError
    ):

        scheduled_days = 0


    # --------------------------------------------------------
    # Expected delivery date
    # --------------------------------------------------------

    expected_delivery_date = (
        order_date
        + timedelta(
            days=scheduled_days
        )
    ).date()


    # --------------------------------------------------------
    # Actual delivery date
    # --------------------------------------------------------

    if pd.isna(
        shipping_date
    ):

        actual_delivery_date = None

    else:

        actual_delivery_date = (
            shipping_date.date()
        )


    # --------------------------------------------------------
    # Assign supplier
    # --------------------------------------------------------

    supplier_id = assign_supplier(
        dataco_order_id
    )


    # --------------------------------------------------------
    # Convert order status
    # --------------------------------------------------------

    status = convert_status(
        row["Order Status"]
    )


    # --------------------------------------------------------
    # Add record
    # --------------------------------------------------------

    records.append(
        (
            mysql_product_id,
            supplier_id,
            quantity,
            price,
            expected_delivery_date,
            actual_delivery_date,
            status
        )
    )


print(
    f"Prepared records: "
    f"{len(records):,}"
)

print(
    f"Skipped records because of "
    f"unmatched products: "
    f"{skipped_products:,}"
)

print(
    f"Skipped invalid records: "
    f"{skipped_invalid:,}"
)


# ============================================================
# CHECK FOR EMPTY DATA
# ============================================================

if not records:

    cursor.close()
    connection.close()

    raise RuntimeError(
        "No valid order records were prepared."
    )


# ============================================================
# INSERT INTO MYSQL
# ============================================================

print("\nInserting orders into MySQL...")

insert_query = """
INSERT INTO orders
(
    product_id,
    supplier_id,
    quantity,
    offered_price,
    expected_delivery_date,
    actual_delivery_date,
    status
)
VALUES
(
    %s,
    %s,
    %s,
    %s,
    %s,
    %s,
    %s
)
"""


inserted = 0

for start in range(
    0,
    len(records),
    BATCH_SIZE
):

    batch = records[
        start:
        start + BATCH_SIZE
    ]

    cursor.executemany(
        insert_query,
        batch
    )

    connection.commit()

    inserted += len(batch)

    print(
        f"Inserted "
        f"{inserted:,} "
        f"/ "
        f"{len(records):,} "
        f"orders..."
    )


# ============================================================
# VERIFY TOTAL ORDERS
# ============================================================

print(
    "\nVerifying MySQL orders table..."
)

cursor.execute(
    """
    SELECT
        COUNT(*) AS total
    FROM orders
    """
)

total_orders = cursor.fetchone()[
    "total"
]


# ============================================================
# VERIFY SUPPLIER DISTRIBUTION
# ============================================================

cursor.execute(
    """
    SELECT
        supplier_id,
        COUNT(*) AS order_count
    FROM orders
    GROUP BY supplier_id
    ORDER BY supplier_id
    """
)

supplier_distribution = (
    cursor.fetchall()
)


# ============================================================
# VERIFY PRODUCT DISTRIBUTION
# ============================================================

cursor.execute(
    """
    SELECT
        COUNT(DISTINCT product_id) AS
        products_used
    FROM orders
    """
)

products_used = cursor.fetchone()[
    "products_used"
]


# ============================================================
# VERIFY ORDER STATUS DISTRIBUTION
# ============================================================

cursor.execute(
    """
    SELECT
        status,
        COUNT(*) AS order_count
    FROM orders
    GROUP BY status
    ORDER BY status
    """
)

status_distribution = (
    cursor.fetchall()
)


# ============================================================
# CLOSE MYSQL
# ============================================================

cursor.close()

connection.close()


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("ORDER IMPORT COMPLETED")
print("=" * 70)

print(
    f"DataCo rows loaded       : "
    f"{len(df):,}"
)

print(
    f"Orders prepared          : "
    f"{len(records):,}"
)

print(
    f"Orders inserted          : "
    f"{inserted:,}"
)

print(
    f"Unmatched product rows   : "
    f"{skipped_products:,}"
)

print(
    f"Invalid rows skipped     : "
    f"{skipped_invalid:,}"
)

print(
    f"Total MySQL orders       : "
    f"{total_orders:,}"
)

print(
    f"Products used            : "
    f"{products_used:,}"
)


# ============================================================
# SUPPLIER DISTRIBUTION
# ============================================================

print("\nSupplier distribution:")

for row in supplier_distribution:

    print(
        f"Supplier "
        f"{row['supplier_id']}: "
        f"{row['order_count']:,} orders"
    )


# ============================================================
# STATUS DISTRIBUTION
# ============================================================

print("\nOrder status distribution:")

for row in status_distribution:

    print(
        f"{row['status']}: "
        f"{row['order_count']:,}"
    )


print("=" * 70)
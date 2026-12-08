import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/demand_daily.csv"
)

OUTPUT_PATH = Path(
    "data/processed/dataco/demand_daily_continuous.csv"
)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CREATING CONTINUOUS PRODUCT-DAY DEMAND DATASET")
print("=" * 70)

print("\nLoading daily demand dataset...")

df = pd.read_csv(
    INPUT_PATH
)

df["date"] = pd.to_datetime(
    df["date"]
)

print(
    f"Original daily records: {len(df):,}"
)

print(
    f"Products: {df['Product Card Id'].nunique()}"
)


# =========================================================
# CREATE CONTINUOUS DATE RANGE PER PRODUCT
# =========================================================

print("\nCreating continuous dates for each product...")

result = []

group_columns = [
    "Product Card Id",
    "Product Name",
    "Category Name",
    "Department Name"
]

for product_info, group in df.groupby(
    group_columns,
    sort=False
):

    (
        product_id,
        product_name,
        category_name,
        department_name
    ) = product_info

    group = group.sort_values(
        "date"
    ).copy()

    start_date = group["date"].min()
    end_date = group["date"].max()

    date_range = pd.date_range(
        start=start_date,
        end=end_date,
        freq="D"
    )

    product_frame = pd.DataFrame({
        "date": date_range,
        "Product Card Id": product_id,
        "Product Name": product_name,
        "Category Name": category_name,
        "Department Name": department_name
    })

    product_frame = product_frame.merge(
        group[
            [
                "date",
                "demand",
                "order_count",
                "sales",
                "avg_product_price",
                "avg_discount"
            ]
        ],
        on="date",
        how="left"
    )

    result.append(
        product_frame
    )


# =========================================================
# COMBINE PRODUCTS
# =========================================================

continuous = pd.concat(
    result,
    ignore_index=True
)


# =========================================================
# FILL DEMAND / ORDER COUNT / SALES
# =========================================================

print("\nFilling missing activity days...")

continuous["demand"] = (
    continuous["demand"]
    .fillna(0)
)

continuous["order_count"] = (
    continuous["order_count"]
    .fillna(0)
)

continuous["sales"] = (
    continuous["sales"]
    .fillna(0)
)


# =========================================================
# FILL PRODUCT PRICE
# =========================================================

continuous["avg_product_price"] = (
    continuous
    .groupby("Product Card Id")[
        "avg_product_price"
    ]
    .transform(
        lambda x: x.ffill().bfill()
    )
)


# =========================================================
# FILL DISCOUNT
# =========================================================

continuous["avg_discount"] = (
    continuous["avg_discount"]
    .fillna(0)
)


# =========================================================
# SORT
# =========================================================

continuous = continuous.sort_values(
    [
        "Product Card Id",
        "date"
    ]
).reset_index(drop=True)


# =========================================================
# CHECK RESULTS
# =========================================================

print("\n" + "=" * 70)
print("CONTINUOUS DATASET INFORMATION")
print("=" * 70)

print(
    f"Rows    : {len(continuous):,}"
)

print(
    f"Columns : {len(continuous.columns)}"
)

print(
    f"Products: {continuous['Product Card Id'].nunique()}"
)

print(
    f"Start   : {continuous['date'].min()}"
)

print(
    f"End     : {continuous['date'].max()}"
)


# =========================================================
# ZERO-DEMAND STATISTICS
# =========================================================

zero_demand = (
    continuous["demand"] == 0
).sum()

print(
    f"\nZero-demand product-days: {zero_demand:,}"
)

print(
    "Non-zero product-days:",
    len(continuous) - zero_demand
)


# =========================================================
# SAVE
# =========================================================

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

continuous.to_csv(
    OUTPUT_PATH,
    index=False
)


# =========================================================
# SAMPLE
# =========================================================

print("\nSample records:")

print(
    continuous.head(15).to_string(
        index=False
    )
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("CONTINUOUS DEMAND DATASET CREATED")
print("=" * 70)

print(
    f"Saved to: {OUTPUT_PATH}"
)

print("=" * 70)
import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/risk_dataset_v3.csv"
)

OUTPUT_DIR = Path(
    "data/processed/dataco/risk_split"
)

TRAIN_END = "2017-06-30"
VALIDATION_END = "2017-09-30"
TEST_END = "2018-01-31"


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CHRONOLOGICAL RISK DATASET SPLIT")
print("=" * 70)

print("\nLoading risk dataset...")

df = pd.read_csv(
    INPUT_PATH
)

df["order_date"] = pd.to_datetime(
    df["order_date"],
    errors="coerce"
)

df = df.dropna(
    subset=["order_date"]
)

df = df.sort_values(
    "order_date"
).reset_index(drop=True)

print(
    f"Total rows: {len(df):,}"
)

print(
    f"Date range: {df['order_date'].min()} "
    f"to {df['order_date'].max()}"
)


# =========================================================
# CREATE SPLITS
# =========================================================

train = df[
    df["order_date"] <= TRAIN_END
].copy()

validation = df[
    (df["order_date"] > TRAIN_END)
    &
    (df["order_date"] <= VALIDATION_END)
].copy()

test = df[
    (df["order_date"] > VALIDATION_END)
    &
    (df["order_date"] <= TEST_END)
].copy()


# =========================================================
# INFORMATION
# =========================================================

print("\n" + "=" * 70)
print("SPLIT INFORMATION")
print("=" * 70)

print("\nTRAINING SET")

print(
    f"Rows: {len(train):,}"
)

print(
    f"Dates: {train['order_date'].min()} "
    f"to {train['order_date'].max()}"
)

print("\nVALIDATION SET")

print(
    f"Rows: {len(validation):,}"
)

print(
    f"Dates: {validation['order_date'].min()} "
    f"to {validation['order_date'].max()}"
)

print("\nTEST SET")

print(
    f"Rows: {len(test):,}"
)

print(
    f"Dates: {test['order_date'].min()} "
    f"to {test['order_date'].max()}"
)


# =========================================================
# TARGET DISTRIBUTION
# =========================================================

print("\n" + "=" * 70)
print("TARGET DISTRIBUTION")
print("=" * 70)

for name, dataset in [
    ("TRAIN", train),
    ("VALIDATION", validation),
    ("TEST", test)
]:

    print(f"\n{name}")

    print(
        dataset["Late_delivery_risk"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print(
        (
            dataset["Late_delivery_risk"]
            .value_counts(normalize=True)
            .sort_index()
            * 100
        )
        .round(2)
        .to_string()
    )


# =========================================================
# CHECK DATE ORDER
# =========================================================

print("\n" + "=" * 70)
print("CHECKING DATE ORDER")
print("=" * 70)

train_max = train["order_date"].max()
validation_min = validation["order_date"].min()
validation_max = validation["order_date"].max()
test_min = test["order_date"].min()

print(
    "Training ends before validation:",
    train_max < validation_min
)

print(
    "Validation ends before test:",
    validation_max < test_min
)


# =========================================================
# CREATE OUTPUT DIRECTORY
# =========================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# =========================================================
# SAVE DATASETS
# =========================================================

train.to_csv(
    OUTPUT_DIR / "train.csv",
    index=False
)

validation.to_csv(
    OUTPUT_DIR / "validation.csv",
    index=False
)

test.to_csv(
    OUTPUT_DIR / "test.csv",
    index=False
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("RISK DATASET SPLIT COMPLETED")
print("=" * 70)

print(
    "Training saved to  :",
    OUTPUT_DIR / "train.csv"
)

print(
    "Validation saved to:",
    OUTPUT_DIR / "validation.csv"
)

print(
    "Test saved to      :",
    OUTPUT_DIR / "test.csv"
)

print("=" * 70)
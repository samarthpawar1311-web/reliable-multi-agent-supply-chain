import pandas as pd
from pathlib import Path


# =========================================================
# CONFIGURATION
# =========================================================

INPUT_PATH = Path(
    "data/processed/dataco/demand_features.csv"
)

OUTPUT_DIR = Path(
    "data/processed/dataco/demand_split"
)


TRAIN_END = "2017-06-30"

VALIDATION_END = "2017-09-30"

TEST_END = "2018-01-31"


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 70)
print("CHRONOLOGICAL DEMAND DATASET SPLIT")
print("=" * 70)

print("\nLoading feature dataset...")

df = pd.read_csv(
    INPUT_PATH
)

df["date"] = pd.to_datetime(
    df["date"]
)

df = df.sort_values(
    "date"
).reset_index(drop=True)

print(
    f"Total rows: {len(df):,}"
)

print(
    f"Date range: {df['date'].min()} "
    f"to {df['date'].max()}"
)


# =========================================================
# CREATE SPLITS
# =========================================================

train = df[
    df["date"] <= TRAIN_END
].copy()

validation = df[
    (df["date"] > TRAIN_END)
    &
    (df["date"] <= VALIDATION_END)
].copy()

test = df[
    (df["date"] > VALIDATION_END)
    &
    (df["date"] <= TEST_END)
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
    f"Dates: {train['date'].min()} "
    f"to {train['date'].max()}"
)

print("\nVALIDATION SET")

print(
    f"Rows: {len(validation):,}"
)

print(
    f"Dates: {validation['date'].min()} "
    f"to {validation['date'].max()}"
)

print("\nTEST SET")

print(
    f"Rows: {len(test):,}"
)

print(
    f"Dates: {test['date'].min()} "
    f"to {test['date'].max()}"
)


# =========================================================
# CHECK FOR OVERLAP
# =========================================================

print("\n" + "=" * 70)
print("CHECKING DATE OVERLAP")
print("=" * 70)

train_max = train["date"].max()
validation_min = validation["date"].min()
validation_max = validation["date"].max()
test_min = test["date"].min()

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
# SAVE SPLITS
# =========================================================

train_path = OUTPUT_DIR / "train.csv"
validation_path = OUTPUT_DIR / "validation.csv"
test_path = OUTPUT_DIR / "test.csv"

train.to_csv(
    train_path,
    index=False
)

validation.to_csv(
    validation_path,
    index=False
)

test.to_csv(
    test_path,
    index=False
)


# =========================================================
# COMPLETE
# =========================================================

print("\n" + "=" * 70)
print("DATASET SPLIT COMPLETED")
print("=" * 70)

print(
    f"Training saved to  : {train_path}"
)

print(
    f"Validation saved to: {validation_path}"
)

print(
    f"Test saved to      : {test_path}"
)

print("=" * 70)
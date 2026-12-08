import pandas as pd

from risk_agent import RiskAgent


print("=" * 70)
print("TESTING RISK AGENT WITH REAL DATACO ORDER")
print("=" * 70)


# =========================================================
# 1. LOAD DATACO DATASET
# =========================================================

dataset_path = (
    "data/processed/dataco/dataco_clean.csv"
)

df = pd.read_csv(
    dataset_path,
    encoding="latin1"
)

print()
print("DataCo dataset loaded.")
print("Total orders:", len(df))


# =========================================================
# 2. SELECT ONE REAL ORDER
# =========================================================

order = df.iloc[0].to_dict()

print()
print("Selected DataCo order:")
print("Order ID:", order["Order Id"])
print("Product:", order["Product Name"])
print("Quantity:", order["Order Item Quantity"])
print("Shipping Mode:", order["Shipping Mode"])
print(
    "Actual Late Delivery Risk:",
    order["Late_delivery_risk"]
)


# =========================================================
# 3. CREATE RISK AGENT
# =========================================================

print()
print("Creating Risk Agent...")

agent = RiskAgent()


# =========================================================
# 4. PREDICT RISK
# =========================================================

print()
print("Predicting delivery risk...")

result = agent.predict_risk(
    order
)


# =========================================================
# 5. DISPLAY RESULT
# =========================================================

print()
print("=" * 70)
print("RISK PREDICTION RESULT")
print("=" * 70)

print(
    "Order ID:",
    order["Order Id"]
)

print(
    "Product:",
    order["Product Name"]
)

print(
    "Risk Probability:",
    round(
        result["risk_probability"],
        4
    )
)

print(
    "Risk Prediction:",
    result["risk_prediction"]
)

print(
    "Risk Level:",
    result["risk_level"]
)

print(
    "Recommendation:",
    result["recommendation"]
)

print(
    "Actual DataCo Risk:",
    order["Late_delivery_risk"]
)

print("=" * 70)
import sys
from pathlib import Path
import joblib
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

class DemandAgent:
    """
    Demand Forecasting Agent for the Reliable Multi-Agent Supply Chain system.
    
    Uses the trained HistGradientBoosting demand model and DataCo historical
    demand features to produce realistic, model-driven demand projections.
    """

    def __init__(self):
        print("Initializing Demand Forecasting Agent...")
        self.model_dir = PROJECT_ROOT / "models" / "demand"
        self.data_dir = PROJECT_ROOT / "data" / "processed" / "dataco"

        # Load trained demand model
        model_path = self.model_dir / "hist_gradient_boosting_demand.joblib"
        if not model_path.exists():
            model_path = self.model_dir / "random_forest_demand.joblib"
        
        self.model = joblib.load(model_path)
        self.model_name = "HistGradientBoostingRegressor" if "hist" in str(model_path).lower() else "RandomForestRegressor"

        # Load reference feature dataset
        features_path = self.data_dir / "demand_features.csv"
        if features_path.exists():
            self.df_features = pd.read_csv(features_path)
            # Pre-group by product name (lowercase) for fast lookup
            self.df_features["pname_lower"] = self.df_features["Product Name"].astype(str).str.strip().str.lower()
        else:
            self.df_features = pd.DataFrame()

        print(f"Demand Forecasting Agent initialized successfully with model: {self.model_name}.")

    def forecast_demand(self, product_id: int, product_name: str = None, category: str = None) -> dict:
        """
        Produce a demand forecast for a specified product using the trained ML model.
        """
        pname_str = str(product_name or "").strip().lower()

        matched_row = None
        if not self.df_features.empty and pname_str:
            matches = self.df_features[self.df_features["pname_lower"] == pname_str]
            if not matches.empty:
                matched_row = matches.iloc[-1:].copy()
            elif category and "Category Name" in self.df_features.columns:
                cat_matches = self.df_features[self.df_features["Category Name"].astype(str).str.strip().str.lower() == str(category).strip().lower()]
                if not cat_matches.empty:
                    matched_row = cat_matches.iloc[-1:].copy()

        if matched_row is None or matched_row.empty:
            # Fallback to the latest general row in the dataset
            if not self.df_features.empty:
                matched_row = self.df_features.iloc[-1:].copy()
            else:
                # Synthetic fallback template matching training features
                matched_row = pd.DataFrame([{
                    "Product Card Id": int(product_id),
                    "lag_1": 15.0,
                    "lag_7": 14.0,
                    "lag_14": 16.0,
                    "lag_28": 15.0,
                    "rolling_mean_7": 15.0,
                    "rolling_mean_14": 15.2,
                    "rolling_mean_28": 14.8,
                    "day_of_week": 2,
                    "day_of_month": 15,
                    "week_of_year": 30,
                    "month": 7,
                    "quarter": 3,
                    "year": 2017,
                    "is_weekend": 0
                }])

        try:
            pred_daily = float(self.model.predict(matched_row)[0])
            pred_daily = max(1.0, round(pred_daily, 2))
        except Exception as e:
            print(f"Demand model prediction fallback due to: {e}")
            pred_daily = 12.5

        # Weekly and monthly extrapolations
        pred_weekly = round(pred_daily * 7, 1)
        pred_monthly = round(pred_daily * 30, 1)

        # Volatility check based on rolling std or rolling gap
        rolling_7 = float(matched_row.get("rolling_mean_7", pred_daily).iloc[0] if isinstance(matched_row.get("rolling_mean_7"), pd.Series) else pred_daily)
        rolling_28 = float(matched_row.get("rolling_mean_28", pred_daily).iloc[0] if isinstance(matched_row.get("rolling_mean_28"), pd.Series) else pred_daily)
        gap = abs(rolling_7 - rolling_28) / max(1.0, rolling_28)

        if gap < 0.15:
            volatility = "LOW"
            advice = "Stable customer demand pattern. Safety stock standard level recommended."
        elif gap < 0.35:
            volatility = "MEDIUM"
            advice = "Moderate demand fluctuation observed. Ensure adequate buffer stock."
        else:
            volatility = "HIGH"
            advice = "High demand volatility detected. Expedited supplier fulfillment advised."

        return {
            "product_id": product_id,
            "product_name": product_name or "Product",
            "predicted_daily_demand": pred_daily,
            "predicted_weekly_demand": pred_weekly,
            "predicted_monthly_demand": pred_monthly,
            "demand_volatility": volatility,
            "model_name": self.model_name,
            "recommendation": advice
        }

if __name__ == "__main__":
    agent = DemandAgent()
    res = agent.forecast_demand(1, "Industrial Sensor", "Electronics")
    print("Sample Forecast:", res)

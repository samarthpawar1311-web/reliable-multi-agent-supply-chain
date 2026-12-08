import pandas as pd
from pathlib import Path
import joblib


class RiskAgent:
    """
    Risk Agent for the Reliable Multi-Agent Supply Chain system.

    The agent uses the same feature construction and
    preprocessing logic used during risk-model training.
    """

    def __init__(self):

        # =================================================
        # PROJECT PATH
        # =================================================

        project_root = Path(
            __file__
        ).resolve().parent.parent

        model_dir = (
            project_root
            / "models"
            / "risk"
        )

        # =================================================
        # LOAD MODEL
        # =================================================

        self.model = joblib.load(
            model_dir
            / "hist_gradient_boosting_risk_model.joblib"
        )

        # =================================================
        # LOAD IMPUTER
        # =================================================

        self.imputer = joblib.load(
            model_dir
            / "risk_imputer.joblib"
        )

        # =================================================
        # LOAD FREQUENCY MAPS
        # =================================================

        self.frequency_maps = joblib.load(
            model_dir
            / "risk_frequency_maps.joblib"
        )

        # =================================================
        # EXACT TRAINING FEATURES
        # =================================================

        self.feature_columns = [
            "Type",
            "Days for shipment (scheduled)",
            "Category Id",
            "Category Name",
            "Customer City",
            "Customer Country",
            "Customer Segment",
            "Customer State",
            "Department Id",
            "Department Name",
            "Latitude",
            "Longitude",
            "Market",
            "Order City",
            "Order Country",
            "Order Item Cardprod Id",
            "Order Item Discount",
            "Order Item Discount Rate",
            "Order Item Product Price",
            "Order Item Profit Ratio",
            "Order Item Quantity",
            "Sales",
            "Order Region",
            "Order State",
            "Product Card Id",
            "Product Category Id",
            "Product Name",
            "Product Price",
            "Product Status",
            "Shipping Mode",
            "order_year",
            "order_month",
            "order_day_of_week",
            "order_week_of_year"
        ]

        # =================================================
        # CATEGORICAL FEATURES
        # =================================================

        self.categorical_features = [
            "Type",
            "Category Name",
            "Customer City",
            "Customer Country",
            "Customer Segment",
            "Customer State",
            "Department Name",
            "Market",
            "Order City",
            "Order Country",
            "Order Region",
            "Order State",
            "Product Name",
            "Shipping Mode"
        ]

        self.target_column = "Late_delivery_risk"

        self.date_column = "order_date"

        print(
            "Risk Agent initialized successfully."
        )

    # =====================================================
    # CREATE DATE FEATURES
    # =====================================================

    def create_date_features(self, df):

        result = df.copy()

        if "order_date" in result.columns:

            result["order_date"] = pd.to_datetime(
                result["order_date"],
                errors="coerce"
            )

            result["order_year"] = (
                result["order_date"].dt.year
            )

            result["order_month"] = (
                result["order_date"].dt.month
            )

            result["order_day_of_week"] = (
                result["order_date"].dt.dayofweek
            )

            result["order_week_of_year"] = (
                result["order_date"].dt.isocalendar().week
                .astype(float)
            )

        else:

            # If the incoming order doesn't contain a date,
            # use missing values. The imputer will handle them.

            result["order_year"] = None
            result["order_month"] = None
            result["order_day_of_week"] = None
            result["order_week_of_year"] = None

        return result

    # =====================================================
    # FREQUENCY ENCODING
    # =====================================================

    def frequency_encode(self, df):

        result = df.copy()

        for column in self.categorical_features:

            if column not in result.columns:
                continue

            values = (
                result[column]
                .astype("string")
                .fillna("MISSING")
            )

            frequency_map = (
                self.frequency_maps.get(
                    column,
                    {}
                )
            )

            result[column] = (
                values
                .map(frequency_map)
                .fillna(0.0)
                .astype(float)
            )

        return result

    # =====================================================
    # PREPARE INPUT
    # =====================================================

    def prepare_input(self, order_data):

        # -------------------------------------------------
        # Convert incoming dictionary to DataFrame
        # -------------------------------------------------

        df = pd.DataFrame(
            [order_data]
        )

        # -------------------------------------------------
        # Create date features
        # -------------------------------------------------

        df = self.create_date_features(
            df
        )

        # -------------------------------------------------
        # Remove target
        # -------------------------------------------------

        df = df.drop(
            columns=[
                self.target_column
            ],
            errors="ignore"
        )

        # -------------------------------------------------
        # Keep ONLY features used during training
        # -------------------------------------------------

        for column in self.feature_columns:

            if column not in df.columns:
                df[column] = None

        df = df[
            self.feature_columns
        ]

        # -------------------------------------------------
        # Frequency encode categorical features
        # -------------------------------------------------

        df = self.frequency_encode(
            df
        )

        # -------------------------------------------------
        # Convert everything to numeric
        # -------------------------------------------------

        df = df.apply(
            pd.to_numeric,
            errors="coerce"
        )

        # -------------------------------------------------
        # Imputation
        # -------------------------------------------------

        X = self.imputer.transform(
            df
        )

        return X

    # =====================================================
    # PREDICT RISK
    # =====================================================

    def predict_risk(self, order_data):

        X = self.prepare_input(
            order_data
        )

        # -------------------------------------------------
        # Probability
        # -------------------------------------------------

        probability = (
            self.model
            .predict_proba(X)[0][1]
        )

        # -------------------------------------------------
        # Binary prediction
        # -------------------------------------------------

        prediction = int(
            probability >= 0.5
        )

        # -------------------------------------------------
        # Risk level
        # -------------------------------------------------

        if probability < 0.30:

            risk_level = "LOW"

        elif probability < 0.60:

            risk_level = "MEDIUM"

        else:

            risk_level = "HIGH"

        # -------------------------------------------------
        # Recommendation
        # -------------------------------------------------

        if risk_level == "LOW":

            recommendation = (
                "Normal supply-chain processing "
                "can be considered."
            )

        elif risk_level == "MEDIUM":

            recommendation = (
                "Monitor delivery conditions and "
                "consider additional safeguards."
            )

        else:

            recommendation = (
                "Consider risk-aware negotiation, "
                "additional delivery buffer, or "
                "an alternative supplier."
            )

        return {
            "risk_probability": float(
                probability
            ),
            "risk_prediction": prediction,
            "risk_level": risk_level,
            "recommendation": recommendation
        }


# =========================================================
# BASIC TEST
# =========================================================

if __name__ == "__main__":

    print("=" * 70)
    print("TESTING RISK AGENT")
    print("=" * 70)

    try:

        agent = RiskAgent()

        print()
        print(
            "Risk Agent created successfully."
        )

        print()
        print(
            "Loaded model: HistGradientBoosting"
        )

        print()
        print(
            "Loaded frequency mappings:",
            len(agent.frequency_maps)
        )

        print()
        print(
            "Training feature count:",
            len(agent.feature_columns)
        )

        print()
        print(
            "Risk Agent is ready for "
            "order-risk prediction."
        )

    except Exception as e:

        print()
        print(
            "Risk Agent initialization failed."
        )

        print(
            "Error:",
            str(e)
        )

    print("=" * 70)
import sys
from pathlib import Path

import pandas as pd


# =========================================================
# PROJECT PATH
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from agents.risk_agent import RiskAgent
from agents.supplier_agent import SupplierAgent


class DecisionAgent:
    """
    Decision Agent for the Reliable Multi-Agent Supply Chain.

    Responsibilities:
    1. Receive an order.
    2. Obtain delivery-risk prediction from Risk Agent.
    3. Obtain supplier assessments from Supplier Agent.
    4. Combine delivery risk and supplier risk.
    5. Determine whether the order can proceed.
    6. Determine whether negotiation is required.

    Negotiation itself will be handled by the
    Negotiation Agent in the next stage.
    """

    # =====================================================
    # INITIALIZATION
    # =====================================================

    def __init__(self):

        print("Initializing Decision Agent...")

        self.risk_agent = RiskAgent()

        self.supplier_agent = SupplierAgent()

        print("Decision Agent initialized successfully.")

    # =====================================================
    # GET SUPPLIER ASSESSMENTS
    # =====================================================

    def evaluate_suppliers(
        self,
        order_quantity,
        required_delivery_days
    ):
        """
        Get assessments for all active suppliers.

        Uses the existing Supplier Agent method:

        evaluate_suppliers_for_order(
            order_quantity,
            required_delivery_days
        )
        """

        return (
            self.supplier_agent
            .evaluate_suppliers_for_order(
                order_quantity=order_quantity,
                required_delivery_days=(
                    required_delivery_days
                )
            )
        )

    # =====================================================
    # MAKE FINAL DECISION
    # =====================================================

    def make_decision(
        self,
        order_data,
        order_quantity,
        required_delivery_days
    ):
        """
        Combine Risk Agent and Supplier Agent results.
        """

        # =================================================
        # STEP 1
        # DELIVERY RISK
        # =================================================

        print("\nRunning Risk Agent...")

        risk_result = (
            self.risk_agent.predict_risk(
                order_data
            )
        )

        delivery_probability = float(
            risk_result["risk_probability"]
        )

        delivery_risk_level = (
            risk_result["risk_level"]
        )

        # =================================================
        # STEP 2
        # SUPPLIER ASSESSMENT
        # =================================================

        print("Running Supplier Agent...")

        supplier_results = (
            self.evaluate_suppliers(
                order_quantity=order_quantity,
                required_delivery_days=(
                    required_delivery_days
                )
            )
        )

        # =================================================
        # STEP 3
        # FIND FEASIBLE SUPPLIERS
        # =================================================

        feasible_suppliers = [
            supplier
            for supplier in supplier_results
            if supplier.get("feasible") is True
        ]

        # =================================================
        # NO FEASIBLE SUPPLIER
        # =================================================

        if not feasible_suppliers:

            return {
                "decision":
                    "NEGOTIATION_REQUIRED",

                "delivery_risk_probability":
                    delivery_probability,

                "delivery_risk_level":
                    delivery_risk_level,

                "selected_supplier":
                    None,

                "supplier_risk":
                    None,

                "combined_risk":
                    None,

                "supplier_assessments":
                    supplier_results,

                "requires_negotiation":
                    True,

                "reason":
                    (
                        "No evaluated supplier can "
                        "currently satisfy the requested "
                        "quantity and delivery requirement."
                    )
            }

        # =================================================
        # STEP 4
        # FIND LOWEST SUPPLIER RISK
        # =================================================

        selected_supplier = min(
            feasible_suppliers,
            key=lambda supplier: float(
                supplier.get(
                    "supplier_risk_score",
                    1.0
                )
            )
        )

        supplier_risk = float(
            selected_supplier.get(
                "supplier_risk_score",
                1.0
            )
        )

        # =================================================
        # STEP 5
        # COMBINED RISK
        # =================================================

        combined_risk = (
            (0.60 * delivery_probability)
            +
            (0.40 * supplier_risk)
        )

        # =================================================
        # STEP 6
        # DECISION
        # =================================================

        if combined_risk >= 0.60:

            decision = (
                "NEGOTIATION_REQUIRED"
            )

            requires_negotiation = True

            reason = (
                "The combined delivery and supplier "
                "risk is high. Risk-aware negotiation "
                "should be initiated before confirming "
                "the order."
            )

        elif combined_risk >= 0.40:

            decision = (
                "MONITOR_AND_NEGOTIATE"
            )

            requires_negotiation = True

            reason = (
                "The order is feasible, but the "
                "combined delivery and supplier risk "
                "is moderate. Additional monitoring "
                "or negotiation is recommended."
            )

        else:

            decision = "PROCEED"

            requires_negotiation = False

            reason = (
                "The order is feasible and the "
                "combined delivery and supplier risk "
                "is within the configured operating "
                "threshold."
            )

        # =================================================
        # STEP 7
        # RETURN RESULT
        # =================================================

        return {

            "decision":
                decision,

            "delivery_risk_probability":
                delivery_probability,

            "delivery_risk_level":
                delivery_risk_level,

            "selected_supplier":
                selected_supplier,

            "supplier_risk":
                supplier_risk,

            "combined_risk":
                float(combined_risk),

            "supplier_assessments":
                supplier_results,

            "top_recommended_suppliers":
                self.supplier_agent.recommend_top_suppliers_for_order(
                    order_quantity=order_quantity,
                    required_delivery_days=required_delivery_days,
                    top_n=3,
                    assessments=supplier_results,
                ),

            "requires_negotiation":
                requires_negotiation,

            "reason":
                reason
        }


# =========================================================
# TEST DECISION AGENT
# =========================================================

if __name__ == "__main__":

    print("=" * 70)
    print("TESTING DECISION AGENT")
    print("=" * 70)

    try:

        # -------------------------------------------------
        # Create agent
        # -------------------------------------------------

        agent = DecisionAgent()

        # -------------------------------------------------
        # Load real DataCo data
        # -------------------------------------------------

        data_path = (
            PROJECT_ROOT
            / "data"
            / "raw"
            / "dataco"
            / "DataCoSupplyChainDataset.csv"
        )

        print("\nLoading DataCo dataset...")

        df = pd.read_csv(
            data_path,
            encoding="latin1"
        )

        print(
            f"Total DataCo rows: {len(df):,}"
        )

        # -------------------------------------------------
        # Select a real order
        # -------------------------------------------------

        order_row = df.iloc[0]

        order = order_row.to_dict()

        # The target must never be supplied
        # to the Risk Agent during prediction.

        order.pop(
            "Late_delivery_risk",
            None
        )

        # -------------------------------------------------
        # Test order information
        # -------------------------------------------------

        order_quantity = 500

        required_delivery_days = 7

        print("\n" + "-" * 70)
        print("TEST ORDER")
        print("-" * 70)

        print(
            "DataCo Order ID:",
            order_row.get(
                "Order Id",
                "N/A"
            )
        )

        print(
            "Product:",
            order_row.get(
                "Product Name",
                "N/A"
            )
        )

        print(
            "Order quantity:",
            order_quantity
        )

        print(
            "Required delivery:",
            required_delivery_days,
            "days"
        )

        # -------------------------------------------------
        # Run Decision Agent
        # -------------------------------------------------

        print("\nRunning Decision Agent...")

        result = agent.make_decision(
            order_data=order,
            order_quantity=order_quantity,
            required_delivery_days=(
                required_delivery_days
            )
        )

        # =================================================
        # DISPLAY FINAL RESULT
        # =================================================

        print("\n")
        print("=" * 70)
        print("DECISION RESULT")
        print("=" * 70)

        print(
            "Delivery risk probability:",
            f"{result['delivery_risk_probability']:.4f}"
        )

        print(
            "Delivery risk level:",
            result["delivery_risk_level"]
        )

        print(
            "Decision:",
            result["decision"]
        )

        print(
            "Requires negotiation:",
            result["requires_negotiation"]
        )

        # -------------------------------------------------
        # Selected supplier
        # -------------------------------------------------

        if result["selected_supplier"]:

            supplier = (
                result["selected_supplier"]
            )

            print("\nSelected Supplier")
            print("-" * 70)

            print(
                "Supplier ID:",
                supplier.get(
                    "supplier_id"
                )
            )

            print(
                "Supplier:",
                supplier.get(
                    "supplier_name"
                )
            )

            print(
                "Location:",
                supplier.get(
                    "location"
                )
            )

            print(
                "Supplier risk:",
                f"{result['supplier_risk']:.4f}"
            )

            print(
                "Combined risk:",
                f"{result['combined_risk']:.4f}"
            )

        # -------------------------------------------------
        # Show all suppliers
        # -------------------------------------------------

        print("\nSupplier Assessments")
        print("-" * 70)

        for supplier in result[
            "supplier_assessments"
        ]:

            print(
                f"Supplier {supplier.get('supplier_id')} "
                f"| "
                f"{supplier.get('supplier_name')} "
                f"| Risk: "
                f"{supplier.get('supplier_risk_score')} "
                f"| Feasible: "
                f"{supplier.get('feasible')}"
            )

        # -------------------------------------------------
        # Reason
        # -------------------------------------------------

        print("\nDecision Reason")
        print("-" * 70)

        print(
            result["reason"]
        )

        print("\n")
        print("=" * 70)
        print("DECISION AGENT TEST COMPLETED")
        print("=" * 70)

    except Exception as error:

        print("\n")
        print("=" * 70)
        print("DECISION AGENT TEST FAILED")
        print("=" * 70)

        print(
            "Error:",
            error
        )

        print("\nCheck:")
        print("1. MySQL is running.")
        print("2. Risk Agent is working.")
        print("3. Supplier Agent is working.")
        print("4. DataCo dataset exists.")
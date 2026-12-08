import sys
from pathlib import Path

import pandas as pd


# =========================================================
# PROJECT ROOT
# =========================================================

PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parent
    .parent
)

# Allow imports from project root
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(
        0,
        str(PROJECT_ROOT)
    )


# =========================================================
# IMPORT AGENTS
# =========================================================

from agents.decision_agent import DecisionAgent
from agents.negotiation_agent import NegotiationAgent
from agents.demand_agent import DemandAgent
from agents.inventory_agent import InventoryAgent


class SupplyChainOrchestrator:
    """
    Main coordinator for the Reliable Multi-Agent
    Supply Chain system.

    Workflow:

        Incoming Order
              |
              v
        Decision Agent  <--->  Demand Agent & Inventory Agent
          /       \
         /         \
      PROCEED    NEGOTIATE
        |            |
        |            v
        |      Negotiation Agent
        |            |
        +------------+
              |
              v
        Final Decision
    """

    def __init__(self):
        print("Initializing Supply Chain Orchestrator...")

        # -------------------------------------------------
        # Initialize all 7 agents
        # -------------------------------------------------
        self.decision_agent = DecisionAgent()
        self.negotiation_agent = NegotiationAgent()
        self.risk_agent = self.decision_agent.risk_agent
        self.supplier_agent = self.decision_agent.supplier_agent
        self.demand_agent = DemandAgent()
        self.inventory_agent = InventoryAgent()

        print("Supply Chain Orchestrator initialized successfully with all 7 agents.")

    # =====================================================
    # LOAD DATACO DATASET
    # =====================================================

    def load_dataco(self):

        data_path = (
            PROJECT_ROOT
            / "data"
            / "raw"
            / "dataco"
            / "DataCoSupplyChainDataset.csv"
        )

        if not data_path.exists():
            data_path = (
                PROJECT_ROOT
                / "data"
                / "processed"
                / "dataco"
                / "dataco_vercel_sample.csv"
            )

        if not data_path.exists():

            raise FileNotFoundError(
                f"DataCo dataset not found:\n{data_path}"
            )

        print()
        print("Loading DataCo dataset...")

        df = pd.read_csv(
            data_path,
            encoding="latin1"
        )

        print(
            f"DataCo rows loaded: {len(df):,}"
        )

        return df

    # =====================================================
    # FIND REQUIRED COLUMN
    # =====================================================

    def find_column(
        self,
        df,
        possible_names
    ):
        """
        Find the first matching column from a list
        of possible DataCo column names.
        """

        for name in possible_names:

            if name in df.columns:

                return name

        raise KeyError(
            "None of the expected columns were found: "
            + str(possible_names)
        )

    # =====================================================
    # PREPARE ORDER DATA
    # =====================================================

    def prepare_order(
        self,
        row
    ):
        """
        Convert one DataCo row into the format expected
        by the Risk Agent.
        """

        order_data = (
            row.to_dict()
        )

        return order_data

    # =====================================================
    # GET ORDER QUANTITY
    # =====================================================

    def get_order_quantity(
        self,
        row
    ):

        quantity_column = (
            self.find_column(
                row.to_frame().T,
                [
                    "Order Item Quantity",
                    "Quantity",
                    "order_quantity"
                ]
            )
        )

        quantity = (
            pd.to_numeric(
                row[quantity_column],
                errors="coerce"
            )
        )

        if pd.isna(quantity):

            raise ValueError(
                "Order quantity is missing."
            )

        return int(quantity)

    # =====================================================
    # GET REQUIRED DELIVERY DAYS
    # =====================================================

    def get_required_delivery_days(
        self,
        row
    ):

        # -------------------------------------------------
        # Prefer scheduled shipping days when available
        # -------------------------------------------------

        possible_columns = [
            "Days for shipment (scheduled)",
            "Days for shipping (scheduled)",
            "scheduled_shipping_days"
        ]

        for column in possible_columns:

            if column in row.index:

                value = pd.to_numeric(
                    row[column],
                    errors="coerce"
                )

                if not pd.isna(value):

                    return int(value)

        # -------------------------------------------------
        # Fallback
        # -------------------------------------------------

        return 7

    # =====================================================
    # GET PRODUCT ID
    # =====================================================

    def get_product_id(
        self,
        row
    ):

        # -------------------------------------------------
        # If an internal product ID already exists
        # -------------------------------------------------

        possible_columns = [
            "product_id",
            "Product ID"
        ]

        for column in possible_columns:

            if column in row.index:

                value = pd.to_numeric(
                    row[column],
                    errors="coerce"
                )

                if not pd.isna(value):

                    return int(value)

        # -------------------------------------------------
        # Otherwise use MySQL product mapping
        # -------------------------------------------------

        product_name_column = (
            self.find_column(
                row.to_frame().T,
                [
                    "Product Name"
                ]
            )
        )

        product_name = str(
            row[product_name_column]
        ).strip()

        connection = (
            self.negotiation_agent.connect()
        )

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            product_id
        FROM products
        WHERE product_name = %s
        LIMIT 1
        """

        cursor.execute(
            query,
            (product_name,)
        )

        product = cursor.fetchone()

        cursor.close()
        connection.close()

        if product is None:

            raise ValueError(
                f"Product not found in MySQL: "
                f"{product_name}"
            )

        return int(
            product["product_id"]
        )

    # =====================================================
    # CALCULATE MAXIMUM PRICE
    # =====================================================

    def calculate_maximum_price(
        self,
        product_id,
        quantity
    ):
        """
        Load product unit cost from MySQL and create
        the maximum acceptable negotiation price.

        The negotiation agent expects a per-unit price.
        """

        connection = (
            self.negotiation_agent.connect()
        )

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            unit_cost
        FROM products
        WHERE product_id = %s
        """

        cursor.execute(
            query,
            (product_id,)
        )

        product = cursor.fetchone()

        cursor.close()
        connection.close()

        if product is None:

            raise ValueError(
                f"Product {product_id} not found."
            )

        unit_cost = float(
            product["unit_cost"]
        )

        # -------------------------------------------------
        # Maximum acceptable price
        #
        # 10% negotiation margin above unit cost
        # -------------------------------------------------

        maximum_price = (
            unit_cost * 1.10
        )

        return float(
            maximum_price
        )

    # =====================================================
    # RUN COMPLETE WORKFLOW
    # =====================================================

    def process_order(
        self,
        order_data,
        order_quantity,
        required_delivery_days,
        product_id
    ):

        print()
        print("=" * 70)
        print("MULTI-AGENT SUPPLY CHAIN WORKFLOW")
        print("=" * 70)

        print()
        print("Order quantity:", order_quantity)

        print(
            "Required delivery:",
            required_delivery_days,
            "days"
        )

        print(
            "Product ID:",
            product_id
        )

        # =================================================
        # STEP 1
        # DECISION AGENT
        # =================================================

        print()
        print("=" * 70)
        print("STEP 1: DECISION AGENT")
        print("=" * 70)

        decision_result = (
            self.decision_agent.make_decision(
                order_data=order_data,
                order_quantity=order_quantity,
                required_delivery_days=(
                    required_delivery_days
                )
            )
        )

        print()
        print(
            "Decision:",
            decision_result["decision"]
        )

        print(
            "Delivery risk:",
            f"{decision_result['delivery_risk_probability']:.4f}"
        )

        print(
            "Delivery risk level:",
            decision_result["delivery_risk_level"]
        )

        print(
            "Combined risk:",
            f"{decision_result['combined_risk']:.4f}"
            if decision_result["combined_risk"] is not None
            else "N/A"
        )

        # =================================================
        # STEP 2
        # SELECT SUPPLIER FOR PROCEED / NEGOTIATION
        # =================================================
        
        selected_supplier = (
            decision_result[
                "selected_supplier"
            ]
        )
        
        # -------------------------------------------------
        # If Decision Agent already selected a feasible
        # supplier, use that supplier.
        # -------------------------------------------------
        
        if selected_supplier is not None:
        
            print()
            print(
                "Selected supplier:",
                selected_supplier["supplier_name"]
            )
        
            print(
                "Supplier ID:",
                selected_supplier["supplier_id"]
            )
        
            print(
                "Supplier risk:",
                f"{decision_result['supplier_risk']:.4f}"
            )
        
        # -------------------------------------------------
        # If no supplier is feasible, but negotiation is
        # required, select the lowest-risk supplier as the
        # negotiation candidate.
        # -------------------------------------------------
        
        elif decision_result["requires_negotiation"]:
        
            supplier_assessments = (
                decision_result[
                    "supplier_assessments"
                ]
            )
        
            if not supplier_assessments:
            
                print()
                print(
                    "No supplier assessments available."
                )
        
                return {
                    "status": "FAILED",
                    "decision": decision_result,
                    "negotiation": None
                }
        
            selected_supplier = min(
                supplier_assessments,
                key=lambda supplier: float(
                    supplier.get(
                        "supplier_risk_score",
                        1.0
                    )
                )
            )
        
            print()
            print(
                "No supplier currently satisfies "
                "all order constraints."
            )
        
            print(
                "Selecting lowest-risk supplier "
                "as negotiation candidate:"
            )
        
            print(
                "Negotiation candidate:",
                selected_supplier["supplier_name"]
            )
        
            print(
                "Supplier ID:",
                selected_supplier["supplier_id"]
            )
        
            print(
                "Supplier risk:",
                f"{float(selected_supplier['supplier_risk_score']):.4f}"
            )
        
        # -------------------------------------------------
        # No supplier and no negotiation requirement
        # -------------------------------------------------
        
        else:
        
            print()
            print(
                "No supplier is available for this order."
            )
        
            return {
                "status": "FAILED",
                "decision": decision_result,
                "negotiation": None
            }
        
        
        supplier_id = int(
            selected_supplier[
                "supplier_id"
            ]
        )
        
        supplier_name = (
            selected_supplier[
                "supplier_name"
            ]
        )
        
        # =================================================
        # STEP 3
        # PROCEED WITHOUT NEGOTIATION
        # =================================================

        if not decision_result[
            "requires_negotiation"
        ]:

            print()
            print("=" * 70)
            print("NO NEGOTIATION REQUIRED")
            print("=" * 70)

            print(
                decision_result["reason"]
            )

            return {
                "status": "PROCEEDED",

                "decision": decision_result,

                "negotiation": None
            }

        # =================================================
        # STEP 4
        # NEGOTIATION
        # =================================================

        print()
        print("=" * 70)
        print("STEP 2: NEGOTIATION AGENT")
        print("=" * 70)

        maximum_price = (
            self.calculate_maximum_price(
                product_id,
                order_quantity
            )
        )

        print()
        print(
            f"Maximum acceptable price: "
            f"{maximum_price:.2f}"
        )

        negotiation_result = (
            self.negotiation_agent.negotiate(
                product_id=product_id,
                supplier_id=supplier_id,
                quantity=order_quantity,
                maximum_price=maximum_price,
                maximum_delivery_days=(
                    required_delivery_days
                )
            )
        )

        # =================================================
        # STEP 5
        # FINAL SYSTEM RESULT
        # =================================================

        print()
        print("=" * 70)
        print("FINAL MULTI-AGENT RESULT")
        print("=" * 70)

        print()
        print(
            "Initial decision:",
            decision_result["decision"]
        )

        print(
            "Negotiation status:",
            negotiation_result["status"]
        )

        if negotiation_result[
            "status"
        ] == "ACCEPTED":

            print(
                "Final supplier:",
                negotiation_result[
                    "supplier_id"
                ]
            )

            print(
                "Final quantity:",
                negotiation_result[
                    "quantity"
                ]
            )

            print(
                "Final price:",
                f"{float(negotiation_result['final_price']):.2f}"
            )

            print(
                "Final delivery:",
                negotiation_result[
                    "delivery_days"
                ],
                "days"
            )

            print(
                "Decision ID:",
                negotiation_result[
                    "decision_id"
                ]
            )

            final_status = (
                "NEGOTIATION_ACCEPTED"
            )

        else:

            print(
                "Negotiation was not accepted."
            )

            final_status = (
                "NEGOTIATION_REJECTED"
            )

        return {
            "status": final_status,

            "decision": decision_result,

            "negotiation":
                negotiation_result
        }

    # =====================================================
    # PROCESS REAL DATACO ORDER
    # =====================================================

    def process_dataco_order(
        self,
        row_index=0
    ):

        df = self.load_dataco()

        if (
            row_index < 0
            or row_index >= len(df)
        ):

            raise IndexError(
                f"row_index must be between "
                f"0 and {len(df) - 1}"
            )

        row = (
            df.iloc[row_index]
        )

        # -------------------------------------------------
        # Prepare order
        # -------------------------------------------------

        order_data = (
            self.prepare_order(
                row
            )
        )

        order_quantity = (
            self.get_order_quantity(
                row
            )
        )

        required_delivery_days = (
            self.get_required_delivery_days(
                row
            )
        )

        product_id = (
            self.get_product_id(
                row
            )
        )

        # -------------------------------------------------
        # Display test order
        # -------------------------------------------------

        print()
        print("=" * 70)
        print("REAL DATACO ORDER")
        print("=" * 70)

        if "Order Id" in row.index:

            print(
                "DataCo Order ID:",
                row["Order Id"]
            )

        elif "Order ID" in row.index:

            print(
                "DataCo Order ID:",
                row["Order ID"]
            )

        if "Product Name" in row.index:

            print(
                "Product:",
                row["Product Name"]
            )

        print(
            "MySQL Product ID:",
            product_id
        )

        print(
            "Quantity:",
            order_quantity
        )

        print(
            "Required delivery:",
            required_delivery_days,
            "days"
        )

        # -------------------------------------------------
        # Run workflow
        # -------------------------------------------------

        return self.process_order(
            order_data=order_data,
            order_quantity=order_quantity,
            required_delivery_days=(
                required_delivery_days
            ),
            product_id=product_id
        )
        # =====================================================
    # TEST NEGOTIATION WORKFLOW
    # =====================================================

    def test_negotiation_workflow(self):

        print()
        print("=" * 70)
        print("TESTING FULL NEGOTIATION WORKFLOW")
        print("=" * 70)

        # -------------------------------------------------
        # Load real DataCo data
        # -------------------------------------------------

        df = self.load_dataco()

        # Use the same real order that was already tested
        test_order_id = 77202

        order_column = self.find_column(
            df,
            [
                "Order Id",
                "Order_Id",
                "Order ID"
            ]
        )

        order_rows = df[
            df[order_column] == test_order_id
        ]

        if order_rows.empty:

            raise ValueError(
                f"DataCo order {test_order_id} not found."
            )

        order_row = order_rows.iloc[0]
        order_data = order_row.to_dict()

        # -------------------------------------------------
        # Get product ID
        # -------------------------------------------------

        product_id = self.get_product_id(
            order_row
        )

        if product_id is None:

            raise ValueError(
                "Could not map DataCo product to MySQL product."
            )

        # -------------------------------------------------
        # Get quantity from real order
        # -------------------------------------------------

        order_quantity = self.get_order_quantity(
            order_row
        )

        # -------------------------------------------------
        # Deliberately tight delivery requirement
        #
        # This is only for testing the negotiation branch.
        # -------------------------------------------------

        required_delivery_days = 6

        print()
        print("=" * 70)
        print("NEGOTIATION TEST ORDER")
        print("=" * 70)

        print(
            "DataCo Order ID:",
            test_order_id
        )

        print(
            "Product:",
            order_data.get(
                "Product Name",
                "Unknown"
            )
        )

        print(
            "MySQL Product ID:",
            product_id
        )

        print(
            "Quantity:",
            order_quantity
        )

        print(
            "Required delivery:",
            required_delivery_days,
            "day"
        )

        # -------------------------------------------------
        # Run complete workflow
        # -------------------------------------------------

        result = self.process_order(
            order_data=order_data,
            order_quantity=order_quantity,
            required_delivery_days=required_delivery_days,
            product_id=product_id
        )

        # -------------------------------------------------
        # Display final result
        # -------------------------------------------------

        print()
        print("=" * 70)
        print("NEGOTIATION WORKFLOW TEST RESULT")
        print("=" * 70)

        print(
            "Final system status:",
            result["status"]
        )

        if result.get("negotiation") is not None:

            negotiation = result["negotiation"]

            print(
                "Negotiation status:",
                negotiation["status"]
            )

            print(
                "Negotiation ID:",
                negotiation["negotiation_id"]
            )

            if negotiation["status"] == "ACCEPTED":

                print(
                    "Final supplier:",
                    negotiation["supplier_id"]
                )

                print(
                    "Final quantity:",
                    negotiation["quantity"]
                )

                print(
                    "Final price:",
                    f"{float(negotiation['final_price']):.2f}"
                )

                print(
                    "Final delivery:",
                    negotiation["delivery_days"],
                    "days"
                )

                print(
                    "Decision ID:",
                    negotiation["decision_id"]
                )

        print()
        print("=" * 70)
        print("NEGOTIATION WORKFLOW TEST COMPLETED")
        print("=" * 70)


# =========================================================
# TEST ORCHESTRATOR
# =========================================================

# =========================================================
# TEST ORCHESTRATOR
# =========================================================

if __name__ == "__main__":

    print("=" * 70)
    print("TESTING SUPPLY CHAIN ORCHESTRATOR")
    print("=" * 70)

    try:

        orchestrator = SupplyChainOrchestrator()

        # -------------------------------------------------
        # TEST 1: REAL DATACO ORDER
        # -------------------------------------------------

        result = orchestrator.process_dataco_order(
            row_index=0
        )

        print()
        print("=" * 70)
        print("ORCHESTRATOR TEST COMPLETED")
        print("=" * 70)

        print()
        print(
            "Final system status:",
            result["status"]
        )

        # -------------------------------------------------
        # TEST 2: NEGOTIATION BRANCH
        # -------------------------------------------------

        print()
        print("=" * 70)
        print("RUNNING NEGOTIATION BRANCH TEST")
        print("=" * 70)

        orchestrator.test_negotiation_workflow()

    except Exception as error:

        print()
        print("=" * 70)
        print("ORCHESTRATOR TEST FAILED")
        print("=" * 70)

        print(
            "Error:",
            error
        )

        raise
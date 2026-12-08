import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import get_db_connection

class InventoryAgent:
    """
    Inventory Agent for the Reliable Multi-Agent Supply Chain system.
    
    Responsibilities:
    1. Inspect real-time stock levels, reservations, and safety stocks.
    2. Assess order feasibility against on-hand inventory.
    3. Calculate stockout risks and reorder requirements.
    4. Manage inventory reservations upon finalized negotiations.
    """

    def __init__(self):
        print("Initializing Inventory Agent...")
        print("Inventory Agent initialized successfully.")

    def get_product_inventory(self, product_id: int) -> dict:
        """Fetch stock and safety levels for a specific product."""
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute("""
                SELECT 
                    p.product_id,
                    p.product_name,
                    p.category,
                    p.unit_cost,
                    p.safety_stock,
                    COALESCE(i.current_quantity, i.quantity, 0) AS current_quantity,
                    COALESCE(i.reserved_quantity, 0) AS reserved_quantity
                FROM products p
                LEFT JOIN inventory i ON i.product_id = p.product_id
                WHERE p.product_id = %s
            """, (product_id,))
            row = cur.fetchone()
            if not row:
                return {
                    "product_id": product_id,
                    "current_quantity": 0,
                    "reserved_quantity": 0,
                    "available_quantity": 0,
                    "safety_stock": 0,
                    "status": "UNKNOWN"
                }

            current_qty = int(row["current_quantity"] or 0)
            reserved_qty = int(row["reserved_quantity"] or 0)
            available_qty = max(0, current_qty - reserved_qty)
            safety = int(row["safety_stock"] or 0)

            if available_qty > safety * 1.5:
                stock_status = "HEALTHY"
            elif available_qty >= safety:
                stock_status = "ADEQUATE"
            elif available_qty > 0:
                stock_status = "LOW_STOCK"
            else:
                stock_status = "OUT_OF_STOCK"

            return {
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "category": row["category"],
                "unit_cost": float(row["unit_cost"]),
                "current_quantity": current_qty,
                "reserved_quantity": reserved_qty,
                "available_quantity": available_qty,
                "safety_stock": safety,
                "status": stock_status
            }
        finally:
            cur.close()
            conn.close()

    def evaluate_inventory_for_order(self, product_id: int, order_quantity: int) -> dict:
        """
        Evaluate if an order can be satisfied from stock or requires external procurement.
        """
        inv = self.get_product_inventory(product_id)
        avail = inv["available_quantity"]
        safety = inv["safety_stock"]
        requested = int(order_quantity)

        can_fulfill = (avail >= requested)
        remaining_after_order = avail - requested

        if remaining_after_order >= safety:
            stockout_risk = "LOW"
            reason = "Sufficient on-hand stock available above safety threshold."
        elif remaining_after_order >= 0:
            stockout_risk = "MEDIUM"
            reason = "Order can be fulfilled but drops inventory below safety stock. Procurement recommended."
        else:
            stockout_risk = "HIGH"
            reason = f"Inventory shortfall of {requested - avail} units. Supplier procurement required."

        recommended_reorder = max(0, requested + safety - avail)

        return {
            **inv,
            "order_quantity": requested,
            "can_fulfill_from_stock": can_fulfill,
            "shortfall": max(0, requested - avail),
            "stockout_risk": stockout_risk,
            "recommended_reorder_quantity": recommended_reorder,
            "analysis_reason": reason
        }

    def reserve_inventory(self, product_id: int, quantity: int) -> bool:
        """Reserve stock once an order is confirmed."""
        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE inventory 
                SET reserved_quantity = reserved_quantity + %s
                WHERE product_id = %s
            """, (quantity, product_id))
            conn.commit()
            return True
        except Exception as e:
            print(f"Error reserving inventory for product {product_id}: {e}")
            return False
        finally:
            cur.close()
            conn.close()

if __name__ == "__main__":
    agent = InventoryAgent()
    check = agent.evaluate_inventory_for_order(1, 100)
    print("Sample Inventory Check:", check)

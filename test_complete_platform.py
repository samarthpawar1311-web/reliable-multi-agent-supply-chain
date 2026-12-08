import sys
import os
from pathlib import Path

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.main import app
from backend.config import get_db_connection

client = TestClient(app)

def run_tests():
    print("=" * 70)
    print("COMPREHENSIVE END-TO-END MULTI-AGENT SUPPLY CHAIN TEST SUITE")
    print("=" * 70)

    # 1. Health check
    print("\n[TEST 1] Checking API Health...")
    r = client.get("/api/health")
    assert r.status_code == 200, f"Health check failed: {r.text}"
    health_data = r.json()
    assert health_data["status"] == "healthy"
    assert health_data["database"] == "connected"
    print("  -> Health OK:", health_data)

    # 2. Authentication: Invalid login
    print("\n[TEST 2] Testing Invalid Credentials...")
    r = client.post("/api/auth/login", json={"email": "fake@demo.local", "password": "wrong"})
    assert r.status_code == 401, f"Expected 401 on invalid login, got {r.status_code}"
    print("  -> Rejected unauthorized login properly.")

    # 3. Authentication: Customer Login
    print("\n[TEST 3] Customer Login...")
    r = client.post("/api/auth/login", json={"email": "customer@demo.local", "password": "Customer@123"})
    assert r.status_code == 200, f"Customer login failed: {r.text}"
    cust_auth = r.json()
    cust_token = cust_auth["token"]
    cust_headers = {"Authorization": f"Bearer {cust_token}"}
    print("  -> Customer logged in:", cust_auth["user"]["name"])

    # 4. Authentication: Supplier 1 Login
    print("\n[TEST 4] Supplier Alpha Login...")
    r = client.post("/api/auth/login", json={"email": "supplier1@demo.local", "password": "Supplier@123"})
    assert r.status_code == 200, f"Supplier login failed: {r.text}"
    sup_auth = r.json()
    sup_token = sup_auth["token"]
    sup_headers = {"Authorization": f"Bearer {sup_token}"}
    print("  -> Supplier logged in:", sup_auth["user"]["name"], f"(Supplier ID: {sup_auth['user']['supplier_id']})")

    # 5. Authentication: Admin Login
    print("\n[TEST 5] Admin Login...")
    r = client.post("/api/auth/login", json={"email": "admin@demo.local", "password": "Admin@123"})
    assert r.status_code == 200, f"Admin login failed: {r.text}"
    admin_auth = r.json()
    admin_token = admin_auth["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    print("  -> Admin logged in:", admin_auth["user"]["name"])

    # 6. Retrieve Products & Inventory
    print("\n[TEST 6] Product Catalog & Stock Inspection...")
    r = client.get("/api/products", headers=cust_headers)
    assert r.status_code == 200
    products = r.json()
    assert len(products) > 0
    prod = products[0]
    prod_id = prod["product_id"]
    print(f"  -> Found {len(products)} products. Selected Product #{prod_id}: {prod['product_name']} (Unit Cost: ₹{prod['unit_cost']})")

    # 7. Retrieve Suppliers
    print("\n[TEST 7] Active Supplier Verification...")
    r = client.get("/api/suppliers", headers=cust_headers)
    assert r.status_code == 200
    suppliers = r.json()
    assert len(suppliers) >= 4
    print(f"  -> Found {len(suppliers)} active suppliers.")

    # 8. Order AI Risk & Feasibility Analysis
    print("\n[TEST 8] Triggering Multi-Agent AI Analysis...")
    analysis_payload = {
        "product_id": prod_id,
        "quantity": 100,
        "required_delivery_days": 6
    }
    r = client.post("/api/orders/analyze", json=analysis_payload, headers=cust_headers)
    assert r.status_code == 200, f"Analysis failed: {r.text}"
    analysis = r.json()
    print("  -> Decision Agent:", analysis["decision"])
    print(f"  -> Delivery Risk: {analysis['delivery_risk_probability']:.4f} ({analysis['delivery_risk_level']})")
    print(f"  -> Combined Risk: {analysis['combined_risk']:.4f}")
    print(f"  -> Selected Supplier: {analysis['selected_supplier']['supplier_name']}")
    print(f"  -> Demand Forecast: {analysis['demand_forecast']['predicted_daily_demand']} units/day")
    print(f"  -> Inventory Check: Can fulfill? {analysis['inventory_status']['can_fulfill_from_stock']}")

    # 9. Create Procurement Request (Initial Customer Offer)
    print("\n[TEST 9] Creating Procurement Request & Opening Offer...")
    req_payload = {
        "product_id": prod_id,
        "quantity": 100,
        "required_delivery_days": 6,
        "supplier_id": 1,
        "initial_offer_price": 1200.00
    }
    r = client.post("/api/procurement-requests", json=req_payload, headers=cust_headers)
    assert r.status_code == 200, f"Failed to create request: {r.text}"
    req_res = r.json()
    request_id = req_res["request_id"]
    print(f"  -> Procurement Request #{request_id} created with initial offer ₹1200.00 / 6 days.")

    # 10. Supplier Views Request & Receives AI Guidance
    print("\n[TEST 10] Supplier Alpha Views Incoming Request & AI Advisor...")
    r = client.get(f"/api/requests/{request_id}", headers=sup_headers)
    assert r.status_code == 200
    detail = r.json()
    assert detail["is_my_turn"] is True, "Expected to be Supplier's turn"
    assert len(detail["offers"]) == 1
    ai_guidance = detail["ai_guidance"]
    print("  -> Customer opening offer detected:", detail["latest_offer"]["unit_price"], "by", detail["latest_offer"]["sender_role"])
    print("  -> AI Guidance for Supplier:", ai_guidance["recommended_action"], "— Suggested counter:", f"₹{ai_guidance['recommended_counter_price']}")

    # 11. Supplier Submits Counter-Offer
    print("\n[TEST 11] Supplier Submits Counter-Offer (₹1275 / 6 days)...")
    counter_payload = {
        "action": "COUNTER",
        "unit_price": 1275.00,
        "delivery_days": 6,
        "quantity": 100
    }
    r = client.post(f"/api/requests/{request_id}/offer", json=counter_payload, headers=sup_headers)
    assert r.status_code == 200, f"Supplier counter failed: {r.text}"
    counter_res = r.json()
    print("  -> Supplier counter-offer saved:", counter_res)

    # 12. Turn Enforcement: Supplier cannot counter again immediately
    print("\n[TEST 12] Turn Enforcement: Supplier cannot submit twice consecutively...")
    r = client.post(f"/api/requests/{request_id}/offer", json=counter_payload, headers=sup_headers)
    assert r.status_code == 400, "Expected turn validation error"
    print("  -> Correctly blocked consecutive counter submission.")

    # 13. Customer Views Counter-Offer
    print("\n[TEST 13] Customer Views Supplier Counter-Offer...")
    r = client.get(f"/api/requests/{request_id}", headers=cust_headers)
    assert r.status_code == 200
    detail = r.json()
    assert detail["is_my_turn"] is True, "Expected to be Customer's turn now"
    assert len(detail["offers"]) == 2
    assert float(detail["latest_offer"]["unit_price"]) == 1275.00
    print("  -> Customer successfully received supplier counter of ₹1275.00.")

    # 14. Customer Submits Counter-Offer (₹1250 / 6 days)
    print("\n[TEST 14] Customer Counters Again (₹1250 / 6 days)...")
    cust_counter_payload = {
        "action": "COUNTER",
        "unit_price": 1250.00,
        "delivery_days": 6,
        "quantity": 100
    }
    r = client.post(f"/api/requests/{request_id}/offer", json=cust_counter_payload, headers=cust_headers)
    assert r.status_code == 200, f"Customer counter failed: {r.text}"
    print("  -> Customer counter submitted:", r.json())

    # 15. Supplier Accepts Customer Counter-Offer
    print("\n[TEST 15] Supplier Accepts Customer Offer (Agreement Reached!)...")
    accept_payload = {"action": "ACCEPT"}
    r = client.post(f"/api/requests/{request_id}/offer", json=accept_payload, headers=sup_headers)
    assert r.status_code == 200, f"Supplier accept failed: {r.text}"
    accept_res = r.json()
    assert accept_res["status"] == "ACCEPTED"
    order_id = accept_res["order_id"]
    print(f"  -> Agreement reached! Generated Order #{order_id} at ₹1250.00.")

    # 16. Verify Database Persistence in MySQL
    print("\n[TEST 16] Verifying MySQL Database State...")
    db = get_db_connection()
    cur = db.cursor(dictionary=True)
    try:
        # Check orders table
        cur.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
        order_row = cur.fetchone()
        assert order_row is not None, "Order not found in MySQL orders table"
        assert order_row["status"] == "CONFIRMED"
        print(f"  -> Verified orders table: Order #{order_row['order_id']} is CONFIRMED with ₹{order_row['unit_price']}.")

        # Check decisions table
        cur.execute("SELECT * FROM decisions WHERE product_id = %s ORDER BY decision_id DESC LIMIT 1", (prod_id,))
        dec_row = cur.fetchone()
        assert dec_row is not None, "Decision not found in MySQL decisions table"
        print(f"  -> Verified decisions table: Decision #{dec_row['decision_id']} recorded.")

        # Check offers and negotiation messages
        cur.execute("SELECT COUNT(*) AS n FROM offers WHERE request_id = %s", (request_id,))
        offers_count = cur.fetchone()["n"]
        assert offers_count == 4, f"Expected 4 offers (1 open + 1 sup counter + 1 cust counter + 1 accept), got {offers_count}"

        cur.execute("SELECT COUNT(*) AS n FROM negotiation_messages WHERE message_type = 'ACCEPT'")
        msg_count = cur.fetchone()["n"]
        assert msg_count > 0, "Accept message not recorded in negotiation_messages"
        print(f"  -> Verified {offers_count} offers and negotiation messages in MySQL.")
    finally:
        cur.close()
        db.close()

    # 17. Verify Orders API for Customer and Supplier
    print("\n[TEST 17] Testing Orders API for Customer and Supplier...")
    r = client.get("/api/orders", headers=cust_headers)
    assert r.status_code == 200
    cust_orders = r.json()
    assert any(o["order_id"] == order_id for o in cust_orders), "Order not visible in customer orders"

    r = client.get("/api/orders", headers=sup_headers)
    assert r.status_code == 200
    sup_orders = r.json()
    assert any(o["order_id"] == order_id for o in sup_orders), "Order not visible in supplier orders"
    print("  -> Confirmed order is visible to both Customer and Supplier.")

    # 18. Test Rejection Workflow
    print("\n[TEST 18] Testing Rejection Flow...")
    # Customer creates a second request
    r = client.post("/api/procurement-requests", json=req_payload, headers=cust_headers)
    assert r.status_code == 200
    req2_id = r.json()["request_id"]
    
    # Supplier rejects with a reason
    reject_payload = {
        "action": "REJECT",
        "reason": "Production line at maximum capacity for the requested date."
    }
    r = client.post(f"/api/requests/{req2_id}/offer", json=reject_payload, headers=sup_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "REJECTED"

    # Verify status in DB
    r = client.get(f"/api/requests/{req2_id}", headers=cust_headers)
    assert r.json()["request"]["status"] == "REJECTED"
    print(f"  -> Request #{req2_id} successfully rejected with reason stored.")

    # 19. Test Admin Dashboard API
    print("\n[TEST 19] Testing Admin Dashboard Telemetry...")
    r = client.get("/api/admin/dashboard", headers=admin_headers)
    assert r.status_code == 200
    adm_data = r.json()
    assert adm_data["completed_negotiations"] >= 1
    assert adm_data["rejected_negotiations"] >= 1
    assert adm_data["active_orders"] >= 1
    print(f"  -> Admin Dashboard: {adm_data['completed_negotiations']} accepted, {adm_data['rejected_negotiations']} rejected, {adm_data['active_orders']} confirmed orders.")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED SUCCESSFULLY! 100% FUNCTIONAL.")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()

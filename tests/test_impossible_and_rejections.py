import sys
from pathlib import Path

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.main import app
from backend.config import get_db_connection

client = TestClient(app)

def test_impossible_constraints_and_rejection():
    print("=" * 70)
    print("TESTING IMPOSSIBLE CONSTRAINTS & REJECTION WORKFLOWS")
    print("=" * 70)

    # 1. Login Customer & Supplier Alpha
    cust_res = client.post("/api/auth/login", json={"email": "customer@demo.local", "password": "Customer@123"}).json()
    cust_headers = {"Authorization": f"Bearer {cust_res['token']}"}

    sup_res = client.post("/api/auth/login", json={"email": "supplier1@demo.local", "password": "Supplier@123"}).json()
    sup_headers = {"Authorization": f"Bearer {sup_res['token']}"}

    # 2. Test impossible delivery days (1 day) in AI analysis
    print("\n[TEST A] Analyzing order with impossible delivery time (1 day)...")
    res = client.post("/api/orders/analyze", json={
        "product_id": 1,
        "quantity": 100,
        "required_delivery_days": 1
    }, headers=cust_headers)
    assert res.status_code == 200
    data = res.json()
    print("  -> Decision Agent:", data["decision"])
    print("  -> Negotiation required:", data["negotiation_required"])
    print("  -> Reason:", data["message"])
    assert data["negotiation_required"] is True
    # Verify no supplier was feasible for 1-day delivery
    unfeasible = all(s.get("feasible") is False for s in data["supplier_assessments"])
    print("  -> All suppliers marked unfeasible for 1-day delivery:", unfeasible)
    assert unfeasible is True

    # 3. Test Invalid Offer Validation (Zero or Negative Values)
    print("\n[TEST B] Customer submits invalid counter with 0 delivery days...")
    # Create valid initial request first
    req = client.post("/api/procurement-requests", json={
        "product_id": 1,
        "quantity": 50,
        "required_delivery_days": 5,
        "supplier_id": 1,
        "initial_offer_price": 1200.0
    }, headers=cust_headers).json()
    req_id = req["request_id"]

    # Supplier attempts counter with 0 delivery days
    bad_counter = client.post(f"/api/requests/{req_id}/offer", json={
        "action": "COUNTER",
        "unit_price": 1250.0,
        "delivery_days": 0,
        "quantity": 50
    }, headers=sup_headers)
    assert bad_counter.status_code in (400, 422)
    print("  -> Blocked 0 delivery days counter (HTTP", bad_counter.status_code, "):", bad_counter.json())

    # Supplier attempts counter with negative price
    bad_price = client.post(f"/api/requests/{req_id}/offer", json={
        "action": "COUNTER",
        "unit_price": -50.0,
        "delivery_days": 5,
        "quantity": 50
    }, headers=sup_headers)
    assert bad_price.status_code in (400, 422)
    print("  -> Blocked negative price counter (HTTP", bad_price.status_code, "):", bad_price.json())

    # 4. Supplier rejects because delivery requirement is impossible
    print("\n[TEST C] Supplier formally rejects negotiation due to impossible delivery timeline...")
    rej_res = client.post(f"/api/requests/{req_id}/offer", json={
        "action": "REJECT",
        "reason": "Requested delivery lead time of 5 days is impossible under current line load. Minimum achievable is 8 days."
    }, headers=sup_headers)
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"
    print("  -> Supplier rejection registered successfully:", rej_res.json()["message"])

    # 5. Customer checks rejection status and reason
    req_status = client.get(f"/api/requests/{req_id}", headers=cust_headers).json()
    assert req_status["request"]["status"] == "REJECTED"
    assert any("impossible" in m.get("message_text", "").lower() for m in req_status.get("messages", []))
    print("  -> Customer view confirms REJECTED status with audit reason displayed.")

    # 6. Attempting further action on rejected negotiation is blocked
    blocked = client.post(f"/api/requests/{req_id}/offer", json={
        "action": "COUNTER",
        "unit_price": 1300.0,
        "delivery_days": 8,
        "quantity": 50
    }, headers=cust_headers)
    assert blocked.status_code == 400
    print("  -> Post-rejection actions properly blocked.")

    print("\n" + "=" * 70)
    print("IMPOSSIBLE CONSTRAINTS AND REJECTION TESTS ALL PASSED!")
    print("=" * 70)

if __name__ == "__main__":
    test_impossible_constraints_and_rejection()

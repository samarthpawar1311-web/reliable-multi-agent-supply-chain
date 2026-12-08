import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_new_features():
    print("Testing new backend endpoints...")
    auth = client.post("/api/auth/login", json={"email": "customer@demo.local", "password": "Customer@123"}).json()
    assert "token" in auth
    headers = {"Authorization": f"Bearer {auth['token']}"}

    # 1. Case studies
    cs = client.get("/api/case-studies", headers=headers).json()
    assert len(cs) == 6
    print(f"  [OK] Case Studies: {len(cs)} scenarios available.")

    # 2. Dataset categories
    cats = client.get("/api/dataset/categories", headers=headers).json()
    assert len(cats) > 0
    print(f"  [OK] Dataset Categories: {len(cats)} categories retrieved.")

    # 3. Dataset records
    recs = client.get("/api/dataset/records?limit=10", headers=headers).json()
    assert len(recs["records"]) == 10
    assert recs["total_records"] > 100000
    print(f"  [OK] Dataset Records: {len(recs['records'])} records fetched out of {recs['total_records']:,} total.")

    # 4. Search and category filter in dataset records
    filt_recs = client.get("/api/dataset/records?category=Electronics&limit=5", headers=headers).json()
    assert len(filt_recs["records"]) <= 5
    print(f"  [OK] Dataset Filtering: Electronics records retrieved ({filt_recs['total_records']:,} matching).")

    # 5. AI Supplier Recommendations for Customer Order
    rec_sups = client.get("/api/suppliers/recommendations?quantity=100&required_delivery_days=6", headers=headers).json()
    assert len(rec_sups["recommendations"]) >= 10
    top3 = [s["supplier_name"] for s in rec_sups["recommendations"][:3]]
    print(f"  [OK] Top AI Recommended Suppliers: {top3}")

    # 6. Advanced Filtered Analytics
    an = client.get("/api/analytics/filtered?category=ALL", headers=headers).json()
    assert an["kpis"]["total_orders"] > 100000
    assert len(an["shipping_modes"]) > 0
    assert len(an["top_categories"]) > 0
    print(f"  [OK] Advanced Analytics Studio: Analyzed {an['kpis']['total_orders']:,} orders across {len(an['top_categories'])} categories.")

    # 7. AI Customer Order Recommendations for Supplier
    sup_auth = client.post("/api/auth/login", json={"email": "supplier1@demo.local", "password": "Supplier@123"}).json()
    sup_headers = {"Authorization": f"Bearer {sup_auth['token']}"}
    sup_recs = client.get("/api/supplier/order-recommendations", headers=sup_headers).json()
    assert "opportunities" in sup_recs
    print(f"  [OK] AI Customer Order Recommendations for Supplier: {len(sup_recs['opportunities'])} opportunities evaluated.")

    print("\nALL NEW BACKEND CAPABILITIES VERIFIED SUCCESSFULLY!")

if __name__ == "__main__":
    test_new_features()

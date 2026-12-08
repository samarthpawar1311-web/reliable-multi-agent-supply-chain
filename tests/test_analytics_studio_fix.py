import sys, os
sys.path.insert(0, os.path.abspath("."))
from fastapi.testclient import TestClient
from backend.main import app

def test_analytics_and_dataset():
    client = TestClient(app)
    auth = client.post('/api/auth/login', json={'email':'admin@demo.local','password':'Admin@123'}).json()
    token = auth['token']
    headers = {'Authorization': f'Bearer {token}'}

    print("1. Testing /api/analytics/filtered with no filters...")
    res = client.get('/api/analytics/filtered', headers=headers).json()
    assert res['kpis']['total_orders'] == 180519
    assert res['kpis']['late_rate_pct'] == 54.8
    assert res['kpis']['avg_sales'] > 0
    assert res['kpis']['total_revenue'] > 0
    assert res['risk_distribution']['low'] > 0
    assert res['risk_distribution']['medium'] > 0
    assert res['risk_distribution']['high'] > 0
    assert len(res['shipping_mode_punctuality']) == 4
    assert len(res['category_performance']) == 8
    assert len(res['supplier_benchmark']) == 100
    assert res['negotiation_telemetry']['total_requests'] > 0
    print("   [PASS] Default unfiltered analytics verified.")

    print("2. Testing delivery_status filters...")
    for status in ["COMPLETE", "PENDING", "PROCESSING", "CLOSED", "Late delivery", "Shipping on time", "Advance shipping"]:
        r = client.get(f'/api/analytics/filtered?delivery_status={status}', headers=headers).json()
        orders = r['kpis']['total_orders']
        assert orders > 0, f"Expected > 0 orders for delivery_status={status}, got {orders}"
        print(f"   [PASS] delivery_status='{status}': {orders:,} orders found.")

    print("3. Testing category filters...")
    for cat in ["Cleats", "Men's Footwear", "Women's Apparel", "Camping & Hiking", "Electronics"]:
        r = client.get('/api/analytics/filtered', params={'category': cat}, headers=headers).json()
        orders = r['kpis']['total_orders']
        assert orders > 0, f"Expected > 0 orders for category={cat}, got {orders}"
        print(f"   [PASS] category='{cat}': {orders:,} orders found.")

    print("4. Testing shipping_mode filters...")
    for mode in ["Standard Class", "First Class", "Second Class", "Same Day"]:
        r = client.get(f'/api/analytics/filtered?shipping_mode={mode}', headers=headers).json()
        orders = r['kpis']['total_orders']
        assert orders > 0, f"Expected > 0 orders for shipping_mode={mode}, got {orders}"
        print(f"   [PASS] shipping_mode='{mode}': {orders:,} orders found.")

    print("5. Testing risk_level filters...")
    for risk in ["LOW", "MEDIUM", "HIGH"]:
        r = client.get(f'/api/analytics/filtered?risk_level={risk}', headers=headers).json()
        orders = r['kpis']['total_orders']
        assert orders > 0, f"Expected > 0 orders for risk_level={risk}, got {orders}"
        print(f"   [PASS] risk_level='{risk}': {orders:,} orders found.")

    print("6. Testing combined multi-filter...")
    comb = client.get('/api/analytics/filtered?category=Cleats&shipping_mode=Standard+Class&delivery_status=COMPLETE', headers=headers).json()
    comb_orders = comb['kpis']['total_orders']
    assert comb_orders > 0, f"Expected > 0 orders for multi-filter, got {comb_orders}"
    assert len(comb['shipping_mode_punctuality']) > 0
    assert len(comb['supplier_benchmark']) == 100
    print(f"   [PASS] Multi-filter (Cleats + Standard Class + COMPLETE): {comb_orders:,} orders found.")

    print("7. Testing /api/dataset/records with pagination & status filter...")
    ds_rec = client.get('/api/dataset/records?delivery_status=COMPLETE&page=2&page_size=12', headers=headers).json()
    assert ds_rec['total_records'] > 50000
    assert ds_rec['page'] == 2
    assert len(ds_rec['records']) == 12
    assert ds_rec['summary']['avg_sales'] > 0
    first = ds_rec['records'][0]
    assert 'days_for_shipping_scheduled' in first
    assert 'days_for_shipping_real' in first
    assert 'order_total' in first
    print(f"   [PASS] Dataset records pagination & fields verified (Total: {ds_rec['total_records']:,}).")

    print("\nALL ANALYTICS STUDIO & DATASET TESTS PASSED SUCCESSFULLY!")

if __name__ == '__main__':
    test_analytics_and_dataset()

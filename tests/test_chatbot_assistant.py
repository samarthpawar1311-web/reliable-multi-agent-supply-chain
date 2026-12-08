import json
import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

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


def test_chatbot_end_to_end():
    print("=" * 70)
    print("AI SUPPLY CHAIN ASSISTANT END-TO-END TEST SUITE")
    print("=" * 70)

    # 1. Security: unauthenticated requests blocked
    print("\n[TEST 1] Security & RBAC enforcement...")
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401
    assert client.post("/api/chat/clear", json={}).status_code == 401
    assert client.post(
        "/api/chat/confirm-deal",
        json={"product_id": 1, "quantity": 10, "required_delivery_days": 7},
    ).status_code == 401

    cust_auth = client.post(
        "/api/auth/login",
        json={"email": "customer@demo.local", "password": "Customer@123"},
    ).json()
    cust_headers = {"Authorization": f"Bearer {cust_auth['token']}"}

    sup_auth = client.post(
        "/api/auth/login",
        json={"email": "supplier1@demo.local", "password": "Supplier@123"},
    ).json()
    sup_headers = {"Authorization": f"Bearer {sup_auth['token']}"}

    admin_auth = client.post(
        "/api/auth/login",
        json={"email": "admin@demo.local", "password": "Admin@123"},
    ).json()
    admin_headers = {"Authorization": f"Bearer {admin_auth['token']}"}

    # Empty message validation
    assert client.post("/api/chat", json={"message": ""}, headers=cust_headers).status_code == 422
    print("  -> Auth & input validation verified.")

    session_id = "test-e2e-session-01"

    def ask(msg, headers=cust_headers, sid=session_id):
        r = client.post("/api/chat", json={"message": msg, "session_id": sid}, headers=headers)
        assert r.status_code == 200, f"Chat failed for '{msg}': {r.status_code} {r.text}"
        return r.json()

    # Query 1: Best supplier + follow-up context
    print("\n[TEST 2] Query 1: Find best supplier & follow-up comparison...")
    res1 = ask("Find the best supplier for 500 units of Industrial Sensor within 10 days.")
    assert "compare_suppliers" in res1["tools_used"]
    assert "| #1 |" in res1["reply"] or "| **#1** |" in res1["reply"]
    assert "Reliability" in res1["reply"]
    follow1 = ask("Why is the first one better?")
    assert "AI Fit" in follow1["reply"]
    print("  -> Top 3 supplier table & follow-up context passed.")

    # Query 2: Highest reliability
    print("\n[TEST 3] Query 2: Highest reliability supplier...")
    res2 = ask("Which supplier has the highest reliability?")
    assert "get_suppliers" in res2["tools_used"]
    assert "%" in res2["reply"]
    print("  -> Highest reliability passed.")

    # Query 3: High delivery risk suppliers
    print("\n[TEST 4] Query 3: High delivery risk suppliers...")
    res3 = ask("Show suppliers with high delivery risk.")
    assert "get_risk_predictions" in res3["tools_used"]
    assert "Risk" in res3["reply"]
    print("  -> High risk suppliers passed.")

    # Query 4: Inventory check + follow-up
    print("\n[TEST 5] Query 4: Inventory check & context-aware follow-up...")
    res4 = ask("Check inventory of Industrial Sensor")
    assert "get_inventory" in res4["tools_used"]
    assert "Industrial Sensor" in res4["reply"]
    follow4 = ask("Is it enough for 500 units?")
    assert "get_inventory" in follow4["tools_used"]
    assert "500" in follow4["reply"]
    print("  -> Inventory check & 500-unit follow-up passed.")

    # Query 5: Demand forecast (ML model)
    print("\n[TEST 6] Query 5: ML demand forecast...")
    res5 = ask("What is the predicted demand for Industrial Sensor?")
    assert "get_demand_forecast" in res5["tools_used"]
    assert "HistGradientBoosting" in res5["reply"] or "units/day" in res5["reply"]
    print("  -> Demand forecast passed.")

    # Query 6: Latest negotiation
    print("\n[TEST 7] Query 6: Latest negotiation...")
    res6 = ask("Show the latest negotiation.")
    assert "get_negotiation_status" in res6["tools_used"]
    print("  -> Latest negotiation passed.")

    # Query 7: Coordinator supplier selection explanation
    print("\n[TEST 8] Query 7: Coordinator decision explanation...")
    res7 = ask("Explain why the coordinator selected a supplier.")
    assert "get_agent_decisions" in res7["tools_used"]
    print("  -> Coordinator explanation passed.")

    # Query 8: Supplier failure mitigation
    print("\n[TEST 9] Query 8: Supplier failure & mitigation...")
    res8 = ask("What happens if a supplier fails to deliver?")
    assert "get_risk_predictions" in res8["tools_used"]
    assert "backup" in res8["reply"].lower() or "mitigation" in res8["reply"].lower()
    print("  -> Supplier failure mitigation passed.")

    # Query 9: Smart deal creation (missing info -> confirmation card -> DB execution)
    print("\n[TEST 10] Query 9: Smart deal creation & confirmation flow...")
    res9_missing = ask("Help me create a new deal.")
    assert res9_missing["pending_action"] is None
    assert "missing" in res9_missing["reply"].lower()

    res9_ready = ask("Create a new deal for 150 units of Industrial Sensor within 10 days.")
    pa = res9_ready["pending_action"]
    assert pa is not None and pa["type"] == "create_deal"
    assert pa["quantity"] == 150
    assert pa["required_delivery_days"] == 10

    # Supplier must NOT be allowed to confirm a customer deal
    sup_confirm = client.post(
        "/api/chat/confirm-deal",
        json={
            "product_id": pa["product_id"],
            "quantity": pa["quantity"],
            "required_delivery_days": pa["required_delivery_days"],
            "supplier_id": pa["supplier_id"],
            "initial_offer_price": pa["initial_offer_price"],
            "session_id": session_id,
        },
        headers=sup_headers,
    )
    assert sup_confirm.status_code == 403

    # Customer confirms deal -> persists in MySQL
    confirm_res = client.post(
        "/api/chat/confirm-deal",
        json={
            "product_id": pa["product_id"],
            "quantity": pa["quantity"],
            "required_delivery_days": pa["required_delivery_days"],
            "supplier_id": pa["supplier_id"],
            "initial_offer_price": pa["initial_offer_price"],
            "session_id": session_id,
        },
        headers=cust_headers,
    )
    assert confirm_res.status_code == 200, f"Confirm deal failed: {confirm_res.text}"
    created = confirm_res.json()
    req_id = created["request_id"]
    neg_id = created["negotiation_id"]

    # Verify in MySQL and clean up test deal so demo DB remains tidy
    db = get_db_connection()
    cur = db.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM procurement_requests WHERE request_id = %s", (req_id,))
        assert cur.fetchone()[0] == 1
        cur.execute("DELETE FROM offers WHERE request_id = %s", (req_id,))
        cur.execute("DELETE FROM negotiation_messages WHERE negotiation_id = %s", (neg_id,))
        cur.execute("DELETE FROM negotiations WHERE negotiation_id = %s", (neg_id,))
        cur.execute("DELETE FROM procurement_requests WHERE request_id = %s", (req_id,))
        db.commit()
    finally:
        cur.close()
        db.close()
    print("  -> Deal confirmation card, RBAC block, DB persistence, and cleanup passed.")

    # Query 10: Complete multi-agent workflow explanation
    print("\n[TEST 11] Query 10: Complete multi-agent architecture explanation...")
    res10 = ask("Explain the complete multi-agent supply chain workflow.")
    assert "get_project_architecture_info" in res10["tools_used"]
    assert "NegotiationAgent" in res10["reply"]
    print("  -> Architecture explanation passed.")

    # Admin role also works for chat queries
    print("\n[TEST 12] Admin role chat & clear session...")
    adm_res = ask("Explain why the coordinator selected a supplier.", headers=admin_headers, sid="adm-sess")
    assert "get_agent_decisions" in adm_res["tools_used"]
    clr = client.post("/api/chat/clear", json={"session_id": session_id}, headers=cust_headers)
    assert clr.status_code == 200 and clr.json()["cleared"] is True
    print("  -> Admin chat & clear session passed.")

    # External LLM Tool-Calling Loop + Failure Handling test (mocked httpx)
    print("\n[TEST 13] External LLM tool-calling loop & AI service failure handling...")
    tool_call_resp = MagicMock()
    tool_call_resp.status_code = 200
    tool_call_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "get_inventory",
                                "arguments": json.dumps({"product_query": "Industrial Sensor"}),
                            },
                        }
                    ],
                }
            }
        ]
    }
    final_llm_resp = MagicMock()
    final_llm_resp.status_code = 200
    final_llm_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "Industrial Sensor inventory was checked using the live database.",
                }
            }
        ]
    }
    err_llm_resp = MagicMock()
    err_llm_resp.status_code = 500
    err_llm_resp.text = "Upstream LLM error"

    with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key-placeholder", "LLM_PROVIDER": "openai"}):
        with patch("backend.chatbot_service.httpx.AsyncClient.post", new=AsyncMock(side_effect=[tool_call_resp, final_llm_resp])):
            llm_ok = client.post(
                "/api/chat",
                json={"message": "Check Industrial Sensor stock", "session_id": "llm-mock-1"},
                headers=cust_headers,
            )
            assert llm_ok.status_code == 200, llm_ok.text
            llm_data = llm_ok.json()
            assert llm_data["mode"] == "llm:openai"
            assert "get_inventory" in llm_data["tools_used"]

        with patch("backend.chatbot_service.httpx.AsyncClient.post", new=AsyncMock(return_value=err_llm_resp)):
            llm_fail = client.post(
                "/api/chat",
                json={"message": "Check Industrial Sensor stock", "session_id": "llm-mock-2"},
                headers=cust_headers,
            )
            assert llm_fail.status_code == 502
            assert "AI service returned HTTP 500" in llm_fail.json()["detail"]

    print("  -> External LLM tool-calling loop & error handling passed.")

    # Detailed domain-specific & risky deals tests
    print("\n[TEST 14] Detailed category/location/comparison/risky-deals queries...")
    gen_sup = ask("Find the best supplier", sid="det-1")
    mens_sup = ask("top suppliers for mens wears", sid="det-2")
    fit_sup = ask("best supplier for fitness product", sid="det-3")
    pune_sup = ask("Find the best supplier in Pune", sid="det-4")
    cmp_sup = ask("compare Supplier Alpha and Supplier Epsilon", sid="det-5")
    risky_deals = ask("show risky deals", sid="det-6")

    assert gen_sup["reply"] != mens_sup["reply"]
    assert mens_sup["reply"] != fit_sup["reply"]
    assert "Men's" in mens_sup["reply"]
    assert "Fitness" in fit_sup["reply"] or "Cardio" in fit_sup["reply"]
    assert "Pune" in pune_sup["reply"]
    assert "Supplier Alpha" in cmp_sup["reply"] and "Supplier Epsilon" in cmp_sup["reply"]
    assert "Risky" in risky_deals["reply"] and "get_risk_predictions" in risky_deals["tools_used"]
    print("  -> Detailed category, location, comparison & risky deals queries passed.")

    print("\n" + "=" * 70)
    print("ALL 14 AI CHATBOT ASSISTANT TESTS PASSED!")
    print("=" * 70)


if __name__ == "__main__":
    test_chatbot_end_to_end()

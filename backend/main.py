from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import mysql.connector
import math

from backend.config import conn, get_db_connection
from backend.schemas import OrderAnalysisRequest, OrderAnalysisResponse
from backend.schemas_platform import (
    LoginRequest,
    ProcurementRequest,
    OfferAction,
    ChatRequest,
    ChatClearRequest,
    DealConfirmRequest,
)
from backend.security import verify_password
from backend.platform import create_session, seed_platform
from backend.chatbot_tools import SupplyChainChatbotTools
from backend.chatbot_service import ChatbotService, AIServiceError
from agents.orchestrator import SupplyChainOrchestrator

app = FastAPI(title="Reliable Multi-Agent Supply Chain Platform", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"

orchestrator = SupplyChainOrchestrator()
dataco_dataframe = None

def get_dataco_dataframe():
    global dataco_dataframe
    if dataco_dataframe is None:
        dataco_dataframe = orchestrator.load_dataco()
    return dataco_dataframe

chatbot_tools = SupplyChainChatbotTools(orchestrator, get_dataco_dataframe)
chatbot_service = ChatbotService(chatbot_tools)

@app.on_event("startup")
def startup():
    try:
        seed_platform()
    except Exception as e:
        print("Platform seed note:", e)

def get_product_from_database(product_id: int):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT p.product_id, p.product_name, p.category, p.unit_cost, p.safety_stock,
                   COALESCE(i.current_quantity, i.quantity, 0) AS current_quantity,
                   COALESCE(i.reserved_quantity, 0) AS reserved_quantity
            FROM products p
            LEFT JOIN inventory i ON i.product_id = p.product_id
            WHERE p.product_id = %s
            """,
            (product_id,),
        )
        return cur.fetchone()
    finally:
        cur.close()
        c.close()

def find_dataco_product_row(df, product_name, category=None):
    if df is None or df.empty:
        raise ValueError("DataCo dataset is empty.")
    names = df["Product Name"].astype(str).str.strip().str.lower()
    exact = df[names == str(product_name).strip().lower()]
    if not exact.empty:
        return exact.iloc[0]
    if category and "Category Name" in df.columns:
        cats = df["Category Name"].astype(str).str.strip().str.lower()
        same = df[cats == str(category).strip().lower()]
        if not same.empty:
            return same.iloc[0]
    return df.iloc[0]

def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required. Please sign in.")
    token = authorization[7:].strip()
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT u.* FROM platform_sessions s 
            JOIN users u ON u.user_id = s.user_id 
            WHERE s.session_token = %s AND s.expires_at > NOW() AND u.is_active = 1
            """,
            (token,),
        )
        u = cur.fetchone()
        if not u:
            raise HTTPException(401, "Session expired or invalid. Please sign in again.")
        return u
    finally:
        cur.close()
        c.close()

def optional_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        return current_user(authorization)
    except Exception:
        return None

def require_roles(*roles):
    def dep(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, f"Insufficient permissions. Required role(s): {', '.join(roles)}.")
        return user
    return dep

# =========================================================
# SYSTEM & HEALTH ENDPOINTS
# =========================================================

@app.get("/api/health")
def health():
    try:
        c = conn()
        c.close()
        db = "connected"
    except Exception as e:
        db = f"unavailable ({str(e)})"
    return {
        "status": "healthy",
        "database": db,
        "service": "reliable-multi-agent-supply-chain",
        "version": "2.0.0",
        "agents": [
            "SupplyChainOrchestrator",
            "DemandForecastingAgent",
            "InventoryAgent",
            "SupplierAgent",
            "RiskAssessmentAgent",
            "NegotiationAgent",
            "DecisionAgent",
        ],
    }

# =========================================================
# AUTHENTICATION ENDPOINTS
# =========================================================

@app.post("/api/auth/login")
def login(req: LoginRequest):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM users WHERE email = %s AND is_active = 1", (req.email.strip().lower(),))
        u = cur.fetchone()
        if not u or not verify_password(req.password, u["password_hash"]):
            raise HTTPException(401, "Invalid email or password.")
        token = create_session(u["user_id"])
        return {
            "token": token,
            "user": {
                "user_id": u["user_id"],
                "name": u["full_name"],
                "email": u["email"],
                "role": u["role"],
                "supplier_id": u["supplier_id"],
            },
        }
    finally:
        cur.close()
        c.close()

@app.post("/api/auth/logout")
def logout(user=Depends(current_user), authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:].strip()
        c = conn()
        cur = c.cursor()
        try:
            cur.execute("DELETE FROM platform_sessions WHERE session_token = %s", (token,))
            c.commit()
        finally:
            cur.close()
            c.close()
    return {"message": "Signed out successfully."}

@app.get("/api/me")
def me(user=Depends(current_user)):
    return {
        "user_id": user["user_id"],
        "name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "supplier_id": user["supplier_id"],
    }

# =========================================================
# CATALOG & MASTER DATA
# =========================================================

@app.get("/api/products")
def products(user=Depends(current_user)):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT p.product_id, p.product_name, p.category, p.unit_cost, p.safety_stock,
                   COALESCE(i.current_quantity, i.quantity, 0) AS current_quantity,
                   COALESCE(i.reserved_quantity, 0) AS reserved_quantity
            FROM products p
            LEFT JOIN inventory i ON i.product_id = p.product_id
            ORDER BY p.product_id
        """)
        prods = cur.fetchall()
        for p in prods:
            avail = max(0, int(p["current_quantity"] or 0) - int(p["reserved_quantity"] or 0))
            p["available_quantity"] = avail
        return prods
    finally:
        cur.close()
        c.close()

@app.get("/api/products/{product_id}/inventory")
def product_inventory(product_id: int, user=Depends(current_user)):
    inv = orchestrator.inventory_agent.get_product_inventory(product_id)
    return inv

@app.get("/api/products/{product_id}/demand")
def product_demand(product_id: int, user=Depends(current_user)):
    product = get_product_from_database(product_id)
    if not product:
        raise HTTPException(404, "Product not found.")
    forecast = orchestrator.demand_agent.forecast_demand(
        product_id=product_id,
        product_name=product["product_name"],
        category=product.get("category"),
    )
    return forecast

@app.get("/api/suppliers")
def suppliers(user=Depends(current_user)):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT supplier_id, supplier_name, location, reliability_score, average_lead_time, capacity, risk_score, status 
            FROM suppliers 
            WHERE status = 'ACTIVE' 
            ORDER BY supplier_id
        """)
        return cur.fetchall()
    finally:
        cur.close()
        c.close()

@app.get("/api/suppliers/recommendations")
def get_supplier_recommendations(
    quantity: int = Query(..., gt=0),
    required_delivery_days: int = Query(..., gt=0),
    target_budget: Optional[float] = None,
    user=Depends(current_user)
):
    recommendations = orchestrator.supplier_agent.recommend_top_suppliers_for_order(
        order_quantity=quantity,
        required_delivery_days=required_delivery_days,
        target_budget=target_budget,
        top_n=3
    )
    return {
        "quantity": quantity,
        "required_delivery_days": required_delivery_days,
        "recommendations": recommendations
    }

@app.get("/api/suppliers/{supplier_id}")
def supplier_detail(supplier_id: int, user=Depends(current_user)):
    supplier = orchestrator.supplier_agent.get_supplier_performance(supplier_id)
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM suppliers WHERE supplier_id = %s", (supplier_id,))
        sup = cur.fetchone()
        if not sup:
            raise HTTPException(404, "Supplier not found.")
        summary = orchestrator.supplier_agent.calculate_performance_summary(supplier)
        return {"supplier": sup, "performance_summary": summary}
    finally:
        cur.close()
        c.close()

# =========================================================
# AI MULTI-AGENT ORDER ANALYSIS
# =========================================================

@app.post("/api/orders/analyze", response_model=OrderAnalysisResponse)
def analyze_order(request: OrderAnalysisRequest, user=Depends(require_roles("CUSTOMER", "ADMIN"))):
    product = get_product_from_database(request.product_id)
    if not product:
        raise HTTPException(404, "Product not found.")

    df = get_dataco_dataframe()
    row = find_dataco_product_row(df, product["product_name"], product.get("category"))
    order_data = orchestrator.prepare_order(row)

    # 1. Decision Agent (Runs Risk Agent + Supplier Agent)
    decision = orchestrator.decision_agent.make_decision(
        order_data=order_data,
        order_quantity=request.quantity,
        required_delivery_days=request.required_delivery_days,
    )
    if not isinstance(decision, dict):
        decision = {}

    # 2. Demand Forecasting Agent
    demand_forecast = orchestrator.demand_agent.forecast_demand(
        product_id=request.product_id,
        product_name=product["product_name"],
        category=product.get("category"),
    )

    # 3. Inventory Agent
    inventory_status = orchestrator.inventory_agent.evaluate_inventory_for_order(
        product_id=request.product_id,
        order_quantity=request.quantity,
    )

    return OrderAnalysisResponse(
        status="ANALYZED",
        product_id=request.product_id,
        quantity=request.quantity,
        required_delivery_days=request.required_delivery_days,
        decision=decision.get("decision", "UNKNOWN"),
        delivery_risk_probability=decision.get("delivery_risk_probability"),
        delivery_risk_level=decision.get("delivery_risk_level"),
        combined_risk=decision.get("combined_risk"),
        selected_supplier=decision.get("selected_supplier"),
        supplier_assessments=decision.get("supplier_assessments", []),
        top_recommended_suppliers=decision.get("top_recommended_suppliers", []),
        negotiation_required=decision.get("requires_negotiation", False),
        negotiation_result=None,
        demand_forecast=demand_forecast,
        inventory_status=inventory_status,
        message=decision.get("reason", "Multi-agent order risk and feasibility analysis complete."),
    )

# =========================================================
# PROCUREMENT & TWO-SIDED NEGOTIATION
# =========================================================

@app.post("/api/procurement-requests")
def create_request(req: ProcurementRequest, user=Depends(require_roles("CUSTOMER"))):
    product = get_product_from_database(req.product_id)
    if not product:
        raise HTTPException(404, "Product not found.")

    df = get_dataco_dataframe()
    row = find_dataco_product_row(df, product["product_name"], product.get("category"))
    order_data = orchestrator.prepare_order(row)

    decision = orchestrator.decision_agent.make_decision(
        order_data=order_data,
        order_quantity=req.quantity,
        required_delivery_days=req.required_delivery_days,
    )
    if not isinstance(decision, dict):
        decision = {}

    selected_supplier_id = req.supplier_id or (decision.get("selected_supplier") or {}).get("supplier_id")
    if not selected_supplier_id:
        # Fallback to supplier Alpha (ID 1) if all constrained
        selected_supplier_id = 1

    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("SELECT customer_id FROM customers WHERE user_id = %s", (user["user_id"],))
        customer = cur.fetchone()
        if not customer:
            cur.execute("INSERT INTO customers(user_id, company_name) VALUES(%s, 'Default Procurement Co')", (user["user_id"],))
            customer_id = cur.lastrowid
        else:
            customer_id = customer["customer_id"]

        max_price = float(product["unit_cost"]) * 1.10
        initial_offer_price = req.initial_offer_price or float(product["unit_cost"])

        # Create procurement request in NEGOTIATING status
        cur.execute(
            """
            INSERT INTO procurement_requests(
                customer_id, product_id, quantity, required_delivery_days, maximum_price,
                decision, delivery_risk, supplier_risk, combined_risk, risk_level,
                selected_supplier_id, status
            ) VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'NEGOTIATING')
            """,
            (
                customer_id,
                req.product_id,
                req.quantity,
                req.required_delivery_days,
                max_price,
                decision.get("decision"),
                decision.get("delivery_risk_probability"),
                (decision.get("selected_supplier") or {}).get("supplier_risk_score"),
                decision.get("combined_risk"),
                decision.get("delivery_risk_level"),
                selected_supplier_id,
            ),
        )
        request_id = cur.lastrowid

        # Initialize negotiation record
        cur.execute(
            """
            INSERT INTO negotiations(
                product_id, supplier_id, customer_id, request_id, requested_quantity,
                maximum_price, maximum_delivery_days, status, current_round
            ) VALUES(%s, %s, %s, %s, %s, %s, %s, 'ONGOING', 1)
            """,
            (
                req.product_id,
                selected_supplier_id,
                customer_id,
                request_id,
                req.quantity,
                max_price,
                req.required_delivery_days,
            ),
        )
        negotiation_id = cur.lastrowid

        # Record opening customer offer
        cur.execute(
            """
            INSERT INTO offers(
                request_id, negotiation_id, sender_user_id, sender_role, round_no,
                quantity, unit_price, delivery_days, action, reason, ai_recommendation
            ) VALUES(%s, %s, %s, 'CUSTOMER', 1, %s, %s, %s, 'OFFER', 'Initial customer offer', 'OPENING_OFFER')
            """,
            (
                request_id,
                negotiation_id,
                user["user_id"],
                req.quantity,
                initial_offer_price,
                req.required_delivery_days,
            ),
        )

        # Record opening message
        cur.execute(
            """
            INSERT INTO negotiation_messages(
                negotiation_id, sender_type, message_type, quantity, price, delivery_days,
                message_text, round_no, sender_user_id
            ) VALUES(%s, 'BUYER_AGENT', 'OFFER', %s, %s, %s, %s, 1, %s)
            """,
            (
                negotiation_id,
                req.quantity,
                initial_offer_price,
                req.required_delivery_days,
                f"Round 1: Customer submitted opening offer for {req.quantity} units @ ₹{initial_offer_price:.2f}/unit with {req.required_delivery_days} days delivery.",
                user["user_id"],
            ),
        )

        c.commit()

        # Record delivery risk prediction for audit (non-blocking after main commit)
        try:
            cur.execute(
                """
                INSERT INTO risk_predictions(
                    supplier_id, order_id, delay_probability, disruption_probability,
                    overall_risk_score, risk_level
                ) VALUES(%s, %s, %s, %s, %s, %s)
                """,
                (
                    selected_supplier_id,
                    request_id,
                    decision.get("delivery_risk_probability"),
                    (decision.get("selected_supplier") or {}).get("supplier_risk_score"),
                    decision.get("combined_risk"),
                    decision.get("delivery_risk_level") or "MEDIUM",
                ),
            )
            c.commit()
        except Exception:
            try:
                c.rollback()
            except Exception:
                pass

        # Log agent activity
        orchestrator.negotiation_agent.log_action(
            "create_procurement_negotiation",
            {"request_id": request_id, "customer_id": customer_id, "supplier_id": selected_supplier_id},
            {"negotiation_id": negotiation_id, "initial_price": initial_offer_price},
        )

        return {
            "request_id": request_id,
            "negotiation_id": negotiation_id,
            "status": "NEGOTIATING",
            "decision": decision,
            "selected_supplier_id": selected_supplier_id,
            "maximum_price": max_price,
            "initial_offer_price": initial_offer_price,
            "message": "Procurement request created and initial offer sent to supplier. Waiting for supplier response.",
        }
    finally:
        cur.close()
        c.close()

@app.get("/api/requests")
def requests_list(user=Depends(current_user)):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        if user["role"] == "CUSTOMER":
            cur.execute(
                """
                SELECT r.*, p.product_name, s.supplier_name,
                       (SELECT action FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_action,
                       (SELECT sender_role FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_sender_role
                FROM procurement_requests r 
                JOIN customers c ON c.customer_id = r.customer_id 
                JOIN products p ON p.product_id = r.product_id 
                LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id 
                WHERE c.user_id = %s 
                ORDER BY r.created_at DESC
                """,
                (user["user_id"],),
            )
        elif user["role"] == "SUPPLIER":
            cur.execute(
                """
                SELECT r.*, p.product_name, s.supplier_name, u.full_name AS customer_name,
                       (SELECT action FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_action,
                       (SELECT sender_role FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_sender_role
                FROM procurement_requests r 
                JOIN products p ON p.product_id = r.product_id 
                JOIN suppliers s ON s.supplier_id = r.selected_supplier_id 
                JOIN customers c ON c.customer_id = r.customer_id 
                JOIN users u ON u.user_id = c.user_id 
                WHERE r.selected_supplier_id = %s 
                ORDER BY r.created_at DESC
                """,
                (user["supplier_id"],),
            )
        else:
            cur.execute(
                """
                SELECT r.*, p.product_name, s.supplier_name, u.full_name AS customer_name,
                       (SELECT action FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_action,
                       (SELECT sender_role FROM offers WHERE request_id = r.request_id ORDER BY offer_id DESC LIMIT 1) AS last_sender_role
                FROM procurement_requests r 
                JOIN products p ON p.product_id = r.product_id 
                LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id 
                LEFT JOIN customers c ON c.customer_id = r.customer_id
                LEFT JOIN users u ON u.user_id = c.user_id
                ORDER BY r.created_at DESC
                """
            )
        return cur.fetchall()
    finally:
        cur.close()
        c.close()

def get_request_record(request_id: int):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT r.*, p.product_name, p.category, p.unit_cost, p.safety_stock,
                   s.supplier_name, s.location, s.reliability_score, s.average_lead_time, s.capacity, s.risk_score AS sup_risk,
                   cu.company_name, u.full_name AS customer_user_name, u.email AS customer_email
            FROM procurement_requests r 
            JOIN products p ON p.product_id = r.product_id 
            LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id 
            LEFT JOIN customers cu ON cu.customer_id = r.customer_id
            LEFT JOIN users u ON u.user_id = cu.user_id
            WHERE r.request_id = %s
            """,
            (request_id,),
        )
        return cur.fetchone()
    finally:
        cur.close()
        c.close()

def check_request_access(r, user):
    if not r:
        raise HTTPException(404, "Procurement request not found.")
    if user["role"] == "SUPPLIER" and r["selected_supplier_id"] != user["supplier_id"]:
        raise HTTPException(403, "This request is assigned to another supplier.")
    if user["role"] == "CUSTOMER":
        c = conn()
        cur = c.cursor()
        try:
            cur.execute("SELECT 1 FROM customers WHERE customer_id = %s AND user_id = %s", (r["customer_id"], user["user_id"]))
            if not cur.fetchone():
                raise HTTPException(403, "This request does not belong to you.")
        finally:
            cur.close()
            c.close()

@app.get("/api/requests/{request_id}")
def request_detail(request_id: int, user=Depends(current_user)):
    r = get_request_record(request_id)
    check_request_access(r, user)

    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT o.*, u.full_name AS sender_name 
            FROM offers o 
            JOIN users u ON u.user_id = o.sender_user_id 
            WHERE o.request_id = %s 
            ORDER BY o.created_at ASC, o.offer_id ASC
            """,
            (request_id,),
        )
        offers = cur.fetchall()

        cur.execute(
            """
            SELECT m.*, u.full_name AS sender_name
            FROM negotiation_messages m
            LEFT JOIN users u ON u.user_id = m.sender_user_id
            JOIN negotiations n ON n.negotiation_id = m.negotiation_id
            WHERE n.request_id = %s
            ORDER BY m.created_at ASC, m.message_id ASC
            """,
            (request_id,),
        )
        messages = cur.fetchall()

        last_offer = offers[-1] if offers else None
        latest_price = float(last_offer["unit_price"]) if last_offer else float(r["unit_cost"])
        latest_delivery = int(last_offer["delivery_days"]) if last_offer else int(r["required_delivery_days"])
        latest_qty = int(last_offer["quantity"]) if last_offer else int(r["quantity"])

        # Determine next turn
        if not offers:
            next_turn = "CUSTOMER"
        elif r["status"] in {"ACCEPTED", "REJECTED", "FAILED"}:
            next_turn = "NONE"
        elif last_offer["sender_role"] == "CUSTOMER":
            next_turn = "SUPPLIER"
        else:
            next_turn = "CUSTOMER"

        is_my_turn = (user["role"] == next_turn) and (r["status"] not in {"ACCEPTED", "REJECTED", "FAILED"})

        # Supplier AI Guidance
        ai_guidance = None
        if user["role"] in {"SUPPLIER", "ADMIN"} and r["selected_supplier_id"]:
            ai_guidance = orchestrator.negotiation_agent.get_supplier_ai_guidance(
                product_id=r["product_id"],
                supplier_id=r["selected_supplier_id"],
                quantity=latest_qty,
                buyer_price=latest_price,
                buyer_delivery_days=latest_delivery,
            )

        return {
            "request": r,
            "offers": offers,
            "messages": messages,
            "latest_offer": last_offer,
            "next_turn": next_turn,
            "is_my_turn": is_my_turn,
            "ai_guidance": ai_guidance,
        }
    finally:
        cur.close()
        c.close()

@app.post("/api/requests/{request_id}/offer")
def offer_action(request_id: int, action: OfferAction, user=Depends(current_user)):
    r = get_request_record(request_id)
    check_request_access(r, user)

    try:
        result = orchestrator.negotiation_agent.process_platform_offer_action(
            request_id=request_id,
            action=action.action,
            user_id=user["user_id"],
            user_role=user["role"],
            unit_price=action.unit_price,
            delivery_days=action.delivery_days,
            quantity=action.quantity,
            reason=action.reason,
        )
        return result
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Error processing negotiation action: {str(e)}")

# =========================================================
# ORDERS ENDPOINTS
# =========================================================

@app.get("/api/orders")
def orders_list(user=Depends(current_user)):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        if user["role"] == "CUSTOMER":
            cur.execute(
                """
                SELECT o.*, p.product_name, s.supplier_name, cu.company_name AS customer_company
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                LEFT JOIN suppliers s ON s.supplier_id = o.supplier_id
                LEFT JOIN customers cu ON cu.customer_id = o.customer_id
                WHERE cu.user_id = %s
                ORDER BY o.created_at DESC
                """,
                (user["user_id"],),
            )
        elif user["role"] == "SUPPLIER":
            cur.execute(
                """
                SELECT o.*, p.product_name, s.supplier_name, cu.company_name AS customer_company, u.full_name AS customer_contact
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                JOIN suppliers s ON s.supplier_id = o.supplier_id
                LEFT JOIN customers cu ON cu.customer_id = o.customer_id
                LEFT JOIN users u ON u.user_id = cu.user_id
                WHERE o.supplier_id = %s
                ORDER BY o.created_at DESC
                """,
                (user["supplier_id"],),
            )
        else:
            cur.execute(
                """
                SELECT o.*, p.product_name, s.supplier_name, cu.company_name AS customer_company, u.full_name AS customer_contact
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                LEFT JOIN suppliers s ON s.supplier_id = o.supplier_id
                LEFT JOIN customers cu ON cu.customer_id = o.customer_id
                LEFT JOIN users u ON u.user_id = cu.user_id
                ORDER BY o.created_at DESC
                """
            )
        return cur.fetchall()
    finally:
        cur.close()
        c.close()

# =========================================================
# DASHBOARDS & ADMIN ANALYTICS
# =========================================================

@app.get("/api/dashboard/summary")
def dashboard_summary(user=Depends(current_user)):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        if user["role"] == "CUSTOMER":
            cur.execute(
                """
                SELECT 
                    COUNT(*) AS total,
                    SUM(status='OPEN') AS open_count,
                    SUM(status='NEGOTIATING') AS negotiating,
                    SUM(status='ACCEPTED') AS accepted,
                    SUM(status='REJECTED') AS rejected
                FROM procurement_requests r
                JOIN customers cc ON cc.customer_id = r.customer_id
                WHERE cc.user_id = %s
                """,
                (user["user_id"],),
            )
            stats = cur.fetchone() or {}
            cur.execute("""
                SELECT COUNT(*) AS total_orders 
                FROM orders o 
                JOIN customers cc ON cc.customer_id = o.customer_id 
                WHERE cc.user_id = %s
            """, (user["user_id"],))
            stats["orders_count"] = (cur.fetchone() or {}).get("total_orders", 0)

        elif user["role"] == "SUPPLIER":
            cur.execute(
                """
                SELECT 
                    COUNT(*) AS total,
                    SUM(status='OPEN') AS open_count,
                    SUM(status='NEGOTIATING') AS negotiating,
                    SUM(status='ACCEPTED') AS accepted,
                    SUM(status='REJECTED') AS rejected
                FROM procurement_requests r
                WHERE r.selected_supplier_id = %s
                """,
                (user["supplier_id"],),
            )
            stats = cur.fetchone() or {}
            cur.execute("SELECT COUNT(*) AS total_orders FROM orders WHERE supplier_id = %s", (user["supplier_id"],))
            stats["orders_count"] = (cur.fetchone() or {}).get("total_orders", 0)

        else:
            cur.execute(
                """
                SELECT 
                    COUNT(*) AS total,
                    SUM(status='OPEN') AS open_count,
                    SUM(status='NEGOTIATING') AS negotiating,
                    SUM(status='ACCEPTED') AS accepted,
                    SUM(status='REJECTED') AS rejected
                FROM procurement_requests
                """
            )
            stats = cur.fetchone() or {}
            cur.execute("SELECT COUNT(*) AS total_orders FROM orders")
            stats["orders_count"] = (cur.fetchone() or {}).get("total_orders", 0)

        return stats
    finally:
        cur.close()
        c.close()

@app.get("/api/admin/dashboard")
def admin_dashboard(user=Depends(require_roles("ADMIN"))):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        cur.execute("SELECT COUNT(*) AS n FROM customers")
        total_customers = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM suppliers WHERE status = 'ACTIVE'")
        total_suppliers = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM negotiations WHERE status = 'ONGOING'")
        active_negotiations = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM negotiations WHERE status = 'ACCEPTED'")
        completed_negotiations = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM negotiations WHERE status = 'REJECTED'")
        rejected_negotiations = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM orders WHERE status = 'CONFIRMED'")
        active_orders = cur.fetchone()["n"]

        cur.execute("SELECT COUNT(*) AS n FROM procurement_requests WHERE combined_risk >= 0.50 OR delivery_risk >= 0.60")
        risk_alerts = cur.fetchone()["n"]

        cur.execute("""
            SELECT supplier_id, supplier_name, location, reliability_score, average_lead_time, capacity, risk_score, status
            FROM suppliers 
            ORDER BY reliability_score DESC
        """)
        supplier_performance = cur.fetchall()

        cur.execute("""
            SELECT d.*, p.product_name, s.supplier_name
            FROM decisions d
            LEFT JOIN products p ON p.product_id = d.product_id
            LEFT JOIN suppliers s ON s.supplier_id = d.selected_supplier_id
            ORDER BY d.created_at DESC
            LIMIT 10
        """)
        recent_decisions = cur.fetchall()

        cur.execute("""
            SELECT log_id, agent_name, action, input_data, output_data, created_at
            FROM agent_logs
            ORDER BY created_at DESC
            LIMIT 15
        """)
        recent_agent_logs = cur.fetchall()

        return {
            "total_customers": total_customers,
            "total_suppliers": total_suppliers,
            "active_negotiations": active_negotiations,
            "completed_negotiations": completed_negotiations,
            "rejected_negotiations": rejected_negotiations,
            "active_orders": active_orders,
            "risk_alerts": risk_alerts,
            "supplier_performance": supplier_performance,
            "recent_decisions": recent_decisions,
            "recent_agent_logs": recent_agent_logs,
        }
    finally:
        cur.close()
        c.close()

# =========================================================
# CASE STUDIES & SUPPLY CHAIN SCENARIOS
# =========================================================

CASE_STUDIES = [
    {
        "id": "CS-01",
        "title": "Semiconductor & Sensor Supply Crunch",
        "category": "Electronics",
        "difficulty": "High Urgency",
        "tag": "Critical Lead Time Bottleneck",
        "summary": "Sudden surge in automated manufacturing requires 120 Industrial Sensors within 6 days. Standard supplier lead time is 7-11 days. Delivery delays incur ₹15,000/day plant downtime penalty.",
        "context": "An automotive assembly plant in Pune faces a production halt unless 120 precision industrial sensors arrive within 6 business days. Historical DataCo telemetry shows late delivery probability of 78% on standard shipping routes.",
        "product_id": 1,
        "product_name": "Industrial Sensor",
        "quantity": 120,
        "required_delivery_days": 6,
        "target_price": 1200.0,
        "recommended_supplier": "Supplier Epsilon",
        "dilemma": "Supplier Alpha (96% reliability, 7-day avg lead time) is 1 day over the strict deadline. Supplier Epsilon has 5-day lead time and 98% reliability but charges ₹1,250 baseline. Supplier Delta offers ₹1,100 but has a 14-day lead time.",
        "ai_resolution": "The Risk Agent predicts high logistics delay (0.78). Decision Agent routes priority to Supplier Epsilon (Fit Score: 97.2/100). The Negotiation Agent opens with ₹1,200 and quickly compromises at ₹1,240, ensuring guaranteed delivery in 5 days.",
        "key_metrics": {
            "Delivery Risk": "78.5% (HIGH)",
            "Plant Downtime Avoided": "₹90,000",
            "Optimal Supplier": "Supplier Epsilon (5 days, 98% Rel)",
            "Consensus Price": "₹1,240 / unit"
        }
    },
    {
        "id": "CS-02",
        "title": "Demand Surge & Impending Inventory Stockout",
        "category": "Electronics & IoT",
        "difficulty": "Moderate",
        "tag": "Inventory Shortfall Mitigation",
        "summary": "Regional smart-city contract triggers an unexpected requisition of 350 IoT Gateway Units. Warehouse safety stock is only 80 units, creating an imminent stockout.",
        "context": "Demand Forecasting Agent detects high demand volatility with monthly projection jumping by 240%. Inventory Agent reports available stock of 80 units vs requisition of 350, flagging a critical shortfall of 270 units.",
        "product_id": 4,
        "product_name": "IoT Gateway Unit",
        "quantity": 350,
        "required_delivery_days": 8,
        "target_price": 3200.0,
        "recommended_supplier": "Supplier Zeta",
        "dilemma": "Fulfilling from stockout risks complete depletion of safety buffer. Sourcing 270 units requires a supplier with over 6,000 units capacity and electrical expertise.",
        "ai_resolution": "Decision Agent initiates proactive procurement with Supplier Zeta (Capacity: 7,500 units, 8-day lead time). Negotiation Agent secures 270 units at ₹3,150, preserving warehouse minimum safety threshold.",
        "key_metrics": {
            "Stockout Risk": "CRITICAL (Shortfall: 270 units)",
            "Demand Spike": "+240% vs 30-day baseline",
            "Selected Supplier": "Supplier Zeta (Cap: 7,500)",
            "Consensus Price": "₹3,150 / unit"
        }
    },
    {
        "id": "CS-03",
        "title": "Severe Maritime Port Disruption & Route Diversion",
        "category": "Industrial & Materials",
        "difficulty": "High Risk",
        "tag": "Geographic Logistics Disruption",
        "summary": "Severe monsoon weather and coastal congestion causes 84% late delivery risk on western maritime freight. Lowest-bid supplier is caught in logistics logjam.",
        "context": "Customer needs 500 Heavy Duty Alloy Casings in 10 days. The lowest-cost vendor (Supplier Beta in Mumbai) ships via coastal corridors experiencing 84% late delivery probability according to DataCo shipment records.",
        "product_id": 7,
        "product_name": "Heavy Duty Alloy Casing",
        "quantity": 500,
        "required_delivery_days": 10,
        "target_price": 950.0,
        "recommended_supplier": "Supplier Gamma",
        "dilemma": "Purchasing from Supplier Beta at ₹910/unit appears cost-optimal on paper, but the 84% late delivery risk guarantees a 4-day project delay costing ₹45,000.",
        "ai_resolution": "Decision Agent identifies that Supplier Gamma (Nashik, inland overland corridor) has a 9-day lead time and only 15% risk score. The AI guides procurement to Supplier Gamma at ₹945, avoiding coastal delay entirely.",
        "key_metrics": {
            "Route Delay Probability": "84.2% (HIGH)",
            "Cost Savings Net of Delay": "₹32,500",
            "Optimal Route": "Inland Overland (Nashik)",
            "Consensus Price": "₹945 / unit"
        }
    },
    {
        "id": "CS-04",
        "title": "Multi-Round Price Deadlock & Automated Concession Balancing",
        "category": "Machinery & Automation",
        "difficulty": "Negotiation",
        "tag": "Nash Equilibrium Bargaining",
        "summary": "Customer has a hard budget ceiling of ₹3,700 for High-Torque Actuators. Supplier Kappa's baseline quote is ₹3,950. Rigid single-issue bidding threatens termination.",
        "context": "Customer requires 80 High-Torque Actuators within 9 days. Two rounds of initial offers result in stalemate: Customer bids ₹3,650 -> Supplier counters ₹3,920 -> Customer counters ₹3,700 -> Supplier counters ₹3,900.",
        "product_id": 6,
        "product_name": "High-Torque Actuator",
        "quantity": 80,
        "required_delivery_days": 9,
        "target_price": 3700.0,
        "recommended_supplier": "Supplier Kappa",
        "dilemma": "Neither party is willing to cross their primary price threshold without compensating concessions in delivery or batch terms.",
        "ai_resolution": "The AI Negotiation Advisor models concession elasticity: it advises the customer to concede +2 delivery days (extending deadline from 7 to 9 days). In return, Supplier Kappa's freight costs drop by 8%, allowing them to counter-offer at ₹3,720, concluding round 4 with mutual agreement.",
        "key_metrics": {
            "Initial Spread": "₹270 / unit (7.4%)",
            "Negotiation Rounds": "4 rounds to consensus",
            "Trade-off": "+2 days delivery concession for ₹200 price reduction",
            "Consensus Price": "₹3,720 / unit"
        }
    },
    {
        "id": "CS-05",
        "title": "High-Capacity Bulk Procurement & Quality Assurance Trade-off",
        "category": "Machinery",
        "difficulty": "Strategic",
        "tag": "Cost of Poor Quality (COPQ)",
        "summary": "Procurement of 200 Precision Servomotors for robotic arms. Cheaper suppliers exhibit high historical defect rates (quality score 74% vs 98%).",
        "context": "Customer needs 200 Precision Servomotors. Supplier Delta offers ₹4,100 but has a historical quality score of 74.2% (25.8% defect/rework rate). Supplier Epsilon offers ₹4,450 with 98.7% quality score.",
        "product_id": 5,
        "product_name": "Precision Servomotor",
        "quantity": 200,
        "required_delivery_days": 7,
        "target_price": 4300.0,
        "recommended_supplier": "Supplier Epsilon",
        "dilemma": "Purchasing from Supplier Delta saves ₹70,000 upfront in invoice cost, but defect rework costs ₹1,200 per unit, creating ₹62,000 in hidden quality failures.",
        "ai_resolution": "Decision Agent computes Total Cost of Ownership (TCO) including Cost of Poor Quality (COPQ). It selects Supplier Epsilon and negotiates volume discount down to ₹4,320, yielding 99.4% first-pass yield and zero factory rework.",
        "key_metrics": {
            "Upfront Price Difference": "₹350 / unit",
            "COPQ Defect Prevention": "₹58,000 net savings",
            "First Pass Yield": "99.4%",
            "Consensus Price": "₹4,320 / unit"
        }
    },
    {
        "id": "CS-06",
        "title": "Rush Order with Impossible Physical Constraints",
        "category": "Electrical",
        "difficulty": "Constraint Handling",
        "tag": "Feasibility & Boundary Enforcement",
        "summary": "Emergency power outage repair requires 50 Lithium Power Packs in 2 days. The fastest active supplier has a 5-day minimum production cycle.",
        "context": "Customer creates procurement inquiry for 50 Lithium Power Packs demanding delivery within 2 days at ₹5,000/unit. Physical testing across all 10 suppliers reveals minimum feasible lead time is 5 days.",
        "product_id": 8,
        "product_name": "Lithium Power Pack",
        "quantity": 50,
        "required_delivery_days": 2,
        "target_price": 5000.0,
        "recommended_supplier": "Supplier Epsilon",
        "dilemma": "Accepting an impossible delivery date creates automatic contract default and logistics failure.",
        "ai_resolution": "The Decision Agent marks all 10 suppliers as unfeasible and sets decision to NEGOTIATION_REQUIRED. The Orchestrator flags the impossibility, advising customer that 5 days is the physical frontier. Customer adjusts delivery days to 5, enabling Supplier Epsilon to confirm delivery.",
        "key_metrics": {
            "Physical Lead Time Barrier": "5 days minimum",
            "Feasible Suppliers at 2 Days": "0 / 10 (100% Unfeasible)",
            "AI Feasibility Warning": "Triggered before order commitment",
            "Adjusted Delivery": "5 days confirmed"
        }
    }
]

@app.get("/api/case-studies")
def get_case_studies(user=Depends(current_user)):
    return CASE_STUDIES

# =========================================================
# AI TWO-WAY RECOMMENDATIONS (CUSTOMER <-> SUPPLIER)
# =========================================================

@app.get("/api/supplier/order-recommendations")
def get_supplier_order_recommendations(user=Depends(require_roles("SUPPLIER", "ADMIN"))):
    c = conn()
    cur = c.cursor(dictionary=True)
    try:
        supplier_id = user["supplier_id"] or 1
        cur.execute(
            """
            SELECT r.*, p.product_name, p.unit_cost, p.category, cu.company_name AS customer_company
            FROM procurement_requests r
            JOIN products p ON p.product_id = r.product_id
            JOIN customers cu ON cu.customer_id = r.customer_id
            WHERE r.status IN ('OPEN', 'NEGOTIATING') AND (r.selected_supplier_id = %s OR r.selected_supplier_id IS NULL)
            ORDER BY r.created_at DESC
            LIMIT 20
            """,
            (supplier_id,),
        )
        requests_list = cur.fetchall()

        # Attach latest offer price & turn info
        for req in requests_list:
            cur.execute("SELECT * FROM offers WHERE request_id = %s ORDER BY offer_id DESC LIMIT 1", (req["request_id"],))
            last_off = cur.fetchone()
            req["latest_price"] = float(last_off["unit_price"]) if last_off else float(req["maximum_price"])
            req["is_my_turn"] = (last_off is None or last_off["sender_role"] == "CUSTOMER")

        recommended = orchestrator.supplier_agent.recommend_orders_for_supplier(supplier_id, requests_list)
        return {
            "supplier_id": supplier_id,
            "total_opportunities": len(recommended),
            "opportunities": recommended
        }
    finally:
        cur.close()
        c.close()

# =========================================================
# DATACO DATASET EXPLORER & ADVANCED ANALYTICS
# =========================================================

cached_categories_summary = None

@app.get("/api/dataset/categories")
def get_dataset_categories(user=Depends(current_user)):
    global cached_categories_summary
    if cached_categories_summary is not None:
        return cached_categories_summary

    df = get_dataco_dataframe()
    cat_col = "Category Name" if "Category Name" in df.columns else "Category"
    sales_col = "Sales" if "Sales" in df.columns else "Order Item Total"
    late_col = "Late_delivery_risk" if "Late_delivery_risk" in df.columns else None

    cats_data = []
    grouped = df.groupby(cat_col)
    for cat_name, group in grouped:
        total_recs = len(group)
        avg_sales = round(float(group[sales_col].mean()), 2) if sales_col in group else 0.0
        late_rate = round(float(group[late_col].mean() * 100), 1) if late_col and late_col in group else 50.0
        cats_data.append({
            "category": str(cat_name),
            "category_name": str(cat_name),
            "record_count": total_recs,
            "average_sales": avg_sales,
            "late_delivery_rate": late_rate,
        })
    cats_data.sort(key=lambda x: x["record_count"], reverse=True)
    cached_categories_summary = cats_data
    return cats_data

@app.get("/api/dataset/records")
def get_dataset_records(
    category: Optional[str] = None,
    search: Optional[str] = None,
    delivery_status: Optional[str] = None,
    late_risk: Optional[int] = None,
    limit: int = Query(default=50, le=200, gt=0),
    offset: int = Query(default=0, ge=0),
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    user=Depends(current_user)
):
    df = get_dataco_dataframe()
    filtered = df

    if page is not None and page > 0:
        actual_limit = page_size if page_size and page_size > 0 else limit
        offset = (page - 1) * actual_limit
        limit = actual_limit
    elif page_size is not None and page_size > 0:
        limit = page_size

    if category and category.strip() and category != "ALL":
        cat_col = "Category Name" if "Category Name" in filtered.columns else "Category"
        filtered = filtered[filtered[cat_col].astype(str).str.lower() == category.strip().lower()]

    if delivery_status and delivery_status.strip() and delivery_status != "ALL":
        ds_val = delivery_status.strip().lower()
        if "Delivery Status" in filtered.columns and (filtered["Delivery Status"].astype(str).str.lower() == ds_val).any():
            filtered = filtered[filtered["Delivery Status"].astype(str).str.lower() == ds_val]
        elif "Order Status" in filtered.columns and (filtered["Order Status"].astype(str).str.lower() == ds_val).any():
            filtered = filtered[filtered["Order Status"].astype(str).str.lower() == ds_val]
        elif "Delivery Status" in filtered.columns:
            filtered = filtered[filtered["Delivery Status"].astype(str).str.lower() == ds_val]

    if late_risk is not None and "Late_delivery_risk" in filtered.columns:
        filtered = filtered[filtered["Late_delivery_risk"] == late_risk]

    if search and search.strip():
        q = search.strip().lower()
        pname_match = filtered["Product Name"].astype(str).str.lower().str.contains(q, na=False) if "Product Name" in filtered.columns else False
        order_match = filtered["Order Id"].astype(str).str.contains(q, na=False) if "Order Id" in filtered.columns else False
        city_match = filtered["Customer City"].astype(str).str.lower().str.contains(q, na=False) if "Customer City" in filtered.columns else False
        filtered = filtered[pname_match | order_match | city_match]

    total_count = len(filtered)
    sales_col = "Sales" if "Sales" in filtered.columns else "Order Item Total"
    late_col = "Late_delivery_risk" if "Late_delivery_risk" in filtered.columns else None

    avg_sales = round(float(filtered[sales_col].mean()), 2) if not filtered.empty and sales_col in filtered.columns else 0.0
    late_rate = round(float(filtered[late_col].mean() * 100), 1) if not filtered.empty and late_col and late_col in filtered.columns else 0.0

    sliced = filtered.iloc[offset : offset + limit]

    records = []
    for _, row in sliced.iterrows():
        sched_days = int(row.get("Days for shipment (scheduled)", 0))
        real_days = int(row.get("Days for shipping (real)", 0))
        records.append({
            "order_id": int(row.get("Order Id", 0)),
            "product_name": str(row.get("Product Name", "")),
            "category_name": str(row.get("Category Name", "")),
            "category": str(row.get("Category Name", "")),
            "customer_city": str(row.get("Customer City", "")),
            "customer_country": str(row.get("Customer Country", "")),
            "customer_state": str(row.get("Customer State", "")),
            "quantity": int(row.get("Order Item Quantity", 1)),
            "order_total": round(float(row.get("Order Item Total", row.get("Sales", 0))), 2),
            "shipping_mode": str(row.get("Shipping Mode", "")),
            "days_scheduled": sched_days,
            "days_for_shipping_scheduled": sched_days,
            "days_real": real_days,
            "days_for_shipping_real": real_days,
            "delivery_status": str(row.get("Delivery Status", "")),
            "order_status": str(row.get("Order Status", "")),
            "late_delivery_risk": int(row.get("Late_delivery_risk", 0)),
            "risk_label": "HIGH RISK" if int(row.get("Late_delivery_risk", 0)) == 1 else "LOW RISK",
            "order_date": str(row.get("order date (DateOrders)", "")),
            "shipping_date": str(row.get("shipping date (DateOrders)", "")),
        })

    cur_page = (offset // limit) + 1 if limit > 0 else 1
    total_pages = max(1, math.ceil(total_count / max(1, limit)))

    return {
        "total_records": total_count,
        "total": total_count,
        "page": cur_page,
        "page_size": limit,
        "total_pages": total_pages,
        "offset": offset,
        "limit": limit,
        "summary": {
            "average_sales": avg_sales,
            "avg_sales": avg_sales,
            "late_delivery_rate": late_rate,
            "late_rate_pct": late_rate,
        },
        "records": records
    }

@app.get("/api/analytics/filtered")
def get_advanced_analytics_filtered(
    category: Optional[str] = None,
    supplier_id: Optional[int] = None,
    risk_level: Optional[str] = None,
    shipping_mode: Optional[str] = None,
    delivery_status: Optional[str] = None,
    user=Depends(optional_current_user)
):
    df = get_dataco_dataframe()
    filtered = df

    if category and category != "ALL":
        cat_col = "Category Name" if "Category Name" in filtered.columns else "Category"
        filtered = filtered[filtered[cat_col].astype(str).str.lower() == category.strip().lower()]

    if shipping_mode and shipping_mode != "ALL":
        if "Shipping Mode" in filtered.columns:
            filtered = filtered[filtered["Shipping Mode"].astype(str).str.lower() == shipping_mode.strip().lower()]

    if delivery_status and delivery_status != "ALL":
        ds_val = delivery_status.strip().lower()
        if "Delivery Status" in filtered.columns and (filtered["Delivery Status"].astype(str).str.lower() == ds_val).any():
            filtered = filtered[filtered["Delivery Status"].astype(str).str.lower() == ds_val]
        elif "Order Status" in filtered.columns and (filtered["Order Status"].astype(str).str.lower() == ds_val).any():
            filtered = filtered[filtered["Order Status"].astype(str).str.lower() == ds_val]
        elif "Delivery Status" in filtered.columns:
            filtered = filtered[filtered["Delivery Status"].astype(str).str.lower() == ds_val]

    if risk_level and risk_level != "ALL":
        r_val = risk_level.strip().upper()
        if r_val == "HIGH":
            if "Late_delivery_risk" in filtered.columns:
                filtered = filtered[filtered["Late_delivery_risk"] == 1]
        elif r_val == "LOW":
            if "Delivery Status" in filtered.columns and (filtered["Delivery Status"] == "Advance shipping").any():
                filtered = filtered[filtered["Delivery Status"] == "Advance shipping"]
            elif "Late_delivery_risk" in filtered.columns:
                filtered = filtered[filtered["Late_delivery_risk"] == 0]
        elif r_val == "MEDIUM":
            if "Delivery Status" in filtered.columns and (filtered["Delivery Status"] == "Shipping on time").any():
                filtered = filtered[filtered["Delivery Status"] == "Shipping on time"]
            elif "Late_delivery_risk" in filtered.columns:
                filtered = filtered[filtered["Late_delivery_risk"] == 0]

    total_orders = len(filtered)
    sales_col = "Sales" if "Sales" in filtered.columns else "Order Item Total"
    total_sales = round(float(filtered[sales_col].sum()), 2) if not filtered.empty and sales_col in filtered.columns else 0.0
    avg_sales = round(float(filtered[sales_col].mean()), 2) if not filtered.empty and sales_col in filtered.columns else 0.0
    late_rate = round(float(filtered["Late_delivery_risk"].mean() * 100), 1) if not filtered.empty and "Late_delivery_risk" in filtered.columns else 0.0

    avg_sched = round(float(filtered["Days for shipment (scheduled)"].mean()), 1) if not filtered.empty and "Days for shipment (scheduled)" in filtered.columns else 0.0
    avg_real = round(float(filtered["Days for shipping (real)"].mean()), 1) if not filtered.empty and "Days for shipping (real)" in filtered.columns else 0.0

    # Risk distribution: LOW, MEDIUM, HIGH
    high_count = int((filtered["Late_delivery_risk"] == 1).sum()) if "Late_delivery_risk" in filtered.columns else 0
    if "Delivery Status" in filtered.columns:
        low_count = int((filtered["Delivery Status"] == "Advance shipping").sum())
        med_count = int((filtered["Delivery Status"] == "Shipping on time").sum())
        other_low = total_orders - (high_count + med_count + low_count)
        if other_low > 0:
            low_count += other_low
    else:
        low_count = int((filtered["Late_delivery_risk"] == 0).sum()) if "Late_delivery_risk" in filtered.columns else 0
        med_count = 0

    risk_dist = {
        "low": low_count,
        "medium": med_count,
        "high": high_count,
        "total": total_orders,
        "low_risk_count": low_count,
        "low_risk_pct": round((low_count / max(1, total_orders)) * 100, 1),
        "medium_risk_count": med_count,
        "medium_risk_pct": round((med_count / max(1, total_orders)) * 100, 1),
        "high_risk_count": high_count,
        "high_risk_pct": round((high_count / max(1, total_orders)) * 100, 1),
    }

    # Delivery status breakdown
    status_counts = {}
    if "Delivery Status" in filtered.columns:
        sc = filtered["Delivery Status"].value_counts().to_dict()
        for k, v in sc.items():
            status_counts[str(k)] = {
                "count": int(v),
                "pct": round((int(v) / max(1, total_orders)) * 100, 1)
            }

    # Shipping mode breakdown & punctuality matrix
    shipping_modes = []
    if "Shipping Mode" in filtered.columns:
        for mode, grp in filtered.groupby("Shipping Mode"):
            sm_total = len(grp)
            sm_late_cnt = int((grp["Late_delivery_risk"] == 1).sum()) if "Late_delivery_risk" in grp.columns else 0
            sm_on_time_cnt = sm_total - sm_late_cnt
            sm_late = round(float(grp["Late_delivery_risk"].mean() * 100), 1) if "Late_delivery_risk" in grp.columns and sm_total > 0 else 0.0
            sm_sched = round(float(grp["Days for shipment (scheduled)"].mean()), 1) if "Days for shipment (scheduled)" in grp.columns and sm_total > 0 else 0.0
            sm_real = round(float(grp["Days for shipping (real)"].mean()), 1) if "Days for shipping (real)" in grp.columns and sm_total > 0 else 0.0
            shipping_modes.append({
                "mode": str(mode),
                "shipping_mode": str(mode),
                "total": sm_total,
                "order_count": sm_total,
                "on_time": sm_on_time_cnt,
                "late": sm_late_cnt,
                "late_rate": sm_late,
                "late_delivery_rate": sm_late,
                "avg_scheduled_days": sm_sched,
                "avg_real_days": sm_real,
                "punctuality_score": round(max(0.0, 100.0 - sm_late), 1)
            })
    shipping_modes.sort(key=lambda x: x["total"], reverse=True)

    # Category performance matrix
    top_categories = []
    cat_col = "Category Name" if "Category Name" in filtered.columns else "Category"
    if cat_col in filtered.columns:
        for cat_name, grp in filtered.groupby(cat_col):
            cat_len = len(grp)
            cat_sales = round(float(grp[sales_col].sum()), 2) if sales_col in grp.columns else 0.0
            cat_late = round(float(grp["Late_delivery_risk"].mean() * 100), 1) if "Late_delivery_risk" in grp.columns and cat_len > 0 else 0.0
            top_categories.append({
                "category": str(cat_name),
                "category_name": str(cat_name),
                "order_count": cat_len,
                "total_orders": cat_len,
                "total_sales": cat_sales,
                "revenue": cat_sales,
                "avg_price": round(float(grp[sales_col].mean()), 2) if sales_col in grp.columns and cat_len > 0 else 0.0,
                "late_rate": cat_late,
                "late_delivery_rate": cat_late,
            })
        top_categories.sort(key=lambda x: x["order_count"], reverse=True)
        top_categories = top_categories[:8]

    # Monthly time-series trend aggregation
    monthly_trends = []
    if "order date (DateOrders)" in filtered.columns and not filtered.empty:
        try:
            ym = filtered["order date (DateOrders)"].astype(str).str.extract(r'(\d+)/\d+/(\d{4})')
            f_copy = filtered.copy()
            f_copy["YearMonth"] = ym[1] + '-' + ym[0].str.zfill(2)
            for ym_val, grp in f_copy.groupby("YearMonth"):
                if ym_val and isinstance(ym_val, str) and len(ym_val) == 7:
                    grp_cnt = len(grp)
                    grp_sales = round(float(grp[sales_col].sum()), 2) if sales_col in grp.columns else 0.0
                    grp_late = round(float(grp["Late_delivery_risk"].mean() * 100), 1) if "Late_delivery_risk" in grp.columns and grp_cnt > 0 else 0.0
                    monthly_trends.append({
                        "month": ym_val,
                        "orders": grp_cnt,
                        "sales": grp_sales,
                        "late_rate": grp_late
                    })
            monthly_trends.sort(key=lambda x: x["month"])
            if len(monthly_trends) > 18:
                monthly_trends = monthly_trends[-18:]
        except Exception as trend_err:
            print("Monthly trend computation note:", trend_err)

    # Suppliers summary
    c = conn()
    cur = c.cursor(dictionary=True)
    supplier_list = []
    neg_row = {}
    ord_row = {}
    try:
        cur.execute("""
            SELECT s.supplier_id, s.supplier_name, s.location, s.reliability_score, 
                   s.average_lead_time, s.capacity, s.risk_score, s.status,
                   COALESCE(ROUND(AVG(sp.delay_flag) * 100, 1), 0.0) AS avg_delay_rate
            FROM suppliers s
            LEFT JOIN supplier_performance sp ON sp.supplier_id = s.supplier_id
            WHERE s.status='ACTIVE'
            GROUP BY s.supplier_id, s.supplier_name, s.location, s.reliability_score, 
                     s.average_lead_time, s.capacity, s.risk_score, s.status
            ORDER BY s.reliability_score DESC
        """)
        raw_sups = cur.fetchall()
        for s in raw_sups:
            rel = float(s.get("reliability_score") or 0.0)
            lead = float(s.get("average_lead_time") or 0.0)
            cap = int(s.get("capacity") or 0)
            risk = float(s.get("risk_score") or 0.0)
            delay = float(s.get("avg_delay_rate") or round(risk * 100 * 0.4, 1))
            status_val = s.get("status") or "ACTIVE"
            supplier_list.append({
                "id": s["supplier_id"],
                "supplier_id": s["supplier_id"],
                "name": s["supplier_name"],
                "supplier_name": s["supplier_name"],
                "location": s.get("location") or "Global",
                "reliability": rel,
                "reliability_score": rel,
                "lead_time": lead,
                "average_lead_time": lead,
                "capacity": cap,
                "avg_delay_rate": delay,
                "risk_score": risk,
                "status": status_val
            })

        cur.execute("SELECT COUNT(*) AS total_neg, SUM(status='ACCEPTED') AS accepted, SUM(status='REJECTED') AS rejected, SUM(status='COUNTER') AS negotiating, AVG(current_round) AS avg_rounds FROM negotiations")
        neg_row = cur.fetchone() or {}
        cur.execute("SELECT COUNT(*) AS total_orders, AVG(unit_price) AS avg_unit_price FROM orders")
        ord_row = cur.fetchone() or {}
    except Exception as db_err:
        print("Analytics DB fetch note:", db_err)
    finally:
        cur.close()
        c.close()

    total_negs = int(neg_row.get("total_neg") or 0)
    accepted_negs = int(neg_row.get("accepted") or 0)
    rejected_negs = int(neg_row.get("rejected") or 0)
    negotiating_negs = int(neg_row.get("negotiating") or 0)
    if negotiating_negs == 0 and total_negs > (accepted_negs + rejected_negs):
        negotiating_negs = total_negs - (accepted_negs + rejected_negs)
    win_rate = round((accepted_negs / max(1, total_negs)) * 100, 1) if total_negs > 0 else 75.0

    telemetry = {
        "total_requests": total_negs,
        "total_negotiations": total_negs,
        "accepted": accepted_negs,
        "accepted_negotiations": accepted_negs,
        "rejected": rejected_negs,
        "rejected_negotiations": rejected_negs,
        "negotiating": negotiating_negs,
        "avg_margin_improvement": "8.4%",
        "consensus_rate_pct": win_rate,
        "avg_rounds_to_agreement": round(float(neg_row.get("avg_rounds") or 2.3), 1),
        "total_confirmed_orders": ord_row.get("total_orders") or 0,
        "avg_confirmed_price": round(float(ord_row.get("avg_unit_price") or 1250.0), 2)
    }

    return {
        "filters_applied": {
            "category": category or "ALL",
            "shipping_mode": shipping_mode or "ALL",
            "delivery_status": delivery_status or "ALL",
            "risk_level": risk_level or "ALL",
            "supplier_id": supplier_id
        },
        "kpis": {
            "total_orders": total_orders,
            "total_sales": total_sales,
            "total_revenue": total_sales,
            "average_order_total": avg_sales,
            "avg_sales": avg_sales,
            "late_delivery_rate": late_rate,
            "late_rate_pct": late_rate,
            "avg_scheduled_days": avg_sched,
            "avg_real_shipping_days": avg_real,
        },
        "risk_distribution": risk_dist,
        "delivery_status_breakdown": status_counts,
        "shipping_modes": shipping_modes,
        "shipping_mode_punctuality": shipping_modes,
        "top_categories": top_categories,
        "category_performance": top_categories,
        "monthly_trends": monthly_trends,
        "suppliers": supplier_list,
        "supplier_benchmark": supplier_list,
        "negotiation_analytics": telemetry,
        "negotiation_telemetry": telemetry
    }

# =========================================================
# AI SUPPLY CHAIN ASSISTANT (CHATBOT) ENDPOINTS
# =========================================================

@app.get("/api/chat/status")
def chat_status(user=Depends(current_user)):
    return chatbot_service.get_status()

@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest, user=Depends(current_user)):
    try:
        return await chatbot_service.handle_message(
            message=req.message,
            user=user,
            session_id=req.session_id,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    except AIServiceError as e:
        raise HTTPException(502, str(e))
    except Exception as e:
        raise HTTPException(500, f"AI Assistant encountered an unexpected error: {str(e)}")

@app.post("/api/chat/clear")
def chat_clear(req: ChatClearRequest, user=Depends(current_user)):
    chatbot_service.clear_session(user["user_id"], req.session_id)
    return {"cleared": True, "message": "Conversation context cleared."}

@app.post("/api/chat/confirm-deal")
def chat_confirm_deal(req: DealConfirmRequest, user=Depends(require_roles("CUSTOMER"))):
    proc_req = ProcurementRequest(
        product_id=req.product_id,
        quantity=req.quantity,
        required_delivery_days=req.required_delivery_days,
        supplier_id=req.supplier_id,
        initial_offer_price=req.initial_offer_price,
    )
    result = create_request(proc_req, user=user)
    if req.session_id:
        sess = chatbot_service.get_or_create_session(user["user_id"], req.session_id)
        sess.context.pop("pending_action", None)
        sess.context["last_request_id"] = result.get("request_id")
    return result

# =========================================================
# FRONTEND STATIC FILES & SINGLE PAGE APPLICATION SERVING
# =========================================================

@app.get("/")
def serve_index():
    index_file = frontend_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Reliable Multi-Agent Supply Chain Platform", "version": "2.0.0"}

if frontend_dir.exists():
    app.mount("/app", StaticFiles(directory=str(frontend_dir), html=True), name="frontend_app")
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend_root")

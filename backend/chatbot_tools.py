"""
Controlled, parameterized backend tool functions for the AI Supply Chain Assistant.
Reuses existing agents, ML models, and verified MySQL table schemas in `supply_chain_ai`.
Never executes arbitrary SQL and never fabricates data.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Optional
import json
import math
import re

from backend.config import conn


CATEGORY_SYNONYMS = {
    "mens wear": ["men's clothing", "men's footwear", "men's golf clubs"],
    "mens wears": ["men's clothing", "men's footwear", "men's golf clubs"],
    "men wear": ["men's clothing", "men's footwear", "men's golf clubs"],
    "menswear": ["men's clothing", "men's footwear", "men's golf clubs"],
    "mens clothing": ["men's clothing", "men's footwear"],
    "mens footwear": ["men's footwear", "golf shoes"],
    "womens wear": ["women's apparel", "women's clothing", "girls' apparel"],
    "womens wears": ["women's apparel", "women's clothing", "girls' apparel"],
    "women wear": ["women's apparel", "women's clothing"],
    "womenswear": ["women's apparel", "women's clothing"],
    "apparel": ["women's apparel", "girls' apparel", "golf apparel", "men's clothing", "women's clothing"],
    "clothing": ["men's clothing", "women's clothing", "children's clothing", "women's apparel", "girls' apparel"],
    "fitness": ["fitness accessories", "cardio equipment", "strength training", "cleats"],
    "gym": ["fitness accessories", "cardio equipment", "strength training"],
    "workout": ["fitness accessories", "cardio equipment", "strength training"],
    "cardio": ["cardio equipment"],
    "sports": ["sporting goods", "shop by sport", "water sports", "baseball & softball", "basketball", "hockey"],
    "sport": ["sporting goods", "shop by sport", "water sports"],
    "golf": ["golf balls", "golf gloves", "golf apparel", "golf shoes", "golf bags & carts", "men's golf clubs", "women's golf clubs", "kids' golf clubs"],
    "electronics": ["electronics", "consumer electronics", "computers", "cameras"],
    "electronic": ["electronics", "consumer electronics"],
    "electrical": ["electrical"],
    "machinery": ["machinery"],
    "materials": ["materials"],
    "footwear": ["men's footwear", "golf shoes"],
    "shoes": ["men's footwear", "golf shoes"],
}

STOPWORDS = {
    "product", "products", "item", "items", "goods", "category", "type", "kind",
    "best", "top", "good", "reliable", "supplier", "suppliers", "vendor", "vendors",
    "find", "show", "give", "me", "for", "of", "the", "a", "an", "in", "with",
}


def _norm_text(text: str) -> str:
    s = str(text or "").lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9\s&]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _to_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        f = float(val)
        return default if math.isnan(f) else f
    except Exception:
        return default


def _to_int(val: Any, default: Optional[int] = None) -> Optional[int]:
    if val is None:
        return default
    try:
        return int(val)
    except Exception:
        return default


class SupplyChainChatbotTools:
    """Executes verified, role-aware supply chain queries and ML/agent calls."""

    def __init__(self, orchestrator: Any, get_dataco_fn: Callable[[], Any]):
        self.orchestrator = orchestrator
        self.get_dataco_fn = get_dataco_fn

    # ---------------------------------------------------------
    # PRODUCT RESOLUTION & CATALOG
    # ---------------------------------------------------------

    def _resolve_product_and_category(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
    ) -> dict[str, Any]:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            base_sql = """
                SELECT p.product_id, p.product_name, p.category, p.unit_cost, p.safety_stock,
                       COALESCE(i.current_quantity, i.quantity, 0) AS current_quantity,
                       COALESCE(i.reserved_quantity, 0) AS reserved_quantity
                FROM products p
                LEFT JOIN inventory i ON i.product_id = p.product_id
            """
            if product_id is not None:
                cur.execute(base_sql + " WHERE p.product_id = %s LIMIT 1", (int(product_id),))
                row = cur.fetchone()
                if row:
                    p = self._enrich_product_row(row)
                    return {
                        "found": True,
                        "match_type": "product_id",
                        "primary_product": p,
                        "matching_products": [p],
                        "matched_categories": [p["category"]] if p.get("category") else [],
                    }

            if not product_query or not str(product_query).strip():
                return {"found": False, "matching_products": [], "matched_categories": []}

            raw_q = str(product_query).strip()
            norm_q = _norm_text(raw_q)
            tokens = [t for t in norm_q.split() if t not in STOPWORDS and len(t) >= 2]
            clean_phrase = " ".join(tokens) if tokens else norm_q

            # 1. Exact product name match
            cur.execute(base_sql + " WHERE LOWER(p.product_name) = LOWER(%s) LIMIT 1", (raw_q,))
            row = cur.fetchone()
            if row:
                p = self._enrich_product_row(row)
                return {
                    "found": True,
                    "match_type": "exact_product",
                    "primary_product": p,
                    "matching_products": [p],
                    "matched_categories": [p["category"]] if p.get("category") else [],
                }

            # 2. Substring product name match
            cur.execute(
                base_sql + " WHERE LOWER(p.product_name) LIKE LOWER(%s) ORDER BY p.product_id ASC LIMIT 6",
                (f"%{raw_q}%",),
            )
            rows = cur.fetchall()
            if rows:
                prods = [self._enrich_product_row(r) for r in rows]
                cats = list(dict.fromkeys(p["category"] for p in prods if p.get("category")))
                return {
                    "found": True,
                    "match_type": "product_substring",
                    "primary_product": prods[0],
                    "matching_products": prods,
                    "matched_categories": cats,
                }

            # 3. Synonym & normalized category matching across all products
            cur.execute(base_sql + " ORDER BY p.product_id ASC")
            all_rows = cur.fetchall()

            target_cats: list[str] = []
            for syn_key, syn_cats in CATEGORY_SYNONYMS.items():
                if (
                    syn_key == clean_phrase
                    or re.search(rf"\b{re.escape(syn_key)}\b", norm_q)
                    or (len(clean_phrase) >= 4 and re.search(rf"\b{re.escape(clean_phrase)}\b", syn_key))
                ):
                    for sc in syn_cats:
                        if sc not in target_cats:
                            target_cats.append(sc)

            # Also check singularized tokens against category names & product names
            expanded_tokens: list[str] = []
            for t in tokens:
                expanded_tokens.append(t)
                if len(t) > 3 and t.endswith("s"):
                    expanded_tokens.append(t[:-1])
                if t in {"wear", "wears", "garment", "garments", "clothes"}:
                    expanded_tokens.extend(["clothing", "apparel", "footwear"])

            cat_matches = []
            for r in all_rows:
                cat_norm = _norm_text(r.get("category") or "")
                if target_cats and any(tc == cat_norm or tc.replace("'", "") == cat_norm for tc in target_cats):
                    cat_matches.append(r)

            if not cat_matches and clean_phrase:
                for r in all_rows:
                    cat_norm = _norm_text(r.get("category") or "")
                    if clean_phrase in cat_norm or (expanded_tokens and any(tok in cat_norm for tok in expanded_tokens if len(tok) >= 3)):
                        cat_matches.append(r)

            if cat_matches:
                prods = [self._enrich_product_row(r) for r in cat_matches[:8]]
                cats = list(dict.fromkeys(self._enrich_product_row(r)["category"] for r in cat_matches if r.get("category")))
                return {
                    "found": True,
                    "match_type": "category",
                    "primary_product": prods[0],
                    "matching_products": prods,
                    "matched_categories": cats,
                }

            # 4. Token-level fuzzy match across product names
            if expanded_tokens:
                scored_rows = []
                for r in all_rows:
                    pname_norm = _norm_text(r.get("product_name") or "")
                    cat_norm = _norm_text(r.get("category") or "")
                    hits = sum(1 for tok in set(expanded_tokens) if len(tok) >= 3 and (tok in pname_norm or tok in cat_norm))
                    if hits > 0:
                        scored_rows.append((hits, r))
                if scored_rows:
                    scored_rows.sort(key=lambda x: (-x[0], x[1]["product_id"]))
                    prods = [self._enrich_product_row(r) for _, r in scored_rows[:6]]
                    cats = list(dict.fromkeys(p["category"] for p in prods if p.get("category")))
                    return {
                        "found": True,
                        "match_type": "fuzzy",
                        "primary_product": prods[0],
                        "matching_products": prods,
                        "matched_categories": cats,
                    }

            return {"found": False, "matching_products": [], "matched_categories": []}
        finally:
            cur.close()
            c.close()

    def _resolve_product(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
    ) -> Optional[dict]:
        res = self._resolve_product_and_category(product_query=product_query, product_id=product_id)
        return res.get("primary_product") if res.get("found") else None

    def _enrich_product_row(self, row: dict) -> dict:
        curr = _to_int(row.get("current_quantity"), 0) or 0
        resv = _to_int(row.get("reserved_quantity"), 0) or 0
        avail = max(0, curr - resv)
        safety = _to_int(row.get("safety_stock"), 0) or 0
        if avail <= 0:
            stock_status = "OUT_OF_STOCK"
        elif avail < safety:
            stock_status = "LOW_STOCK"
        elif avail <= safety * 1.5:
            stock_status = "ADEQUATE"
        elif safety > 0 and avail > safety * 2.5:
            stock_status = "EXCESS"
        else:
            stock_status = "HEALTHY"

        return {
            "product_id": int(row["product_id"]),
            "product_name": row["product_name"],
            "category": row.get("category"),
            "unit_cost": round(_to_float(row.get("unit_cost"), 0.0) or 0.0, 2),
            "safety_stock": safety,
            "current_quantity": curr,
            "reserved_quantity": resv,
            "available_quantity": avail,
            "stock_status": stock_status,
        }

    def get_product_details(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
        limit: int = 12,
    ) -> dict:
        if product_id is not None or (product_query and str(product_query).strip()):
            prod = self._resolve_product(product_query=product_query, product_id=product_id)
            if not prod:
                return {
                    "found": False,
                    "query": product_query or product_id,
                    "message": f"No matching product found for '{product_query or product_id}' in the catalog.",
                    "sample_products": self._list_featured_products(limit=8),
                }
            return {"found": True, "product": prod}

        return {
            "found": True,
            "products": self._list_featured_products(limit=limit),
        }

    def _list_featured_products(self, limit: int = 12) -> list[dict]:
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
                ORDER BY (p.safety_stock > 0) DESC, p.product_id ASC
                LIMIT %s
                """,
                (max(1, min(int(limit), 50)),),
            )
            return [self._enrich_product_row(r) for r in cur.fetchall()]
        finally:
            cur.close()
            c.close()

    # ---------------------------------------------------------
    # INVENTORY MANAGEMENT
    # ---------------------------------------------------------

    def get_inventory(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
        status_filter: Optional[str] = None,
        required_quantity: Optional[int] = None,
        limit: int = 15,
    ) -> dict:
        if product_id is not None or (product_query and str(product_query).strip()):
            prod = self._resolve_product(product_query=product_query, product_id=product_id)
            if not prod:
                return {
                    "found": False,
                    "message": f"Product '{product_query or product_id}' was not found in the database.",
                    "available_products": [p["product_name"] for p in self._list_featured_products(8)],
                }

            inv_eval = None
            if required_quantity and int(required_quantity) > 0:
                inv_eval = self.orchestrator.inventory_agent.evaluate_inventory_for_order(
                    product_id=prod["product_id"],
                    order_quantity=int(required_quantity),
                )
            else:
                inv_eval = self.orchestrator.inventory_agent.get_product_inventory(prod["product_id"])

            demand_info = None
            try:
                demand_info = self.orchestrator.demand_agent.forecast_demand(
                    product_id=prod["product_id"],
                    product_name=prod["product_name"],
                    category=prod.get("category"),
                )
            except Exception:
                demand_info = None

            return {
                "found": True,
                "product": prod,
                "inventory_evaluation": inv_eval,
                "demand_context": demand_info,
            }

        # Catalog-wide inventory scan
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
                ORDER BY p.product_id ASC
                """
            )
            all_items = [self._enrich_product_row(r) for r in cur.fetchall()]
        finally:
            cur.close()
            c.close()

        low_or_stockout = [
            it for it in all_items if it["stock_status"] in {"OUT_OF_STOCK", "LOW_STOCK"}
        ]
        excess_items = [
            it for it in all_items if it["stock_status"] == "EXCESS" or (it["safety_stock"] == 0 and it["available_quantity"] >= 300)
        ]

        sf = (status_filter or "").strip().upper()
        if sf in {"LOW", "LOW_STOCK", "STOCKOUT", "OUT_OF_STOCK"}:
            selected = low_or_stockout[:limit]
        elif sf in {"EXCESS", "OVERSTOCK"}:
            selected = excess_items[:limit]
        else:
            # Prioritize industrial items with defined safety stock, then low stock
            selected = sorted(
                all_items,
                key=lambda x: (
                    0 if x["stock_status"] in {"OUT_OF_STOCK", "LOW_STOCK"} else 1,
                    0 if x["safety_stock"] > 0 else 1,
                    x["available_quantity"],
                ),
            )[:limit]

        return {
            "found": True,
            "total_catalog_products": len(all_items),
            "low_or_stockout_count": len(low_or_stockout),
            "excess_stock_count": len(excess_items),
            "low_stock_items": low_or_stockout[:limit],
            "excess_stock_items": excess_items[:10],
            "items": selected,
        }

    # ---------------------------------------------------------
    # SUPPLIER DATA & AGGREGATED PERFORMANCE
    # ---------------------------------------------------------

    def _fetch_suppliers_with_performance(self, active_only: bool = True) -> list[dict]:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            where = "WHERE s.status = 'ACTIVE'" if active_only else ""
            cur.execute(
                f"""
                SELECT s.supplier_id, s.supplier_name, s.location, s.reliability_score,
                       s.average_lead_time, s.capacity, s.risk_score, s.status,
                       COUNT(sp.performance_id) AS historical_records,
                       AVG(sp.promised_days) AS avg_promised_days,
                       AVG(sp.actual_days) AS avg_actual_days,
                       AVG(sp.quality_score) AS avg_quality_score,
                       AVG(sp.delay_flag) AS avg_delay_flag,
                       SUM(sp.delivered_quantity) AS total_delivered_qty,
                       SUM(sp.promised_quantity) AS total_promised_qty
                FROM suppliers s
                LEFT JOIN supplier_performance sp ON sp.supplier_id = s.supplier_id
                {where}
                GROUP BY s.supplier_id, s.supplier_name, s.location, s.reliability_score,
                         s.average_lead_time, s.capacity, s.risk_score, s.status
                ORDER BY s.supplier_id ASC
                """
            )
            rows = cur.fetchall()
            out = []
            for r in rows:
                hist = _to_int(r.get("historical_records"), 0) or 0
                promised_qty = _to_float(r.get("total_promised_qty"), 0.0) or 0.0
                delivered_qty = _to_float(r.get("total_delivered_qty"), 0.0) or 0.0
                fulfill_rate = round((delivered_qty / promised_qty) * 100.0, 2) if promised_qty > 0 else None
                delay_flag = _to_float(r.get("avg_delay_flag"), None)
                delay_rate_pct = round(delay_flag * 100.0, 2) if delay_flag is not None and hist > 0 else None
                avg_actual = _to_float(r.get("avg_actual_days"), None)
                avg_qual = _to_float(r.get("avg_quality_score"), None)
                out.append(
                    {
                        "supplier_id": int(r["supplier_id"]),
                        "supplier_name": r["supplier_name"],
                        "location": r.get("location") or "Unknown",
                        "reliability_score": round(_to_float(r.get("reliability_score"), 0.0) or 0.0, 2),
                        "average_lead_time": round(_to_float(r.get("average_lead_time"), 0.0) or 0.0, 2),
                        "capacity": _to_int(r.get("capacity"), 0) or 0,
                        "configured_risk_score": round(_to_float(r.get("risk_score"), 0.0) or 0.0, 4),
                        "status": r.get("status") or "ACTIVE",
                        "historical_records": hist,
                        "average_promised_days": round(_to_float(r.get("avg_promised_days"), 0.0) or 0.0, 2) if hist > 0 else None,
                        "average_actual_days": round(avg_actual, 2) if avg_actual is not None and hist > 0 else None,
                        "average_quality_score": round(avg_qual, 2) if avg_qual is not None and hist > 0 else None,
                        "delay_rate_pct": delay_rate_pct,
                        "quantity_fulfillment_rate_pct": fulfill_rate,
                    }
                )
            return out
        finally:
            cur.close()
            c.close()

    def get_suppliers(
        self,
        sort_by: str = "reliability",
        high_risk_only: bool = False,
        search: Optional[str] = None,
        limit: int = 10,
    ) -> dict:
        suppliers = self._fetch_suppliers_with_performance(active_only=True)
        if search and str(search).strip():
            q = str(search).strip().lower()
            suppliers = [
                s for s in suppliers
                if q in s["supplier_name"].lower() or q in str(s["location"]).lower()
            ]
        if high_risk_only:
            suppliers = [
                s for s in suppliers
                if s["configured_risk_score"] >= 0.20
                or (s["delay_rate_pct"] is not None and s["delay_rate_pct"] >= 20.0)
                or s["reliability_score"] < 85.0
            ]

        sb = (sort_by or "reliability").lower()
        if sb in {"risk", "highest_risk", "delay"}:
            suppliers.sort(
                key=lambda s: (s["configured_risk_score"], s["delay_rate_pct"] or 0.0),
                reverse=True,
            )
        elif sb in {"lead_time", "fastest", "speed"}:
            suppliers.sort(key=lambda s: s["average_lead_time"])
        elif sb in {"capacity"}:
            suppliers.sort(key=lambda s: s["capacity"], reverse=True)
        else:
            suppliers.sort(
                key=lambda s: (s["reliability_score"], -(s["configured_risk_score"])),
                reverse=True,
            )

        lim = max(1, min(int(limit), 25))
        return {
            "total_matching_suppliers": len(suppliers),
            "suppliers": suppliers[:lim],
        }

    def get_supplier_performance(
        self,
        supplier_query: Optional[str] = None,
        supplier_id: Optional[int] = None,
    ) -> dict:
        suppliers = self._fetch_suppliers_with_performance(active_only=False)
        match = None
        if supplier_id is not None:
            match = next((s for s in suppliers if s["supplier_id"] == int(supplier_id)), None)
        elif supplier_query and str(supplier_query).strip():
            q = str(supplier_query).strip().lower()
            match = next((s for s in suppliers if s["supplier_name"].lower() == q), None)
            if not match:
                match = next((s for s in suppliers if q in s["supplier_name"].lower()), None)
        if not match:
            return {
                "found": False,
                "message": f"Supplier '{supplier_query or supplier_id}' not found.",
            }
        return {"found": True, "supplier": match}

    # ---------------------------------------------------------
    # INTELLIGENT SUPPLIER RECOMMENDATION (TOP 3 COMPARISON)
    # ---------------------------------------------------------

    def _find_dataco_row_for_product(self, product_name: str, category: Optional[str] = None):
        df = self.get_dataco_fn()
        if df is None or df.empty:
            return None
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

    def _fetch_category_order_stats(self, categories: list[str]) -> dict[str, Any]:
        if not categories:
            return {"total_orders": 0, "supplier_records": []}
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            placeholders = ", ".join(["%s"] * len(categories))
            cur.execute(
                f"""
                SELECT COUNT(*) AS total_orders,
                       ROUND(AVG(CASE WHEN o.actual_delivery_date > o.expected_delivery_date THEN 1 ELSE 0 END) * 100, 1) AS late_rate_pct,
                       ROUND(AVG(DATEDIFF(o.actual_delivery_date, o.expected_delivery_date)), 2) AS avg_delay_days
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                WHERE p.category IN ({placeholders})
                """,
                tuple(categories),
            )
            agg = cur.fetchone() or {}

            cur.execute(
                f"""
                SELECT o.supplier_id, s.supplier_name, s.location, s.reliability_score, s.average_lead_time,
                       s.capacity, s.risk_score, COUNT(*) AS order_count,
                       ROUND(AVG(CASE WHEN o.actual_delivery_date > o.expected_delivery_date THEN 1 ELSE 0 END) * 100, 1) AS category_late_rate_pct,
                       ROUND(AVG(COALESCE(o.unit_price, o.offered_price)), 2) AS avg_order_price
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                JOIN suppliers s ON s.supplier_id = o.supplier_id
                WHERE p.category IN ({placeholders}) AND s.status = 'ACTIVE'
                GROUP BY o.supplier_id, s.supplier_name, s.location, s.reliability_score,
                         s.average_lead_time, s.capacity, s.risk_score
                HAVING COUNT(*) >= 1
                ORDER BY category_late_rate_pct ASC, order_count DESC
                """,
                tuple(categories),
            )
            sup_rows = []
            for r in cur.fetchall():
                sup_rows.append(
                    {
                        "supplier_id": int(r["supplier_id"]),
                        "supplier_name": r["supplier_name"],
                        "location": r.get("location") or "Unknown",
                        "reliability_score": _to_float(r.get("reliability_score"), 0.0),
                        "average_lead_time": _to_float(r.get("average_lead_time"), 0.0),
                        "capacity": _to_int(r.get("capacity"), 0),
                        "order_count": _to_int(r.get("order_count"), 0),
                        "category_late_rate_pct": _to_float(r.get("category_late_rate_pct"), None),
                        "avg_order_price": _to_float(r.get("avg_order_price"), None),
                    }
                )
            return {
                "total_orders": _to_int(agg.get("total_orders"), 0) or 0,
                "late_rate_pct": _to_float(agg.get("late_rate_pct"), None),
                "avg_delay_days": _to_float(agg.get("avg_delay_days"), None),
                "supplier_records": sup_rows,
            }
        finally:
            cur.close()
            c.close()

    def compare_suppliers(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
        quantity: Optional[int] = None,
        required_delivery_days: Optional[int] = None,
        max_budget_per_unit: Optional[float] = None,
        location_query: Optional[str] = None,
        top_n: int = 3,
    ) -> dict:
        prod = None
        match_info = {"found": False, "matching_products": [], "matched_categories": [], "match_type": None}
        if product_id is not None or (product_query and str(product_query).strip()):
            match_info = self._resolve_product_and_category(product_query=product_query, product_id=product_id)
            if not match_info.get("found"):
                return {
                    "found": False,
                    "message": f"Product or category '{product_query or product_id}' not found in catalog.",
                    "sample_products": [p["product_name"] for p in self._list_featured_products(8)],
                }
            prod = match_info["primary_product"]

        qty = int(quantity) if quantity and int(quantity) > 0 else 100
        req_days = int(required_delivery_days) if required_delivery_days and int(required_delivery_days) > 0 else 7

        matched_categories = match_info.get("matched_categories") or []
        matching_products = match_info.get("matching_products") or []
        category_stats = self._fetch_category_order_stats(matched_categories) if matched_categories else {"total_orders": 0, "supplier_records": []}
        cat_sup_map = {r["supplier_id"]: r for r in category_stats.get("supplier_records", [])}

        # ML Delivery Risk from RiskAgent when product is available
        ml_delivery_risk = None
        if prod:
            try:
                row = self._find_dataco_row_for_product(prod["product_name"], prod.get("category"))
                if row is not None:
                    order_data = self.orchestrator.prepare_order(row)
                    order_data["Order Item Quantity"] = qty
                    order_data["Days for shipment (scheduled)"] = req_days
                    ml_delivery_risk = self.orchestrator.risk_agent.predict_risk(order_data)
            except Exception:
                ml_delivery_risk = None

        suppliers = self._fetch_suppliers_with_performance(active_only=True)
        if location_query and str(location_query).strip():
            lq = str(location_query).strip().lower()
            loc_filtered = [s for s in suppliers if lq in str(s.get("location") or "").lower()]
            if loc_filtered:
                suppliers = loc_filtered

        # Reference unit cost (product cost, or category average if matched multiple products)
        ref_unit_cost = None
        if prod:
            if match_info.get("match_type") == "category" and len(matching_products) > 1:
                ref_unit_cost = round(sum(p["unit_cost"] for p in matching_products) / len(matching_products), 2)
            else:
                ref_unit_cost = prod["unit_cost"]

        evaluated = []

        for s in suppliers:
            hist_delay = (s["delay_rate_pct"] / 100.0) if s["delay_rate_pct"] is not None else s["configured_risk_score"]
            avg_actual_days = s["average_actual_days"] if s["average_actual_days"] is not None else s["average_lead_time"]
            avg_qual = s["average_quality_score"] if s["average_quality_score"] is not None else 88.0
            cap = s["capacity"]

            # Use same risk formula as SupplierAgent.calculate_supplier_risk
            rel_risk = 1.0 - (s["reliability_score"] / 100.0)
            delivery_ratio = min(avg_actual_days / req_days, 1.0) if req_days > 0 else 0.0
            if cap <= 0 or qty > cap:
                cap_risk = 1.0
            else:
                cap_risk = min(qty / cap, 1.0)

            sup_risk = (
                0.35 * hist_delay
                + 0.20 * s["configured_risk_score"]
                + 0.20 * rel_risk
                + 0.15 * delivery_ratio
                + 0.10 * cap_risk
            )
            sup_risk = round(min(max(sup_risk, 0.0), 1.0), 4)
            risk_level = "LOW" if sup_risk < 0.30 else ("MEDIUM" if sup_risk < 0.60 else "HIGH")

            cap_ok = qty <= cap
            deliv_ok = avg_actual_days <= req_days
            feasible = cap_ok and deliv_ok

            # Estimated cost using NegotiationAgent's rule-based supplier pricing model
            est_unit_cost = None
            est_total_cost = None
            if ref_unit_cost is not None:
                est_unit_cost = self.orchestrator.negotiation_agent.calculate_supplier_required_price(
                    {"unit_cost": ref_unit_cost},
                    {"risk_score": s["configured_risk_score"], "average_lead_time": s["average_lead_time"]},
                    req_days,
                )
                est_total_cost = round(est_unit_cost * qty, 2)

            # Balanced AI Fit Score (0 - 100): Reliability 30%, Lead Time 25%, Risk 25%, Capacity 10%, Quality 10%
            rel_pts = min(30.0, max(0.0, (s["reliability_score"] / 100.0) * 30.0))
            lt = s["average_lead_time"]
            if lt <= req_days:
                lt_pts = min(25.0, 20.0 + min(5.0, (req_days - lt) * 1.5))
            else:
                lt_pts = max(0.0, 15.0 - ((lt - req_days) * 4.0))
            risk_pts = min(25.0, max(0.0, (1.0 - sup_risk) * 25.0))
            cap_pts = 10.0 if cap >= qty * 2 else (7.0 if cap >= qty else 0.0)
            qual_pts = min(10.0, max(0.0, (avg_qual / 100.0) * 10.0))

            cat_rec = cat_sup_map.get(s["supplier_id"])
            cat_bonus = 0.0
            if feasible and cat_rec and (cat_rec.get("order_count") or 0) >= 10:
                cat_on_time = max(0.0, 1.0 - ((cat_rec.get("category_late_rate_pct") or 55.0) / 100.0))
                vol_weight = min(1.0, math.log10(max(10, cat_rec["order_count"])) / 3.5)
                cat_bonus = round(10.0 * (0.55 * cat_on_time + 0.45 * vol_weight), 1)

            fit_score = round(min(99.5, rel_pts + lt_pts + risk_pts + cap_pts + qual_pts + cat_bonus), 1)
            if not cap_ok:
                fit_score = min(fit_score, 35.0)
            elif not feasible:
                fit_score = min(fit_score, 55.0)

            if max_budget_per_unit is not None and est_unit_cost is not None and est_unit_cost > float(max_budget_per_unit):
                fit_score = round(max(0.0, fit_score - 10.0), 1)

            min_expedite_days = self.orchestrator.negotiation_agent.get_supplier_minimum_delivery(
                {"average_lead_time": s["average_lead_time"]}
            )

            reasons = []
            reasons.append(f"{s['reliability_score']}% reliability")
            reasons.append(f"{s['average_lead_time']}d avg lead time (actual {avg_actual_days}d)")
            if s["delay_rate_pct"] is not None:
                reasons.append(f"{s['delay_rate_pct']}% overall delay rate")
            if cat_rec and cat_rec.get("order_count"):
                reasons.append(f"{cat_rec['order_count']:,} category orders ({cat_rec['category_late_rate_pct']}% late)")
            if cap_ok:
                reasons.append(f"capacity {cap:,} covers {qty:,} units")
            else:
                reasons.append(f"capacity {cap:,} < requested {qty:,}")
            if not deliv_ok:
                reasons.append(f"requires negotiation/expedite (min ~{min_expedite_days}d)")

            evaluated.append(
                {
                    "supplier_id": s["supplier_id"],
                    "supplier_name": s["supplier_name"],
                    "location": s["location"],
                    "capacity": cap,
                    "warehouse_available_quantity": prod["available_quantity"] if prod else None,
                    "estimated_unit_cost": est_unit_cost,
                    "estimated_total_cost": est_total_cost,
                    "reliability_score": s["reliability_score"],
                    "average_lead_time": s["average_lead_time"],
                    "average_actual_days": avg_actual_days,
                    "minimum_expedite_days": min_expedite_days,
                    "delay_rate_pct": s["delay_rate_pct"],
                    "average_quality_score": avg_qual,
                    "quantity_fulfillment_rate_pct": s["quantity_fulfillment_rate_pct"],
                    "category_order_count": cat_rec.get("order_count") if cat_rec else 0,
                    "category_late_rate_pct": cat_rec.get("category_late_rate_pct") if cat_rec else None,
                    "supplier_risk_score": sup_risk,
                    "risk_level": risk_level,
                    "feasible": feasible,
                    "capacity_available": cap_ok,
                    "delivery_capable": deliv_ok,
                    "ai_fit_score": fit_score,
                    "recommendation_reason": "; ".join(reasons),
                }
            )

        evaluated.sort(
            key=lambda x: (
                x["feasible"],
                x["ai_fit_score"],
                x["reliability_score"],
                -(x["supplier_risk_score"]),
            ),
            reverse=True,
        )

        top_k = evaluated[: max(1, min(int(top_n), 5))]
        best = top_k[0] if top_k else None
        alternatives = top_k[1:] if len(top_k) > 1 else []

        comparison_summary = None
        if best and alternatives:
            alt = alternatives[0]
            comparison_summary = (
                f"{best['supplier_name']} (AI Fit {best['ai_fit_score']}/100) outperforms "
                f"{alt['supplier_name']} ({alt['ai_fit_score']}/100) by balancing "
                f"{best['reliability_score']}% vs {alt['reliability_score']}% reliability, "
                f"{round(best['supplier_risk_score']*100, 1)}% vs {round(alt['supplier_risk_score']*100, 1)}% risk, "
                f"and {best['average_lead_time']}d vs {alt['average_lead_time']}d lead time"
            )
            if best["estimated_unit_cost"] is not None and alt["estimated_unit_cost"] is not None:
                comparison_summary += (
                    f" (est. ₹{best['estimated_unit_cost']:,.2f}/unit vs ₹{alt['estimated_unit_cost']:,.2f}/unit)."
                )
            else:
                comparison_summary += "."

        return {
            "found": True,
            "match_type": match_info.get("match_type"),
            "product": prod,
            "matching_products": matching_products,
            "matched_categories": matched_categories,
            "category_order_stats": {
                "total_orders": category_stats.get("total_orders", 0),
                "late_rate_pct": category_stats.get("late_rate_pct"),
                "avg_delay_days": category_stats.get("avg_delay_days"),
                "category_historical_leaders": category_stats.get("supplier_records", [])[:3],
            },
            "location_filter": location_query,
            "quantity_requested": qty,
            "required_delivery_days": req_days,
            "quantity_was_defaulted": quantity is None,
            "delivery_days_was_defaulted": required_delivery_days is None,
            "ml_delivery_risk": ml_delivery_risk,
            "feasible_count": sum(1 for x in evaluated if x["feasible"]),
            "total_evaluated": len(evaluated),
            "top_suppliers": top_k,
            "recommended_supplier": best,
            "comparison_summary": comparison_summary,
        }

    # ---------------------------------------------------------
    # RISK ANALYSIS & SUPPLIER FAILURE MITIGATION
    # ---------------------------------------------------------

    def get_risk_predictions(
        self,
        product_query: Optional[str] = None,
        quantity: Optional[int] = None,
        required_delivery_days: Optional[int] = None,
        high_risk_only: bool = False,
        supplier_query: Optional[str] = None,
        user: Optional[dict] = None,
    ) -> dict:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            # 1. Existing risk_predictions table (actual DB schema: risk_id, supplier_id, order_id, delay_probability, disruption_probability, overall_risk_score, risk_level, prediction_time)
            cur.execute(
                """
                SELECT rp.risk_id, rp.supplier_id, rp.order_id, rp.delay_probability,
                       rp.disruption_probability, rp.overall_risk_score, rp.risk_level, rp.prediction_time,
                       s.supplier_name
                FROM risk_predictions rp
                LEFT JOIN suppliers s ON s.supplier_id = rp.supplier_id
                ORDER BY rp.prediction_time DESC
                LIMIT 10
                """
            )
            saved_risk_rows = cur.fetchall()

            # 2. High-risk procurement requests (role-scoped)
            role = (user or {}).get("role", "ADMIN")
            if role == "CUSTOMER":
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.decision, r.status, s.supplier_name
                    FROM procurement_requests r
                    JOIN customers cu ON cu.customer_id = r.customer_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE cu.user_id = %s
                    ORDER BY COALESCE(r.combined_risk, r.delivery_risk, 0) DESC, r.created_at DESC
                    LIMIT 8
                    """,
                    (user["user_id"],),
                )
            elif role == "SUPPLIER":
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.decision, r.status, s.supplier_name
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE r.selected_supplier_id = %s
                    ORDER BY COALESCE(r.combined_risk, r.delivery_risk, 0) DESC, r.created_at DESC
                    LIMIT 8
                    """,
                    (user["supplier_id"],),
                )
            else:
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.decision, r.status, s.supplier_name
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    ORDER BY COALESCE(r.combined_risk, r.delivery_risk, 0) DESC, r.created_at DESC
                    LIMIT 8
                    """
                )
            req_risks = []
            for r in cur.fetchall():
                del_r = _to_float(r.get("delivery_risk"))
                sup_r = _to_float(r.get("supplier_risk"))
                comb_r = _to_float(r.get("combined_risk"))
                reasons = []
                if del_r is not None and del_r >= 0.60:
                    reasons.append(f"High ML delivery risk ({round(del_r*100, 1)}%)")
                if sup_r is not None and sup_r >= 0.25:
                    reasons.append(f"Elevated supplier risk ({round(sup_r*100, 1)}%)")
                if r.get("status") in {"REJECTED", "FAILED"}:
                    reasons.append(f"Deal {r['status'].lower()}")
                if not reasons and comb_r is not None and comb_r >= 0.40:
                    reasons.append(f"Moderate/elevated combined risk ({round(comb_r*100, 1)}%)")
                req_risks.append(
                    {
                        "request_id": r["request_id"],
                        "product_name": r["product_name"],
                        "quantity": r["quantity"],
                        "required_delivery_days": r["required_delivery_days"],
                        "delivery_risk": del_r,
                        "supplier_risk": sup_r,
                        "combined_risk": comb_r,
                        "risk_level": r.get("risk_level"),
                        "decision": r.get("decision"),
                        "status": r.get("status"),
                        "supplier_name": r.get("supplier_name"),
                        "risk_reasons": "; ".join(reasons) if reasons else "Within normal operating risk",
                    }
                )

            risky_deals = [
                rr for rr in req_risks
                if (rr.get("combined_risk") is not None and rr["combined_risk"] >= 0.40)
                or (rr.get("delivery_risk") is not None and rr["delivery_risk"] >= 0.60)
                or rr.get("status") in {"REJECTED", "FAILED"}
            ]

            # 3. Orders delayed or at risk in orders table + highest-risk categories
            cur.execute(
                """
                SELECT COUNT(*) AS delayed_orders
                FROM orders
                WHERE actual_delivery_date IS NOT NULL
                  AND expected_delivery_date IS NOT NULL
                  AND actual_delivery_date > expected_delivery_date
                """
            )
            delayed_orders_count = (cur.fetchone() or {}).get("delayed_orders", 0)

            cur.execute(
                """
                SELECT p.category, COUNT(*) AS order_count,
                       ROUND(AVG(CASE WHEN o.actual_delivery_date > o.expected_delivery_date THEN 1 ELSE 0 END) * 100, 1) AS late_rate_pct
                FROM orders o
                JOIN products p ON p.product_id = o.product_id
                WHERE o.actual_delivery_date IS NOT NULL AND o.expected_delivery_date IS NOT NULL
                GROUP BY p.category
                HAVING COUNT(*) >= 50
                ORDER BY late_rate_pct DESC
                LIMIT 6
                """
            )
            high_risk_categories = [
                {
                    "category": row["category"],
                    "order_count": _to_int(row["order_count"], 0),
                    "late_rate_pct": _to_float(row["late_rate_pct"], 0.0),
                }
                for row in cur.fetchall()
            ]
        finally:
            cur.close()
            c.close()

        # 4. High-risk suppliers from suppliers + supplier_performance
        all_sups = self._fetch_suppliers_with_performance(active_only=True)
        high_risk_sups = [
            s for s in all_sups
            if s["configured_risk_score"] >= 0.20
            or (s["delay_rate_pct"] is not None and s["delay_rate_pct"] >= 20.0)
        ]
        high_risk_sups.sort(
            key=lambda s: (s["configured_risk_score"], s["delay_rate_pct"] or 0.0),
            reverse=True,
        )

        # 5. Live ML Risk Prediction if product specified
        live_ml_risk = None
        if product_query:
            prod = self._resolve_product(product_query=product_query)
            if prod:
                row = self._find_dataco_row_for_product(prod["product_name"], prod.get("category"))
                if row is not None:
                    order_data = self.orchestrator.prepare_order(row)
                    if quantity:
                        order_data["Order Item Quantity"] = int(quantity)
                    if required_delivery_days:
                        order_data["Days for shipment (scheduled)"] = int(required_delivery_days)
                    pred = self.orchestrator.risk_agent.predict_risk(order_data)
                    live_ml_risk = {"product": prod["product_name"], **pred}

        # 6. Backup / mitigation suppliers if supplier failure or mitigation asked
        backup_sups = sorted(
            [s for s in all_sups if s["configured_risk_score"] <= 0.08 and s["reliability_score"] >= 95.0],
            key=lambda s: (-s["reliability_score"], s["average_lead_time"]),
        )[:5]

        target_supplier = None
        if supplier_query:
            sp = self.get_supplier_performance(supplier_query=supplier_query)
            if sp.get("found"):
                target_supplier = sp["supplier"]

        return {
            "saved_risk_predictions_count": len(saved_risk_rows),
            "saved_risk_predictions": saved_risk_rows,
            "procurement_risk_assessments": req_risks,
            "risky_deals": risky_deals,
            "high_risk_categories": high_risk_categories,
            "delayed_historical_orders_count": delayed_orders_count,
            "high_risk_suppliers_count": len(high_risk_sups),
            "high_risk_suppliers": high_risk_sups[:10],
            "live_ml_risk_prediction": live_ml_risk,
            "target_supplier": target_supplier,
            "mitigation_backup_suppliers": backup_sups,
        }

    # ---------------------------------------------------------
    # DEMAND FORECASTING (ML MODEL)
    # ---------------------------------------------------------

    def get_demand_forecast(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
    ) -> dict:
        if product_id is not None or (product_query and str(product_query).strip()):
            prod = self._resolve_product(product_query=product_query, product_id=product_id)
            if not prod:
                return {
                    "found": False,
                    "message": f"Product '{product_query or product_id}' not found in catalog.",
                }
            forecast = self.orchestrator.demand_agent.forecast_demand(
                product_id=prod["product_id"],
                product_name=prod["product_name"],
                category=prod.get("category"),
            )

            # Check actual historical demand from demand_features.csv if present
            actual_recent = None
            df_feat = getattr(self.orchestrator.demand_agent, "df_features", None)
            if df_feat is not None and not df_feat.empty:
                pname_l = prod["product_name"].strip().lower()
                matches = df_feat[df_feat["pname_lower"] == pname_l]
                match_source = "exact_product"
                if matches.empty and prod.get("category") and "Category Name" in df_feat.columns:
                    matches = df_feat[
                        df_feat["Category Name"].astype(str).str.strip().str.lower()
                        == str(prod["category"]).strip().lower()
                    ]
                    match_source = "category_proxy"
                if not matches.empty:
                    tail = matches.tail(14)
                    actual_recent = {
                        "match_source": match_source,
                        "latest_actual_daily_demand": round(float(tail["demand"].iloc[-1]), 2),
                        "avg_last_14_days_demand": round(float(tail["demand"].mean()), 2),
                        "rolling_7_day_mean": round(float(tail["rolling_mean_7"].iloc[-1]), 2),
                        "rolling_28_day_mean": round(float(tail["rolling_mean_28"].iloc[-1]), 2),
                    }

            recommended_buffer = max(
                prod["safety_stock"],
                int(round(forecast["predicted_weekly_demand"] * 1.25)),
            )

            return {
                "found": True,
                "product": prod,
                "forecast": forecast,
                "actual_vs_predicted": actual_recent,
                "recommended_stock_to_maintain": recommended_buffer,
            }

        # Multi-product forecast summary across key industrial & DataCo products
        featured = self._list_featured_products(limit=8)
        forecasts = []
        for p in featured:
            try:
                fc = self.orchestrator.demand_agent.forecast_demand(
                    product_id=p["product_id"],
                    product_name=p["product_name"],
                    category=p.get("category"),
                )
                forecasts.append(
                    {
                        "product_id": p["product_id"],
                        "product_name": p["product_name"],
                        "available_quantity": p["available_quantity"],
                        "safety_stock": p["safety_stock"],
                        **fc,
                    }
                )
            except Exception:
                continue

        forecasts.sort(key=lambda x: x.get("predicted_daily_demand", 0), reverse=True)
        return {
            "found": True,
            "model_name": getattr(self.orchestrator.demand_agent, "model_name", "HistGradientBoostingRegressor"),
            "forecasts": forecasts,
        }

    # ---------------------------------------------------------
    # ORDERS, NEGOTIATIONS & AGENT DECISIONS
    # ---------------------------------------------------------

    def get_orders(
        self,
        limit: int = 8,
        status: Optional[str] = None,
        user: Optional[dict] = None,
    ) -> dict:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            role = (user or {}).get("role", "ADMIN")
            lim = max(1, min(int(limit), 20))
            params: list[Any] = []
            where_clauses = []

            if role == "CUSTOMER":
                where_clauses.append("cu.user_id = %s")
                params.append(user["user_id"])
            elif role == "SUPPLIER":
                where_clauses.append("o.supplier_id = %s")
                params.append(user["supplier_id"])

            if status and str(status).strip():
                where_clauses.append("UPPER(o.status) = UPPER(%s)")
                params.append(str(status).strip())

            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

            cur.execute(
                f"""
                SELECT o.order_id, o.request_id, o.product_id, p.product_name, o.supplier_id, s.supplier_name,
                       o.quantity, o.unit_price, o.offered_price, o.delivery_days,
                       o.expected_delivery_date, o.actual_delivery_date, o.status, o.created_at
                FROM orders o
                LEFT JOIN products p ON p.product_id = o.product_id
                LEFT JOIN suppliers s ON s.supplier_id = o.supplier_id
                LEFT JOIN customers cu ON cu.customer_id = o.customer_id
                {where_sql}
                ORDER BY o.order_id DESC
                LIMIT %s
                """,
                (*params, lim),
            )
            orders = cur.fetchall()

            cur.execute("SELECT status, COUNT(*) AS cnt FROM orders GROUP BY status")
            status_counts = {r["status"]: r["cnt"] for r in cur.fetchall()}

            return {
                "scope_role": role,
                "status_breakdown": status_counts,
                "recent_orders": orders,
            }
        finally:
            cur.close()
            c.close()

    def get_negotiation_status(
        self,
        request_id: Optional[int] = None,
        limit: int = 5,
        user: Optional[dict] = None,
    ) -> dict:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            role = (user or {}).get("role", "ADMIN")
            if request_id is not None:
                cur.execute(
                    """
                    SELECT r.*, p.product_name, p.unit_cost, s.supplier_name, cu.user_id AS customer_user_id
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    LEFT JOIN customers cu ON cu.customer_id = r.customer_id
                    WHERE r.request_id = %s
                    """,
                    (int(request_id),),
                )
                req = cur.fetchone()
                if not req:
                    return {"found": False, "message": f"Request #{request_id} not found."}
                if role == "CUSTOMER" and req.get("customer_user_id") != user["user_id"]:
                    return {"found": False, "message": "Access denied: this negotiation belongs to another customer."}
                if role == "SUPPLIER" and req.get("selected_supplier_id") != user["supplier_id"]:
                    return {"found": False, "message": "Access denied: this negotiation is assigned to another supplier."}

                cur.execute(
                    "SELECT * FROM negotiations WHERE request_id = %s ORDER BY negotiation_id DESC LIMIT 1",
                    (int(request_id),),
                )
                neg = cur.fetchone()

                cur.execute(
                    """
                    SELECT o.offer_id, o.sender_role, o.round_no, o.quantity, o.unit_price,
                           o.delivery_days, o.action, o.reason, o.created_at
                    FROM offers o WHERE o.request_id = %s ORDER BY o.offer_id ASC
                    """,
                    (int(request_id),),
                )
                offers = cur.fetchall()

                messages = []
                if neg:
                    cur.execute(
                        """
                        SELECT sender_type, message_type, quantity, price, delivery_days, message_text, round_no, created_at
                        FROM negotiation_messages
                        WHERE negotiation_id = %s
                        ORDER BY message_id ASC
                        """,
                        (neg["negotiation_id"],),
                    )
                    messages = cur.fetchall()

                return {
                    "found": True,
                    "request": req,
                    "negotiation": neg,
                    "offers": offers,
                    "messages": messages,
                }

            # List latest negotiations scoped by role
            lim = max(1, min(int(limit), 15))
            if role == "CUSTOMER":
                cur.execute(
                    """
                    SELECT r.request_id, r.status, r.quantity, r.required_delivery_days, r.maximum_price,
                           r.decision, r.combined_risk, p.product_name, s.supplier_name,
                           n.negotiation_id, n.current_round, n.status AS negotiation_status
                    FROM procurement_requests r
                    JOIN customers cu ON cu.customer_id = r.customer_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    LEFT JOIN negotiations n ON n.request_id = r.request_id
                    WHERE cu.user_id = %s
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (user["user_id"], lim),
                )
            elif role == "SUPPLIER":
                cur.execute(
                    """
                    SELECT r.request_id, r.status, r.quantity, r.required_delivery_days, r.maximum_price,
                           r.decision, r.combined_risk, p.product_name, s.supplier_name,
                           n.negotiation_id, n.current_round, n.status AS negotiation_status
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    LEFT JOIN negotiations n ON n.request_id = r.request_id
                    WHERE r.selected_supplier_id = %s
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (user["supplier_id"], lim),
                )
            else:
                cur.execute(
                    """
                    SELECT r.request_id, r.status, r.quantity, r.required_delivery_days, r.maximum_price,
                           r.decision, r.combined_risk, p.product_name, s.supplier_name,
                           n.negotiation_id, n.current_round, n.status AS negotiation_status
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    LEFT JOIN negotiations n ON n.request_id = r.request_id
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (lim,),
                )
            rows = cur.fetchall()

            # Attach latest messages for the most recent negotiation
            latest_messages = []
            best_offer = None
            if rows and rows[0].get("negotiation_id"):
                cur.execute(
                    """
                    SELECT sender_type, message_type, quantity, price, delivery_days, message_text, round_no, created_at
                    FROM negotiation_messages
                    WHERE negotiation_id = %s
                    ORDER BY message_id ASC
                    """,
                    (rows[0]["negotiation_id"],),
                )
                latest_messages = cur.fetchall()

            # Best supplier offer in scope
            if role == "CUSTOMER":
                cur.execute(
                    """
                    SELECT o.request_id, p.product_name, s.supplier_name, o.unit_price, o.delivery_days, o.quantity, o.action
                    FROM offers o
                    JOIN procurement_requests r ON r.request_id = o.request_id
                    JOIN customers cu ON cu.customer_id = r.customer_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE cu.user_id = %s AND o.sender_role = 'SUPPLIER' AND o.action IN ('COUNTER', 'ACCEPT')
                    ORDER BY o.unit_price ASC, o.delivery_days ASC
                    LIMIT 1
                    """,
                    (user["user_id"],),
                )
            elif role == "SUPPLIER":
                cur.execute(
                    """
                    SELECT o.request_id, p.product_name, s.supplier_name, o.unit_price, o.delivery_days, o.quantity, o.action
                    FROM offers o
                    JOIN procurement_requests r ON r.request_id = o.request_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE r.selected_supplier_id = %s AND o.sender_role = 'SUPPLIER'
                    ORDER BY o.offer_id DESC
                    LIMIT 1
                    """,
                    (user["supplier_id"],),
                )
            else:
                cur.execute(
                    """
                    SELECT o.request_id, p.product_name, s.supplier_name, o.unit_price, o.delivery_days, o.quantity, o.action
                    FROM offers o
                    JOIN procurement_requests r ON r.request_id = o.request_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE o.sender_role = 'SUPPLIER' AND o.action IN ('COUNTER', 'ACCEPT')
                    ORDER BY o.unit_price ASC, o.delivery_days ASC
                    LIMIT 1
                    """
                )
            best_offer = cur.fetchone()

            return {
                "found": len(rows) > 0,
                "recent_negotiations": rows,
                "latest_negotiation_messages": latest_messages,
                "best_supplier_offer": best_offer,
            }
        finally:
            cur.close()
            c.close()

    def get_agent_decisions(
        self,
        request_id: Optional[int] = None,
        limit: int = 5,
        user: Optional[dict] = None,
    ) -> dict:
        c = conn()
        cur = c.cursor(dictionary=True)
        try:
            role = (user or {}).get("role", "ADMIN")
            lim = max(1, min(int(limit), 15))

            cur.execute(
                """
                SELECT d.decision_id, d.product_id, p.product_name, d.selected_supplier_id,
                       s.supplier_name, s.reliability_score, s.average_lead_time,
                       d.quantity, d.final_price, d.expected_delivery_days, d.risk_score,
                       d.decision_reason, d.created_at
                FROM decisions d
                LEFT JOIN products p ON p.product_id = d.product_id
                LEFT JOIN suppliers s ON s.supplier_id = d.selected_supplier_id
                ORDER BY d.decision_id DESC
                LIMIT %s
                """,
                (lim,),
            )
            decisions = cur.fetchall()

            # Latest procurement requests showing Coordinator/Decision Agent outputs
            if role == "CUSTOMER":
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.decision, r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.selected_supplier_id, s.supplier_name, s.reliability_score, s.average_lead_time,
                           r.status
                    FROM procurement_requests r
                    JOIN customers cu ON cu.customer_id = r.customer_id
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE cu.user_id = %s
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (user["user_id"], lim),
                )
            elif role == "SUPPLIER":
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.decision, r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.selected_supplier_id, s.supplier_name, s.reliability_score, s.average_lead_time,
                           r.status
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    WHERE r.selected_supplier_id = %s
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (user["supplier_id"], lim),
                )
            else:
                cur.execute(
                    """
                    SELECT r.request_id, p.product_name, r.quantity, r.required_delivery_days,
                           r.decision, r.delivery_risk, r.supplier_risk, r.combined_risk, r.risk_level,
                           r.selected_supplier_id, s.supplier_name, s.reliability_score, s.average_lead_time,
                           r.status
                    FROM procurement_requests r
                    JOIN products p ON p.product_id = r.product_id
                    LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                    ORDER BY r.request_id DESC
                    LIMIT %s
                    """,
                    (lim,),
                )
            proc_decisions = cur.fetchall()

            agent_logs = []
            if role == "ADMIN":
                cur.execute(
                    """
                    SELECT log_id, agent_name, action, input_data, output_data, created_at
                    FROM agent_logs
                    ORDER BY log_id DESC
                    LIMIT 8
                    """
                )
                agent_logs = cur.fetchall()

            return {
                "recent_decisions": decisions,
                "procurement_decisions": proc_decisions,
                "agent_logs": agent_logs,
            }
        finally:
            cur.close()
            c.close()

    # ---------------------------------------------------------
    # SMART DEAL CREATION (PREPARE CONFIRMATION -> EXECUTE)
    # ---------------------------------------------------------

    def prepare_deal_confirmation(
        self,
        product_query: Optional[str] = None,
        product_id: Optional[int] = None,
        quantity: Optional[int] = None,
        required_delivery_days: Optional[int] = None,
        supplier_query: Optional[str] = None,
        supplier_id: Optional[int] = None,
        initial_offer_price: Optional[float] = None,
        user: Optional[dict] = None,
    ) -> dict:
        role = (user or {}).get("role", "")
        if role != "CUSTOMER":
            return {
                "ready": False,
                "role_blocked": True,
                "message": (
                    f"Creating a new procurement deal requires a CUSTOMER account "
                    f"(you are currently signed in as {role}). I can still analyze suppliers, "
                    f"inventory, risks, and negotiations for you."
                ),
            }

        prod = None
        if product_id is not None or (product_query and str(product_query).strip()):
            prod = self._resolve_product(product_query=product_query, product_id=product_id)

        missing = []
        if not prod:
            missing.append("product name or ID")
        if not quantity or int(quantity) <= 0:
            missing.append("order quantity")
        if not required_delivery_days or int(required_delivery_days) <= 0:
            missing.append("delivery deadline (in days)")

        if missing:
            return {
                "ready": False,
                "missing_fields": missing,
                "resolved_product": prod,
                "sample_products": [p["product_name"] for p in self._list_featured_products(6)] if not prod else None,
                "message": (
                    "To prepare a new deal, please provide the missing details: "
                    + ", ".join(missing)
                    + "."
                ),
            }

        qty = int(quantity)
        req_days = int(required_delivery_days)

        # Evaluate suppliers and ML risk via compare_suppliers
        comp = self.compare_suppliers(
            product_id=prod["product_id"],
            quantity=qty,
            required_delivery_days=req_days,
            top_n=3,
        )

        chosen_sup = None
        if supplier_id is not None or (supplier_query and str(supplier_query).strip()):
            sp = self.get_supplier_performance(supplier_query=supplier_query, supplier_id=supplier_id)
            if sp.get("found"):
                chosen_sup = sp["supplier"]
        if not chosen_sup:
            chosen_sup = comp.get("recommended_supplier")

        offer_price = (
            round(float(initial_offer_price), 2)
            if initial_offer_price and float(initial_offer_price) > 0
            else float(prod["unit_cost"])
        )
        max_price = round(float(prod["unit_cost"]) * 1.10, 2)
        if offer_price > max_price:
            offer_price = max_price

        inv_status = self.orchestrator.inventory_agent.evaluate_inventory_for_order(
            product_id=prod["product_id"],
            order_quantity=qty,
        )

        return {
            "ready": True,
            "pending_action": {
                "type": "create_deal",
                "title": "Confirm New Deal",
                "product_id": prod["product_id"],
                "product_name": prod["product_name"],
                "quantity": qty,
                "required_delivery_days": req_days,
                "supplier_id": chosen_sup["supplier_id"] if chosen_sup else 1,
                "supplier_name": chosen_sup["supplier_name"] if chosen_sup else "Supplier Alpha",
                "initial_offer_price": offer_price,
                "maximum_price": max_price,
                "unit_cost": prod["unit_cost"],
            },
            "inventory_status": inv_status,
            "ml_delivery_risk": comp.get("ml_delivery_risk"),
            "top_suppliers": comp.get("top_suppliers", []),
            "comparison_summary": comp.get("comparison_summary"),
        }

    # ---------------------------------------------------------
    # PROJECT ARCHITECTURE OVERVIEW
    # ---------------------------------------------------------

    def get_project_architecture_info(self, topic: Optional[str] = None) -> dict:
        return {
            "project_name": "Reliable Multi-Agent Supply Chain with Risk-Aware Negotiation",
            "agents": [
                {
                    "name": "SupplyChainOrchestrator",
                    "role": "Master coordinator connecting Decision, Risk, Supplier, Demand, Inventory, and Negotiation agents.",
                },
                {
                    "name": "DemandForecastingAgent",
                    "role": "Uses a trained HistGradientBoostingRegressor (MAE 7.00, RMSE 17.05) with lag (1,7,14,28) and rolling mean (7,14,28) features from DataCo sales history to predict daily/weekly/monthly demand and volatility.",
                },
                {
                    "name": "InventoryAgent",
                    "role": "Queries MySQL products & inventory tables to compute available stock, safety-stock gaps, stockout risk, and recommended reorder quantities.",
                },
                {
                    "name": "RiskAssessmentAgent",
                    "role": "Runs a trained HistGradientBoostingClassifier (ROC-AUC 0.736, F1 0.677) on 34 pre-shipment features (frequency-encoded categoricals + median imputer) trained on 180,519 DataCo records to predict Late_delivery_risk probability (LOW <0.30, MEDIUM <0.60, HIGH >=0.60).",
                },
                {
                    "name": "SupplierAgent",
                    "role": "Evaluates 100 active suppliers using historical supplier_performance records (delay rate 35%, configured risk 20%, reliability 20%, delivery ratio 15%, capacity utilization 10%) and computes a 0-100 AI Fit Score.",
                },
                {
                    "name": "DecisionAgent",
                    "role": "Combines ML delivery risk (60%) and lowest-risk feasible supplier risk (40%) into operational decisions: PROCEED (<0.40), MONITOR_AND_NEGOTIATE (0.40-0.59), or NEGOTIATION_REQUIRED (>=0.60 or no feasible supplier).",
                },
                {
                    "name": "NegotiationAgent",
                    "role": "Enforces 5-round two-sided bargaining with strict turn validation, budget caps (110% of unit_cost), supplier AI counter-price guidance, MySQL offer/message audit logs, and automatic order + decision creation upon ACCEPT.",
                },
            ],
            "database": "supply_chain_ai (MySQL: suppliers, supplier_performance, products, inventory, orders, procurement_requests, negotiations, offers, negotiation_messages, decisions, agent_logs, risk_predictions, demand_history)",
            "topic": topic or "overview",
        }

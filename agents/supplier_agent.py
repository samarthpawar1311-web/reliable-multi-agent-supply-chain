import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mysql.connector
from backend.config import get_db_connection, get_db_config


class SupplierAgent:
    """
    Supplier Agent for the Reliable Multi-Agent Supply Chain system.

    Responsibilities:
    1. Load active suppliers.
    2. Read historical supplier performance.
    3. Evaluate suppliers for a specific order.
    4. Check supplier capacity.
    5. Check expected delivery capability.
    6. Calculate an order-specific supplier risk score.
    7. Return structured supplier assessments.
    """

    def __init__(self):
        self.db_config = get_db_config()
        print("Supplier Agent initialized.")

    # =========================================================
    # DATABASE CONNECTION
    # =========================================================

    def connect(self):
        return get_db_connection()

    # =========================================================
    # GET ACTIVE SUPPLIERS
    # =========================================================

    def get_active_suppliers(self):

        connection = self.connect()

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            supplier_id,
            supplier_name,
            location,
            reliability_score,
            average_lead_time,
            capacity,
            risk_score,
            status
        FROM suppliers
        WHERE status = 'ACTIVE'
        ORDER BY supplier_id
        """

        cursor.execute(query)

        suppliers = cursor.fetchall()

        cursor.close()
        connection.close()

        return suppliers

    # =========================================================
    # GET SUPPLIER PERFORMANCE
    # =========================================================

    def get_supplier_performance(
        self,
        supplier_id
    ):

        connection = self.connect()

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            performance_id,
            supplier_id,
            order_id,
            promised_days,
            actual_days,
            promised_quantity,
            delivered_quantity,
            quality_score,
            delay_flag,
            recorded_at
        FROM supplier_performance
        WHERE supplier_id = %s
        ORDER BY recorded_at DESC
        """

        cursor.execute(
            query,
            (supplier_id,)
        )

        performance = cursor.fetchall()

        cursor.close()
        connection.close()

        return performance

    # =========================================================
    # CALCULATE PERFORMANCE SUMMARY
    # =========================================================

    def calculate_performance_summary(
        self,
        performance_records
    ):

        total_records = len(
            performance_records
        )

        if total_records == 0:

            return {
                "historical_records": 0,
                "average_promised_days": 0.0,
                "average_actual_days": 0.0,
                "average_quality_score": 0.0,
                "delay_rate": 0.0,
                "quantity_fulfillment_rate": 0.0
            }

        promised_days = [
            float(row["promised_days"])
            for row in performance_records
            if row["promised_days"] is not None
        ]

        actual_days = [
            float(row["actual_days"])
            for row in performance_records
            if row["actual_days"] is not None
        ]

        quality_scores = [
            float(row["quality_score"])
            for row in performance_records
            if row["quality_score"] is not None
        ]

        delays = [
            int(row["delay_flag"])
            for row in performance_records
            if row["delay_flag"] is not None
        ]

        promised_quantities = [
            float(row["promised_quantity"])
            for row in performance_records
            if row["promised_quantity"] is not None
        ]

        delivered_quantities = [
            float(row["delivered_quantity"])
            for row in performance_records
            if row["delivered_quantity"] is not None
        ]

        average_promised_days = (
            sum(promised_days) / len(promised_days)
            if promised_days
            else 0.0
        )

        average_actual_days = (
            sum(actual_days) / len(actual_days)
            if actual_days
            else 0.0
        )

        average_quality_score = (
            sum(quality_scores) / len(quality_scores)
            if quality_scores
            else 0.0
        )

        delay_rate = (
            (sum(delays) / len(delays)) * 100
            if delays
            else 0.0
        )

        total_promised_quantity = (
            sum(promised_quantities)
            if promised_quantities
            else 0.0
        )

        total_delivered_quantity = (
            sum(delivered_quantities)
            if delivered_quantities
            else 0.0
        )

        if total_promised_quantity > 0:

            quantity_fulfillment_rate = (
                total_delivered_quantity
                / total_promised_quantity
            ) * 100

        else:

            quantity_fulfillment_rate = 0.0

        return {
            "historical_records": total_records,
            "average_promised_days": round(
                average_promised_days,
                2
            ),
            "average_actual_days": round(
                average_actual_days,
                2
            ),
            "average_quality_score": round(
                average_quality_score,
                2
            ),
            "delay_rate": round(
                delay_rate,
                2
            ),
            "quantity_fulfillment_rate": round(
                quantity_fulfillment_rate,
                2
            )
        }

    # =========================================================
    # CALCULATE ORDER-SPECIFIC SUPPLIER RISK
    # =========================================================

    def calculate_supplier_risk(
        self,
        supplier,
        performance_summary,
        order_quantity,
        required_delivery_days
    ):

        # -----------------------------------------------------
        # Historical delay component
        # -----------------------------------------------------

        delay_component = (
            performance_summary["delay_rate"]
            / 100
        )

        # -----------------------------------------------------
        # Supplier configured risk
        # -----------------------------------------------------

        configured_risk = float(
            supplier["risk_score"]
            or 0
        )

        # -----------------------------------------------------
        # Reliability component
        # -----------------------------------------------------

        reliability = float(
            supplier["reliability_score"]
            or 0
        )

        reliability_risk = (
            1 - (reliability / 100)
        )

        # -----------------------------------------------------
        # Delivery-time component
        # -----------------------------------------------------

        average_actual_days = (
            performance_summary[
                "average_actual_days"
            ]
        )

        if required_delivery_days > 0:

            delivery_ratio = (
                average_actual_days
                / required_delivery_days
            )

            delivery_risk = min(
                delivery_ratio,
                1.0
            )

        else:

            delivery_risk = 0.0

        # -----------------------------------------------------
        # Capacity component
        # -----------------------------------------------------

        capacity = int(
            supplier["capacity"]
            or 0
        )

        if capacity <= 0:

            capacity_risk = 1.0

        elif order_quantity > capacity:

            capacity_risk = 1.0

        else:

            utilization = (
                order_quantity
                / capacity
            )

            capacity_risk = min(
                utilization,
                1.0
            )

        # -----------------------------------------------------
        # Combined supplier risk
        # -----------------------------------------------------

        risk_score = (

            0.35 * delay_component

            + 0.20 * configured_risk

            + 0.20 * reliability_risk

            + 0.15 * delivery_risk

            + 0.10 * capacity_risk
        )

        risk_score = min(
            max(
                risk_score,
                0.0
            ),
            1.0
        )

        # -----------------------------------------------------
        # Risk level
        # -----------------------------------------------------

        if risk_score < 0.30:

            risk_level = "LOW"

        elif risk_score < 0.60:

            risk_level = "MEDIUM"

        else:

            risk_level = "HIGH"

        return {
            "supplier_risk_score": round(
                risk_score,
                4
            ),
            "supplier_risk_level": risk_level
        }

    # =========================================================
    # EVALUATE ONE SUPPLIER
    # =========================================================

    def evaluate_supplier(
        self,
        supplier,
        order_quantity,
        required_delivery_days
    ):

        supplier_id = supplier[
            "supplier_id"
        ]

        performance_records = (
            self.get_supplier_performance(
                supplier_id
            )
        )

        performance_summary = (
            self.calculate_performance_summary(
                performance_records
            )
        )

        # -----------------------------------------------------
        # Capacity check
        # -----------------------------------------------------

        capacity = int(
            supplier["capacity"]
            or 0
        )

        capacity_available = (
            order_quantity <= capacity
        )

        # -----------------------------------------------------
        # Delivery capability check
        # -----------------------------------------------------

        average_actual_days = (
            performance_summary[
                "average_actual_days"
            ]
        )

        delivery_capable = (
            average_actual_days
            <= required_delivery_days
        )

        # -----------------------------------------------------
        # Supplier risk
        # -----------------------------------------------------

        risk = self.calculate_supplier_risk(
            supplier,
            performance_summary,
            order_quantity,
            required_delivery_days
        )

        # -----------------------------------------------------
        # Overall feasibility
        # -----------------------------------------------------

        feasible = (
            capacity_available
            and delivery_capable
        )

        # -----------------------------------------------------
        # Recommendation
        # -----------------------------------------------------

        if not capacity_available:

            recommendation = (
                "Supplier capacity is insufficient "
                "for this order quantity."
            )

        elif not delivery_capable:

            recommendation = (
                "Historical delivery performance "
                "does not meet the required delivery time."
            )

        elif risk["supplier_risk_level"] == "HIGH":

            recommendation = (
                "High supplier risk. "
                "Consider negotiation or an alternative supplier."
            )

        elif risk["supplier_risk_level"] == "MEDIUM":

            recommendation = (
                "Moderate supplier risk. "
                "Additional monitoring or negotiation may be appropriate."
            )

        else:

            recommendation = (
                "Supplier appears feasible for the requested order."
            )

        return {
            "supplier_id": supplier_id,
            "supplier_name": supplier[
                "supplier_name"
            ],
            "location": supplier[
                "location"
            ],
            "reliability_score": float(
                supplier["reliability_score"]
                or 0
            ),
            "configured_risk_score": float(
                supplier["risk_score"]
                or 0
            ),
            "capacity": capacity,
            "average_lead_time": float(
                supplier.get("average_lead_time")
                or performance_summary.get("average_actual_days")
                or 7.0
            ),

            "historical_records":
                performance_summary[
                    "historical_records"
                ],

            "average_promised_days":
                performance_summary[
                    "average_promised_days"
                ],

            "average_actual_days":
                performance_summary[
                    "average_actual_days"
                ],

            "average_quality_score":
                performance_summary[
                    "average_quality_score"
                ],

            "delay_rate":
                performance_summary[
                    "delay_rate"
                ],

            "quantity_fulfillment_rate":
                performance_summary[
                    "quantity_fulfillment_rate"
                ],

            "capacity_available":
                capacity_available,

            "delivery_capable":
                delivery_capable,

            "feasible":
                feasible,

            "supplier_risk_score":
                risk[
                    "supplier_risk_score"
                ],

            "supplier_risk_level":
                risk[
                    "supplier_risk_level"
                ],

            "recommendation":
                recommendation
        }

    # =========================================================
    # EVALUATE ALL SUPPLIERS FOR AN ORDER
    # =========================================================

    def evaluate_suppliers_for_order(
        self,
        order_quantity,
        required_delivery_days
    ):
        """
        Evaluate all active suppliers in a single aggregated SQL query
        to eliminate N+1 database round-trips over remote/serverless links.
        """
        connection = self.connect()
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT
                    s.supplier_id,
                    s.supplier_name,
                    s.location,
                    s.reliability_score,
                    s.average_lead_time,
                    s.capacity,
                    s.risk_score,
                    s.status,
                    COUNT(sp.performance_id) AS historical_records,
                    AVG(sp.promised_days) AS average_promised_days,
                    AVG(sp.actual_days) AS average_actual_days,
                    AVG(sp.quality_score) AS average_quality_score,
                    AVG(sp.delay_flag) AS avg_delay_flag,
                    SUM(sp.promised_quantity) AS total_promised_quantity,
                    SUM(sp.delivered_quantity) AS total_delivered_quantity
                FROM suppliers s
                LEFT JOIN supplier_performance sp ON sp.supplier_id = s.supplier_id
                WHERE s.status = 'ACTIVE'
                GROUP BY s.supplier_id, s.supplier_name, s.location, s.reliability_score,
                         s.average_lead_time, s.capacity, s.risk_score, s.status
                ORDER BY s.supplier_id
                """
            )
            rows = cursor.fetchall()
        finally:
            cursor.close()
            connection.close()

        results = []
        for row in rows:
            hist_cnt = int(row.get("historical_records") or 0)
            avg_prom = round(float(row.get("average_promised_days") or 0.0), 2) if hist_cnt else 0.0
            avg_act = round(float(row.get("average_actual_days") or 0.0), 2) if hist_cnt else 0.0
            avg_qual = round(float(row.get("average_quality_score") or 0.0), 2) if hist_cnt else 0.0
            delay_rate = round(float(row.get("avg_delay_flag") or 0.0) * 100.0, 2) if hist_cnt else 0.0
            tot_prom_q = float(row.get("total_promised_quantity") or 0.0)
            tot_deliv_q = float(row.get("total_delivered_quantity") or 0.0)
            fulfill_rate = round((tot_deliv_q / tot_prom_q) * 100.0, 2) if tot_prom_q > 0 else 0.0

            performance_summary = {
                "historical_records": hist_cnt,
                "average_promised_days": avg_prom,
                "average_actual_days": avg_act,
                "average_quality_score": avg_qual,
                "delay_rate": delay_rate,
                "quantity_fulfillment_rate": fulfill_rate,
            }

            capacity = int(row["capacity"] or 0)
            capacity_available = order_quantity <= capacity
            delivery_capable = avg_act <= required_delivery_days
            risk = self.calculate_supplier_risk(
                row,
                performance_summary,
                order_quantity,
                required_delivery_days,
            )
            feasible = capacity_available and delivery_capable

            if not capacity_available:
                recommendation = "Supplier capacity is insufficient for this order quantity."
            elif not delivery_capable:
                recommendation = "Historical delivery performance does not meet the required delivery time."
            elif risk["supplier_risk_level"] == "HIGH":
                recommendation = "High supplier risk. Consider negotiation or an alternative supplier."
            elif risk["supplier_risk_level"] == "MEDIUM":
                recommendation = "Moderate supplier risk. Additional monitoring or negotiation may be appropriate."
            else:
                recommendation = "Supplier appears feasible for the requested order."

            results.append(
                {
                    "supplier_id": row["supplier_id"],
                    "supplier_name": row["supplier_name"],
                    "location": row["location"],
                    "reliability_score": float(row["reliability_score"] or 0),
                    "configured_risk_score": float(row["risk_score"] or 0),
                    "capacity": capacity,
                    "average_lead_time": float(
                        row.get("average_lead_time") or avg_act or 7.0
                    ),
                    "historical_records": hist_cnt,
                    "average_promised_days": avg_prom,
                    "average_actual_days": avg_act,
                    "average_quality_score": avg_qual,
                    "delay_rate": delay_rate,
                    "quantity_fulfillment_rate": fulfill_rate,
                    "capacity_available": capacity_available,
                    "delivery_capable": delivery_capable,
                    "feasible": feasible,
                    "supplier_risk_score": risk["supplier_risk_score"],
                    "supplier_risk_level": risk["supplier_risk_level"],
                    "recommendation": recommendation,
                }
            )

        return results

    # =========================================================
    # GET SUPPLIER PROFILE
    # =========================================================

    def get_supplier_profile(
        self,
        supplier_id
    ):

        connection = self.connect()

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            supplier_id,
            supplier_name,
            location,
            reliability_score,
            average_lead_time,
            capacity,
            risk_score,
            status
        FROM suppliers
        WHERE supplier_id = %s
        """

        cursor.execute(
            query,
            (supplier_id,)
        )

        supplier = cursor.fetchone()

        cursor.close()
        connection.close()

        if supplier is None:

            return None

        performance = (
            self.get_supplier_performance(
                supplier_id
            )
        )

        summary = (
            self.calculate_performance_summary(
                performance
            )
        )

        supplier["historical_performance"] = (
            summary
        )

        return supplier

    # =========================================================
    # AI RECOMMENDATIONS: TOP SUPPLIERS FOR CUSTOMER ORDER
    # =========================================================

    def recommend_top_suppliers_for_order(
        self,
        order_quantity: int,
        required_delivery_days: int,
        target_budget: float = None,
        top_n: int = 3,
        assessments: list = None,
    ):
        """
        AI Top Supplier Recommendation Engine for Customer.
        Computes a multi-criteria AI Fit Score (0-100) combining:
        - Reliability Score (30%)
        - Lead Time & Speed Match (25%)
        - Risk Minimization (25%)
        - Capacity Buffer (10%)
        - Quality Score (10%)
        Returns ranked list of top suppliers with badges, scores, and plain-English rationales.
        """
        if assessments is None:
            assessments = self.evaluate_suppliers_for_order(order_quantity, required_delivery_days)
        if not assessments:
            return []

        scored = []
        for s in assessments:
            rel = float(s.get("reliability_score") or 80.0)
            lt = float(s.get("average_lead_time") or 8.0)
            risk = float(s.get("supplier_risk_score") or 0.2)
            cap = int(s.get("capacity") or 5000)
            qual = float(s.get("average_quality_score") or 88.0)
            feasible = bool(s.get("feasible"))

            # Reliability points (max 30)
            rel_pts = min(30.0, max(0.0, (rel / 100.0) * 30.0))

            # Lead time match points (max 25)
            if lt <= required_delivery_days:
                margin_days = required_delivery_days - lt
                lt_pts = min(25.0, 20.0 + min(5.0, margin_days * 1.5))
            else:
                over_days = lt - required_delivery_days
                lt_pts = max(0.0, 15.0 - (over_days * 4.0))

            # Risk points (max 25, lower risk = more points)
            risk_pts = min(25.0, max(0.0, (1.0 - risk) * 25.0))

            # Capacity points (max 10)
            if cap >= order_quantity * 2:
                cap_pts = 10.0
            elif cap >= order_quantity:
                cap_pts = 7.0
            else:
                cap_pts = 0.0

            # Quality points (max 10)
            qual_pts = min(10.0, max(0.0, (qual / 100.0) * 10.0))

            ai_fit_score = round(rel_pts + lt_pts + risk_pts + cap_pts + qual_pts, 1)
            if not feasible:
                ai_fit_score = min(ai_fit_score, 45.0)

            scored.append({
                **s,
                "ai_fit_score": ai_fit_score,
                "fit_breakdown": {
                    "reliability_pts": round(rel_pts, 1),
                    "lead_time_pts": round(lt_pts, 1),
                    "risk_pts": round(risk_pts, 1),
                    "capacity_pts": round(cap_pts, 1),
                    "quality_pts": round(qual_pts, 1),
                }
            })

        # Sort descending by ai_fit_score
        scored.sort(key=lambda x: x["ai_fit_score"], reverse=True)

        # Assign badges and rationales for top suppliers
        for idx, item in enumerate(scored):
            badges = []
            if idx == 0:
                badges.append("🥇 Best Overall AI Fit")
            if float(item["average_lead_time"]) == min(float(x["average_lead_time"]) for x in scored):
                badges.append("⚡ Fastest Lead Time")
            if float(item["supplier_risk_score"]) == min(float(x["supplier_risk_score"]) for x in scored):
                badges.append("🛡️ Lowest Risk Profile")
            if int(item["capacity"]) == max(int(x["capacity"]) for x in scored):
                badges.append("🏭 High Capacity Buffer")

            if not badges and idx < top_n:
                badges.append("✅ Recommended Match")

            item["recommendation_badge"] = badges[0] if badges else "Standard Supplier"
            item["all_badges"] = badges

            lt = item["average_lead_time"]
            rel = item["reliability_score"]
            risk = round(item["supplier_risk_score"] * 100, 1)
            margin = required_delivery_days - lt

            if margin >= 0:
                lead_text = f"comfortably delivers within {int(lt)} days ({int(margin)} days safety margin)"
            else:
                lead_text = f"average lead time is {int(lt)} days, requiring a {abs(int(margin))}-day concession"

            item["ai_rationale"] = (
                f"{item['supplier_name']} achieved an AI Fit Score of {item['ai_fit_score']}/100. "
                f"With {rel}% reliability and {risk}% risk score, this supplier {lead_text} "
                f"with total production capacity of {item['capacity']:,} units."
            )

        return scored

    # =========================================================
    # AI RECOMMENDATIONS: TOP CUSTOMER ORDERS FOR SUPPLIER
    # =========================================================

    def recommend_orders_for_supplier(
        self,
        supplier_id: int,
        requests_list: list
    ):
        """
        AI Customer Opportunity Recommendation Engine for Supplier.
        Evaluates incoming/active customer procurement requests for this specific supplier:
        - Compares offered price vs estimated cost floor
        - Evaluates delivery lead time vs supplier average lead time
        - Evaluates batch size utilization
        Returns ranked customer orders with Opportunity Score (0-100), badges, and actionable counter advice.
        """
        supplier = self.get_supplier_profile(supplier_id)
        if not supplier:
            return requests_list

        avg_lt = float(supplier.get("average_lead_time") or 7.0)
        cap = int(supplier.get("capacity") or 5000)

        evaluated = []
        for r in requests_list:
            qty = int(r.get("quantity") or 100)
            req_days = int(r.get("required_delivery_days") or 7)
            latest_price = float(r.get("latest_price") or r.get("unit_cost") or 1200.0)
            unit_cost = float(r.get("unit_cost") or 1000.0)
            cost_floor = round(unit_cost * 1.05, 2)

            # 1. Margin Score (max 35)
            if latest_price >= cost_floor * 1.15:
                margin_score = 35.0
                margin_label = "High Profit Margin (>15%)"
            elif latest_price >= cost_floor * 1.05:
                margin_score = 28.0
                margin_label = "Healthy Margin (5-15%)"
            elif latest_price >= cost_floor:
                margin_score = 18.0
                margin_label = "Acceptable Margin (Break-even)"
            else:
                deficit_pct = round(((cost_floor - latest_price) / cost_floor) * 100, 1)
                margin_score = max(5.0, 15.0 - deficit_pct)
                margin_label = f"Price Deficit (-{deficit_pct}%)"

            # 2. Lead Time Comfort Score (max 35)
            lt_diff = req_days - avg_lt
            if lt_diff >= 2:
                lt_score = 35.0
                lt_label = "Relaxed Lead Time (+2d buffer)"
            elif lt_diff >= 0:
                lt_score = 27.0
                lt_label = "Achievable Lead Time"
            elif lt_diff == -1:
                lt_score = 15.0
                lt_label = "Tight Lead Time (-1d breach)"
            else:
                lt_score = max(0.0, 15.0 - abs(lt_diff) * 5.0)
                lt_label = f"Critical Lead Time ({abs(int(lt_diff))}d shortage)"

            # 3. Capacity utilization (max 20)
            cap_ratio = qty / cap
            if 0.01 <= cap_ratio <= 0.20:
                cap_score = 20.0
                cap_label = "Optimal Batch Size"
            elif cap_ratio <= 0.40:
                cap_score = 15.0
                cap_label = "Moderate Batch Load"
            elif cap_ratio <= 1.0:
                cap_score = 10.0
                cap_label = "Heavy Batch Load"
            else:
                cap_score = 0.0
                cap_label = "Exceeds Capacity"

            # 4. Turn & Urgency (max 10)
            turn_score = 10.0 if r.get("is_my_turn") else 5.0

            opportunity_score = round(margin_score + lt_score + cap_score + turn_score, 1)

            # Opportunity Tag & Advice
            if opportunity_score >= 80.0:
                opp_tag = "🌟 Top Recommended to Accept"
                rec_action = "ACCEPT"
                advice = (
                    f"Excellent order fit! Offered price (₹{latest_price:.2f}) provides healthy margin, "
                    f"and customer timeline ({req_days} days) gives comfortable lead time against your {int(avg_lt)}-day average."
                )
            elif opportunity_score >= 55.0:
                opp_tag = "⚖️ Recommended to Counter"
                rec_action = "COUNTER"
                suggested_price = round(max(latest_price * 1.05, cost_floor * 1.10), 2)
                suggested_days = max(req_days, int(avg_lt))
                advice = (
                    f"Solid order opportunity with negotiation. Recommended Counter: propose ₹{suggested_price:.2f} "
                    f"and {suggested_days} days delivery to preserve profitability and guarantee punctuality."
                )
            else:
                opp_tag = "⚠️ High Risk / Review Carefully"
                rec_action = "REJECT_OR_COUNTER"
                suggested_days = int(avg_lt) + 2
                suggested_price = round(cost_floor * 1.12, 2)
                advice = (
                    f"Challenging constraints. Price is tight and required delivery is aggressive. "
                    f"Consider counter-offering ₹{suggested_price:.2f} with {suggested_days} days delivery or rejecting."
                )

            evaluated.append({
                **r,
                "opportunity_score": opportunity_score,
                "opportunity_tag": opp_tag,
                "recommended_action": rec_action,
                "opportunity_advice": advice,
                "margin_label": margin_label,
                "lead_time_label": lt_label,
                "capacity_label": cap_label,
            })

        # Sort descending by opportunity score
        evaluated.sort(key=lambda x: x["opportunity_score"], reverse=True)
        return evaluated


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 70)
    print("TESTING ORDER-SPECIFIC SUPPLIER AGENT")
    print("=" * 70)

    agent = SupplierAgent()

    # --------------------------------------------------------
    # Example order
    # --------------------------------------------------------

    order_quantity = 500

    required_delivery_days = 7

    print(
        "\nTest Order:"
    )

    print(
        f"Quantity: {order_quantity}"
    )

    print(
        f"Required delivery: "
        f"{required_delivery_days} days"
    )

    print(
        "\nEvaluating suppliers..."
    )

    results = (
        agent.evaluate_suppliers_for_order(
            order_quantity,
            required_delivery_days
        )
    )

    print(
        "\n" + "=" * 70
    )

    print(
        "SUPPLIER ASSESSMENT RESULTS"
    )

    print(
        "=" * 70
    )

    for result in results:

        print(
            "\n" + "-" * 70
        )

        print(
            f"Supplier ID: "
            f"{result['supplier_id']}"
        )

        print(
            f"Supplier: "
            f"{result['supplier_name']}"
        )

        print(
            f"Location: "
            f"{result['location']}"
        )

        print(
            f"Reliability: "
            f"{result['reliability_score']:.2f}"
        )

        print(
            f"Capacity: "
            f"{result['capacity']}"
        )

        print(
            f"Historical records: "
            f"{result['historical_records']}"
        )

        print(
            f"Average actual delivery: "
            f"{result['average_actual_days']:.2f} days"
        )

        print(
            f"Quality score: "
            f"{result['average_quality_score']:.2f}"
        )

        print(
            f"Historical delay rate: "
            f"{result['delay_rate']:.2f}%"
        )

        print(
            f"Capacity available: "
            f"{result['capacity_available']}"
        )

        print(
            f"Delivery capable: "
            f"{result['delivery_capable']}"
        )

        print(
            f"Supplier risk score: "
            f"{result['supplier_risk_score']:.4f}"
        )

        print(
            f"Supplier risk level: "
            f"{result['supplier_risk_level']}"
        )

        print(
            f"Feasible: "
            f"{result['feasible']}"
        )

        print(
            f"Recommendation: "
            f"{result['recommendation']}"
        )

    print(
        "\n" + "=" * 70
    )

    print(
        "SUPPLIER AGENT TEST COMPLETED"
    )

    print(
        "=" * 70
    )
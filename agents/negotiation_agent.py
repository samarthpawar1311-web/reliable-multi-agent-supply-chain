import sys
from pathlib import Path
from decimal import Decimal
import json

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mysql.connector
from backend.config import get_db_connection, get_db_config


class NegotiationAgent:
    """
    Negotiation Agent for the Reliable Multi-Agent Supply Chain system.

    Responsibilities:
    1. Create a negotiation with a supplier.
    2. Maintain and control negotiation workflow and rounds.
    3. Generate and validate buyer and supplier offers.
    4. Provide risk-aware AI guidance for real human suppliers.
    5. Evaluate offers using risk and constraints.
    6. Record all real offers and negotiation messages in MySQL.
    7. Store final decisions in the decisions table.
    8. Confirm orders and update inventory upon agreement.
    9. Store audit records in agent_logs.
    """

    def __init__(self):
        self.db_config = get_db_config()
        print("Negotiation Agent initialized.")

    # =========================================================
    # DATABASE CONNECTION
    # =========================================================

    def connect(self):
        return get_db_connection()

    # =========================================================
    # GET PRODUCT
    # =========================================================

    def get_product(
        self,
        product_id
    ):

        connection = self.connect()

        cursor = connection.cursor(
            dictionary=True
        )

        query = """
        SELECT
            product_id,
            product_name,
            category,
            unit_cost,
            safety_stock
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

        return product

    # =========================================================
    # GET SUPPLIER
    # =========================================================

    def get_supplier(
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

        return supplier

    # =========================================================
    # CREATE NEGOTIATION
    # =========================================================

    def create_negotiation(
        self,
        product_id,
        supplier_id,
        quantity,
        maximum_price,
        maximum_delivery_days,
        customer_id=None,
        request_id=None
    ):
        connection = self.connect()
        cursor = connection.cursor()
        query = """
        INSERT INTO negotiations
        (
            product_id,
            supplier_id,
            customer_id,
            request_id,
            requested_quantity,
            maximum_price,
            maximum_delivery_days,
            status,
            current_round
        )
        VALUES
        (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            'ONGOING',
            1
        )
        """
        cursor.execute(
            query,
            (
                product_id,
                supplier_id,
                customer_id,
                request_id,
                quantity,
                maximum_price,
                maximum_delivery_days,
            )
        )
        negotiation_id = cursor.lastrowid
        connection.commit()
        cursor.close()
        connection.close()
        return negotiation_id

    # =========================================================
    # ADD NEGOTIATION MESSAGE
    # =========================================================

    def add_message(
        self,
        negotiation_id,
        sender_type,
        message_type,
        quantity,
        price,
        delivery_days,
        message_text,
        round_no=1,
        sender_user_id=None
    ):
        connection = self.connect()
        cursor = connection.cursor()
        query = """
        INSERT INTO negotiation_messages
        (
            negotiation_id,
            sender_type,
            message_type,
            quantity,
            price,
            delivery_days,
            message_text,
            round_no,
            sender_user_id
        )
        VALUES
        (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        )
        """
        cursor.execute(
            query,
            (
                negotiation_id,
                sender_type,
                message_type,
                quantity,
                price,
                delivery_days,
                message_text,
                round_no,
                sender_user_id
            )
        )
        connection.commit()
        cursor.close()
        connection.close()

    # =========================================================
    # UPDATE NEGOTIATION STATUS
    # =========================================================

    def update_negotiation_status(
        self,
        negotiation_id,
        status
    ):

        connection = self.connect()

        cursor = connection.cursor()

        query = """
        UPDATE negotiations
        SET
            status = %s,
            completed_at = CURRENT_TIMESTAMP
        WHERE negotiation_id = %s
        """

        cursor.execute(
            query,
            (
                status,
                negotiation_id
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

    # =========================================================
    # NEGOTIATION STRATEGY
    # =========================================================

    def generate_buyer_offer(
        self,
        product,
        quantity,
        maximum_price,
        maximum_delivery_days
    ):
        """
        Generate the initial buyer offer.

        The buyer starts from the product unit cost and
        requests the maximum acceptable delivery time.
        """

        unit_cost = float(product["unit_cost"])
        maximum_price = float(maximum_price)

        buyer_price = min(
            unit_cost,
            maximum_price
        )

        return {
            "quantity": int(quantity),
            "price": round(buyer_price, 2),
            "delivery_days": int(maximum_delivery_days)
        }

    def generate_buyer_counter_offer(
        self,
        current_offer,
        supplier_counter,
        maximum_price,
        maximum_delivery_days
    ):
        """
        Generate the buyer's next bargaining offer.

        The buyer gradually increases its price toward the
        maximum acceptable price while keeping delivery
        within the buyer's maximum requirement.
        """

        current_price = float(
            current_offer["price"]
        )

        maximum_price = float(
            maximum_price
        )

        supplier_delivery = int(
            supplier_counter["delivery_days"]
        )

        price_gap = max(
            0.0,
            maximum_price - current_price
        )

        # Buyer concedes 35% of the remaining price gap
        # in each bargaining round.
        price_increase = max(
            price_gap * 0.35,
            0.01
        )

        new_price = min(
            current_price + price_increase,
            maximum_price
        )

        # Buyer will not accept a delivery time beyond
        # its maximum requirement.
        new_delivery = min(
            supplier_delivery,
            int(maximum_delivery_days)
        )

        if supplier_delivery > int(maximum_delivery_days):
            new_delivery = int(maximum_delivery_days)

        return {
            "quantity": int(
                current_offer["quantity"]
            ),
            "price": round(
                new_price,
                2
            ),
            "delivery_days": int(
                new_delivery
            )
        }

    def calculate_supplier_required_price(
        self,
        product,
        supplier,
        delivery_days
    ):
        """
        Calculate the minimum price required by the supplier
        for the requested delivery speed.

        This is a rule-based negotiation policy, not an ML
        prediction.

        Supplier cost considers:
        1. Product unit cost
        2. Supplier risk premium
        3. Expedited delivery premium
        """

        unit_cost = float(
            product["unit_cost"]
        )

        supplier_risk = float(
            supplier["risk_score"]
        )

        average_lead_time = float(
            supplier["average_lead_time"]
        )

        # Riskier suppliers require a slightly higher margin.
        risk_premium = (
            0.02 +
            (0.08 * supplier_risk)
        )

        base_price = (
            unit_cost *
            (1 + risk_premium)
        )

        # Faster delivery costs more.
        delivery_gap = max(
            0.0,
            average_lead_time - float(delivery_days)
        )

        expedited_delivery_premium = (
            0.03 * delivery_gap
        )

        required_price = (
            base_price *
            (1 + expedited_delivery_premium)
        )

        return round(
            required_price,
            2
        )

    def get_supplier_minimum_delivery(
        self,
        supplier
    ):
        """
        Estimate the fastest delivery the supplier can
        reasonably support.

        This is a configurable negotiation-policy assumption.
        It is not an ML prediction.

        A supplier is assumed to be capable of expediting
        delivery to approximately 70% of its average lead time.
        """

        average_lead_time = float(
            supplier["average_lead_time"]
        )

        minimum_delivery = int(
            round(
                average_lead_time * 0.70
            )
        )

        return max(
            1,
            minimum_delivery
        )

    def generate_supplier_counter_offer(
        self,
        product,
        supplier,
        buyer_offer,
        maximum_price,
        maximum_delivery_days,
        round_number,
        previous_supplier_offer=None
    ):
        """
        Generate the supplier's counter-offer.

        The supplier does not immediately accept/reject.
        Instead, it gradually improves delivery across
        bargaining rounds while protecting its minimum price.
        """

        buyer_price = float(
            buyer_offer["price"]
        )

        buyer_delivery = int(
            buyer_offer["delivery_days"]
        )

        supplier_risk = float(
            supplier["risk_score"]
        )

        average_lead_time = int(
            round(
                float(
                    supplier["average_lead_time"]
                )
            )
        )

        minimum_delivery = (
            self.get_supplier_minimum_delivery(
                supplier
            )
        )

        # -------------------------------------------------
        # DELIVERY BARGAINING
        # -------------------------------------------------

        if previous_supplier_offer is None:

            # First response starts from the supplier's
            # normal lead time.
            proposed_delivery = max(
                average_lead_time,
                buyer_delivery
            )

        else:

            previous_delivery = int(
                previous_supplier_offer[
                    "delivery_days"
                ]
            )

            # Move one day closer to the buyer's request
            # on every new round.
            if previous_delivery > buyer_delivery:

                proposed_delivery = (
                    previous_delivery - 1
                )

            elif previous_delivery < buyer_delivery:

                proposed_delivery = (
                    previous_delivery + 1
                )

            else:

                proposed_delivery = (
                    previous_delivery
                )

        # Never promise a delivery faster than the
        # supplier's estimated minimum feasible delivery.
        proposed_delivery = max(
            proposed_delivery,
            minimum_delivery
        )

        # -------------------------------------------------
        # PRICE BARGAINING
        # -------------------------------------------------

        required_price = (
            self.calculate_supplier_required_price(
                product,
                supplier,
                proposed_delivery
            )
        )

        # Supplier adds a small risk-dependent bargaining
        # margin to the buyer's current price.
        risk_multiplier = (
            0.02 +
            (0.05 * supplier_risk)
        )

        requested_price = (
            buyer_price *
            (1 + risk_multiplier)
        )

        counter_price = max(
            required_price,
            requested_price
        )

        return {
            "quantity": int(
                buyer_offer["quantity"]
            ),
            "price": round(
                counter_price,
                2
            ),
            "delivery_days": int(
                proposed_delivery
            )
        }

    def evaluate_counter_offer(
        self,
        counter_offer,
        maximum_price,
        maximum_delivery_days,
        supplier
    ):
        """
        Buyer evaluates the supplier's counter-offer.
        """

        counter_price = float(
            counter_offer["price"]
        )

        counter_delivery = int(
            counter_offer["delivery_days"]
        )

        maximum_price = float(
            maximum_price
        )

        maximum_delivery_days = int(
            maximum_delivery_days
        )

        supplier_risk = float(
            supplier["risk_score"]
        )

        price_acceptable = (
            counter_price <=
            maximum_price
        )

        delivery_acceptable = (
            counter_delivery <=
            maximum_delivery_days
        )

        risk_acceptable = (
            supplier_risk <= 0.40
        )

        accepted = (
            price_acceptable
            and
            delivery_acceptable
            and
            risk_acceptable
        )

        return {
            "accepted": accepted,
            "price_acceptable": price_acceptable,
            "delivery_acceptable": delivery_acceptable,
            "risk_acceptable": risk_acceptable
        }

    def evaluate_buyer_offer_for_supplier(
        self,
        product,
        supplier,
        buyer_offer
    ):
        """
        Supplier evaluates a buyer counter-offer.

        The supplier accepts only when:
        1. Quantity is within capacity.
        2. Delivery is feasible.
        3. Price covers the supplier's required price.
        """

        quantity = int(
            buyer_offer["quantity"]
        )

        buyer_price = float(
            buyer_offer["price"]
        )

        buyer_delivery = int(
            buyer_offer["delivery_days"]
        )

        capacity = int(
            supplier["capacity"]
        )

        minimum_delivery = (
            self.get_supplier_minimum_delivery(
                supplier
            )
        )

        required_price = (
            self.calculate_supplier_required_price(
                product,
                supplier,
                buyer_delivery
            )
        )

        quantity_acceptable = (
            quantity <= capacity
        )

        delivery_acceptable = (
            buyer_delivery >=
            minimum_delivery
        )

        price_acceptable = (
            buyer_price >=
            required_price
        )

        accepted = (
            quantity_acceptable
            and
            delivery_acceptable
            and
            price_acceptable
        )

        return {
            "accepted": accepted,
            "quantity_acceptable": quantity_acceptable,
            "delivery_acceptable": delivery_acceptable,
            "price_acceptable": price_acceptable,
            "required_price": round(
                required_price,
                2
            )
        }

        # =========================================================
    # SAVE FINAL DECISION
    # =========================================================

    def save_decision(
        self,
        product_id,
        supplier_id,
        quantity,
        final_price,
        expected_delivery_days,
        risk_score,
        decision_reason
    ):

        connection = self.connect()

        cursor = connection.cursor()

        query = """
        INSERT INTO decisions
        (
            product_id,
            selected_supplier_id,
            quantity,
            final_price,
            expected_delivery_days,
            risk_score,
            decision_reason
        )
        VALUES
        (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        )
        """

        cursor.execute(
            query,
            (
                product_id,
                supplier_id,
                quantity,
                final_price,
                expected_delivery_days,
                risk_score,
                decision_reason
            )
        )

        connection.commit()

        decision_id = cursor.lastrowid

        cursor.close()
        connection.close()

        return decision_id

    # =========================================================
    # LOG AGENT ACTION
    # =========================================================

    def log_action(
        self,
        action,
        input_data,
        output_data
    ):

        connection = self.connect()

        cursor = connection.cursor()

        query = """
        INSERT INTO agent_logs
        (
            agent_name,
            action,
            input_data,
            output_data
        )
        VALUES
        (
            %s,
            %s,
            %s,
            %s
        )
        """

        cursor.execute(
            query,
            (
                "NegotiationAgent",
                action,
                json.dumps(
                    input_data,
                    default=str
                ),
                json.dumps(
                    output_data,
                    default=str
                )
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

    # =========================================================
    # AI NEGOTIATION GUIDANCE FOR SUPPLIER & CUSTOMER
    # =========================================================

    def get_supplier_ai_guidance(self, product_id, supplier_id, quantity, buyer_price, buyer_delivery_days):
        """
        AI advisor provides real-time guidance to the human supplier user.
        Calculates:
        1. Supplier minimum required price (rule-based cost model)
        2. Supplier minimum feasible delivery capability
        3. Fair recommended counter price
        4. Recommendation (ACCEPT, COUNTER, REJECT)
        5. Detailed explanation
        """
        product = self.get_product(product_id)
        supplier = self.get_supplier(supplier_id)
        if not product or not supplier:
            return {
                "recommended_action": "REVIEW",
                "recommended_counter_price": buyer_price,
                "recommended_delivery_days": buyer_delivery_days,
                "explanation": "Product or supplier details not found."
            }

        req_price = self.calculate_supplier_required_price(product, supplier, buyer_delivery_days)
        min_delivery = self.get_supplier_minimum_delivery(supplier)
        eval_res = self.evaluate_buyer_offer_for_supplier(
            product, supplier,
            {"quantity": quantity, "price": buyer_price, "delivery_days": buyer_delivery_days}
        )

        rec_counter_price = max(req_price, round(buyer_price * 1.05, 2))
        rec_delivery = max(min_delivery, buyer_delivery_days)

        if eval_res["accepted"]:
            rec_action = "ACCEPT"
            explanation = f"Customer offer (₹{buyer_price:.2f}) satisfies minimum required price (₹{req_price:.2f}) and delivery lead time. Recommended action: Accept."
        elif quantity > int(supplier["capacity"]):
            rec_action = "REJECT"
            explanation = f"Order quantity ({quantity}) exceeds total supplier capacity ({supplier['capacity']}). Recommended action: Reject."
        elif buyer_delivery_days < min_delivery:
            rec_action = "COUNTER"
            explanation = f"Requested delivery ({buyer_delivery_days} days) is faster than minimum lead capability ({min_delivery} days). Recommend counter-offer with {min_delivery} delivery days."
        else:
            rec_action = "COUNTER"
            explanation = f"Customer offer of ₹{buyer_price:.2f} is below supplier required price ₹{req_price:.2f}. Recommend countering at ₹{rec_counter_price:.2f}."

        return {
            "supplier_id": supplier_id,
            "supplier_name": supplier["supplier_name"],
            "required_price": req_price,
            "minimum_feasible_delivery": min_delivery,
            "recommended_counter_price": rec_counter_price,
            "recommended_delivery_days": rec_delivery,
            "is_acceptable": eval_res["accepted"],
            "recommended_action": rec_action,
            "supplier_risk_score": float(supplier["risk_score"]),
            "explanation": explanation
        }

    # =========================================================
    # PROCESS HUMAN OFFER / COUNTER / ACCEPT / REJECT
    # =========================================================

    def process_platform_offer_action(
        self,
        request_id: int,
        action: str,
        user_id: int,
        user_role: str,
        unit_price: float = None,
        delivery_days: int = None,
        quantity: int = None,
        reason: str = None
    ) -> dict:
        """
        Negotiation Agent Controller:
        - Validates turn order (Customer vs Supplier)
        - Validates prices, quantities, and delivery constraints
        - Tracks and limits maximum rounds (5 rounds)
        - Stores offers in `offers` and messages in `negotiation_messages`
        - On agreement: creates order in `orders`, creates decision in `decisions`, updates inventory, logs audit record
        - On rejection: updates status, logs audit record
        """
        act = action.strip().upper()
        if act not in {"OFFER", "COUNTER", "ACCEPT", "REJECT"}:
            raise ValueError("Action must be OFFER, COUNTER, ACCEPT, or REJECT.")

        conn = self.connect()
        cur = conn.cursor(dictionary=True)
        try:
            # 1. Fetch procurement request
            cur.execute("""
                SELECT r.*, p.product_name, p.unit_cost, p.safety_stock, s.supplier_name, s.capacity, s.risk_score as sup_risk
                FROM procurement_requests r
                JOIN products p ON p.product_id = r.product_id
                LEFT JOIN suppliers s ON s.supplier_id = r.selected_supplier_id
                WHERE r.request_id = %s
            """, (request_id,))
            req = cur.fetchone()
            if not req:
                raise ValueError(f"Procurement request #{request_id} not found.")

            if req["status"] in {"ACCEPTED", "REJECTED", "FAILED"}:
                raise ValueError(f"Negotiation for request #{request_id} is already completed with status '{req['status']}'.")

            # 2. Fetch existing offers and negotiation record
            cur.execute("SELECT * FROM negotiations WHERE request_id = %s ORDER BY negotiation_id DESC LIMIT 1", (request_id,))
            neg = cur.fetchone()
            if not neg:
                # Initialize negotiation if not yet created
                neg_id = self.create_negotiation(
                    product_id=req["product_id"],
                    supplier_id=req["selected_supplier_id"],
                    quantity=req["quantity"],
                    maximum_price=float(req["maximum_price"]),
                    maximum_delivery_days=req["required_delivery_days"],
                    customer_id=req["customer_id"],
                    request_id=request_id
                )
            else:
                neg_id = neg["negotiation_id"]

            cur.execute("SELECT * FROM offers WHERE request_id = %s ORDER BY offer_id ASC", (request_id,))
            existing_offers = cur.fetchall()

            last_offer = existing_offers[-1] if existing_offers else None

            # Turn validation: A role cannot submit twice in a row for OFFER/COUNTER
            if last_offer and act in {"OFFER", "COUNTER"}:
                if last_offer["sender_role"] == user_role:
                    raise ValueError("It is currently the other party's turn to respond.")

            # Calculate round number
            if not existing_offers:
                round_no = 1
            else:
                last_round = max(o["round_no"] for o in existing_offers)
                if user_role == "CUSTOMER" and act in {"OFFER", "COUNTER"}:
                    round_no = last_round + 1
                else:
                    round_no = last_round

            # Max rounds enforcement (max 5 rounds)
            MAX_ROUNDS = 5
            if round_no > MAX_ROUNDS and act in {"OFFER", "COUNTER"}:
                cur.execute("UPDATE negotiations SET status='FAILED', completed_at=NOW() WHERE negotiation_id=%s", (neg_id,))
                cur.execute("UPDATE procurement_requests SET status='FAILED', updated_at=NOW() WHERE request_id=%s", (request_id,))
                self.add_message(
                    neg_id,
                    "SUPPLIER_AGENT" if user_role == "SUPPLIER" else "BUYER_AGENT",
                    "INFO",
                    req["quantity"],
                    float(last_offer["unit_price"]) if last_offer else float(req["maximum_price"]),
                    last_offer["delivery_days"] if last_offer else req["required_delivery_days"],
                    f"Negotiation terminated: Maximum allowed rounds ({MAX_ROUNDS}) reached without agreement.",
                    round_no=MAX_ROUNDS,
                    sender_user_id=user_id
                )
                conn.commit()
                raise ValueError(f"Negotiation terminated: Maximum limit of {MAX_ROUNDS} rounds reached without mutual agreement.")

            # Quantity and delivery validation
            final_qty = quantity or (last_offer["quantity"] if last_offer else req["quantity"])
            final_delivery = delivery_days or (last_offer["delivery_days"] if last_offer else req["required_delivery_days"])
            final_price = unit_price if unit_price is not None else (float(last_offer["unit_price"]) if last_offer else float(req["unit_cost"]))

            if act in {"OFFER", "COUNTER"}:
                if unit_price is None or unit_price <= 0:
                    raise ValueError("A valid positive price is required for an offer.")
                if delivery_days is None or delivery_days <= 0:
                    raise ValueError("A valid delivery time in days is required.")
                if final_qty > int(req.get("capacity") or 999999):
                    raise ValueError(f"Requested quantity ({final_qty}) exceeds supplier capacity ({req.get('capacity')}).")
                if user_role == "CUSTOMER":
                    max_cust_budget = float(req["maximum_price"])
                    if float(unit_price) > max_cust_budget:
                        raise ValueError(f"Offer price ₹{unit_price:.2f} exceeds customer maximum budget limit (₹{max_cust_budget:.2f}).")

            ai_rec = None
            if user_role == "SUPPLIER" and act in {"OFFER", "COUNTER"}:
                ai_advice = self.get_supplier_ai_guidance(req["product_id"], req["selected_supplier_id"], final_qty, final_price, final_delivery)
                ai_rec = ai_advice.get("recommended_action")
            elif user_role == "CUSTOMER" and act in {"OFFER", "COUNTER"}:
                ai_rec = "SUBMITTED"

            # Execute action
            if act in {"OFFER", "COUNTER"}:
                msg_type = "OFFER" if round_no == 1 else "COUNTER_OFFER"
                sender_type = "BUYER_AGENT" if user_role == "CUSTOMER" else "SUPPLIER_AGENT"
                msg_text = f"Round {round_no}: {user_role.title()} proposes {final_qty} units @ ₹{final_price:.2f}/unit with {final_delivery} days delivery."
                if reason:
                    msg_text += f" Note: {reason}"

                cur.execute("""
                    INSERT INTO offers(request_id, negotiation_id, sender_user_id, sender_role, round_no, quantity, unit_price, delivery_days, action, reason, ai_recommendation)
                    VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (request_id, neg_id, user_id, user_role, round_no, final_qty, final_price, final_delivery, act, reason, ai_rec))

                self.add_message(neg_id, sender_type, msg_type, final_qty, final_price, final_delivery, msg_text, round_no=round_no, sender_user_id=user_id)
                cur.execute("UPDATE negotiations SET status='ONGOING', current_round=%s WHERE negotiation_id=%s", (round_no, neg_id))
                cur.execute("UPDATE procurement_requests SET status='NEGOTIATING', updated_at=NOW() WHERE request_id=%s", (request_id,))
                conn.commit()

                return {
                    "success": True,
                    "action": act,
                    "round": round_no,
                    "status": "NEGOTIATING",
                    "price": final_price,
                    "delivery_days": final_delivery,
                    "quantity": final_qty,
                    "message": f"{user_role.title()} {act.lower()} submitted successfully."
                }

            elif act == "ACCEPT":
                if not last_offer:
                    raise ValueError("There is no offer available to accept.")
                agreed_price = float(last_offer["unit_price"])
                agreed_delivery = int(last_offer["delivery_days"])
                agreed_qty = int(last_offer["quantity"])

                if user_role == "CUSTOMER" and agreed_price > float(req["maximum_price"]):
                    raise ValueError(f"Cannot accept offer exceeding customer maximum limit (₹{float(req['maximum_price']):.2f}).")

                # Insert acceptance into offers
                cur.execute("""
                    INSERT INTO offers(request_id, negotiation_id, sender_user_id, sender_role, round_no, quantity, unit_price, delivery_days, action, reason, ai_recommendation)
                    VALUES(%s, %s, %s, %s, %s, %s, %s, %s, 'ACCEPT', %s, 'ACCEPTED')
                """, (request_id, neg_id, user_id, user_role, round_no, agreed_qty, agreed_price, agreed_delivery, "Offer accepted"))

                sender_type = "BUYER_AGENT" if user_role == "CUSTOMER" else "SUPPLIER_AGENT"
                accept_msg = f"Round {round_no}: {user_role.title()} accepted the offer: {agreed_qty} units @ ₹{agreed_price:.2f}/unit with {agreed_delivery} days delivery."
                self.add_message(neg_id, sender_type, "ACCEPT", agreed_qty, agreed_price, agreed_delivery, accept_msg, round_no=round_no, sender_user_id=user_id)

                cur.execute("UPDATE negotiations SET status='ACCEPTED', current_round=%s, completed_at=NOW() WHERE negotiation_id=%s", (round_no, neg_id))
                cur.execute("UPDATE procurement_requests SET status='ACCEPTED', updated_at=NOW() WHERE request_id=%s", (request_id,))

                # 1. Create order in orders table
                cur.execute("""
                    INSERT INTO orders(request_id, customer_id, product_id, supplier_id, quantity, unit_price, offered_price, delivery_days, status, created_at)
                    VALUES(%s, %s, %s, %s, %s, %s, %s, %s, 'CONFIRMED', NOW())
                """, (request_id, req["customer_id"], req["product_id"], req["selected_supplier_id"], agreed_qty, agreed_price, agreed_price, agreed_delivery))
                order_id = cur.lastrowid

                # 2. Save decision in decisions table
                dec_reason = f"Negotiation accepted by {user_role.lower()} in round {round_no} at ₹{agreed_price:.2f}/unit."
                cur.execute("""
                    INSERT INTO decisions(product_id, selected_supplier_id, quantity, final_price, expected_delivery_days, risk_score, decision_reason, created_at)
                    VALUES(%s, %s, %s, %s, %s, %s, %s, NOW())
                """, (req["product_id"], req["selected_supplier_id"], agreed_qty, agreed_price, agreed_delivery, float(req.get("sup_risk") or 0.1), dec_reason))
                decision_id = cur.lastrowid

                # 3. Reserve inventory
                try:
                    cur.execute("UPDATE inventory SET reserved_quantity = reserved_quantity + %s WHERE product_id = %s", (agreed_qty, req["product_id"]))
                except Exception as e:
                    print(f"Inventory reservation note: {e}")

                # 4. Log agent action
                self.log_action(
                    "negotiation_agreement_reached",
                    {"request_id": request_id, "negotiation_id": neg_id, "accepted_by": user_role, "round": round_no},
                    {"order_id": order_id, "decision_id": decision_id, "agreed_price": agreed_price, "agreed_delivery": agreed_delivery}
                )

                conn.commit()
                return {
                    "success": True,
                    "action": "ACCEPT",
                    "round": round_no,
                    "status": "ACCEPTED",
                    "order_id": order_id,
                    "decision_id": decision_id,
                    "price": agreed_price,
                    "delivery_days": agreed_delivery,
                    "quantity": agreed_qty,
                    "message": f"Agreement reached! Order #{order_id} confirmed and saved to database."
                }

            elif act == "REJECT":
                if not reason:
                    raise ValueError("A clear rejection reason must be provided.")

                cur.execute("""
                    INSERT INTO offers(request_id, negotiation_id, sender_user_id, sender_role, round_no, quantity, unit_price, delivery_days, action, reason, ai_recommendation)
                    VALUES(%s, %s, %s, %s, %s, %s, %s, %s, 'REJECT', %s, 'REJECTED')
                """, (request_id, neg_id, user_id, user_role, round_no, final_qty, final_price, final_delivery, reason))

                sender_type = "BUYER_AGENT" if user_role == "CUSTOMER" else "SUPPLIER_AGENT"
                rej_msg = f"Round {round_no}: {user_role.title()} rejected the negotiation. Reason: {reason}"
                self.add_message(neg_id, sender_type, "REJECT", final_qty, final_price, final_delivery, rej_msg, round_no=round_no, sender_user_id=user_id)

                cur.execute("UPDATE negotiations SET status='REJECTED', current_round=%s, completed_at=NOW() WHERE negotiation_id=%s", (round_no, neg_id))
                cur.execute("UPDATE procurement_requests SET status='REJECTED', updated_at=NOW() WHERE request_id=%s", (request_id,))

                self.log_action(
                    "negotiation_rejected",
                    {"request_id": request_id, "negotiation_id": neg_id, "rejected_by": user_role, "reason": reason},
                    {"status": "REJECTED"}
                )

                conn.commit()
                return {
                    "success": True,
                    "action": "REJECT",
                    "round": round_no,
                    "status": "REJECTED",
                    "message": f"Negotiation rejected by {user_role.title()} with reason: {reason}."
                }
        finally:
            cur.close()
            conn.close()

    # =========================================================
    # RUN MULTI-ROUND NEGOTIATION
    # =========================================================

    def negotiate(
        self,
        product_id,
        supplier_id,
        quantity,
        maximum_price,
        maximum_delivery_days,
        max_rounds=5
    ):
        """
        Run a multi-round buyer-supplier negotiation.

        Flow:
            Buyer Offer
                 ↓
            Supplier Counter
                 ↓
            Buyer Evaluation
                 ↓
            Buyer Counter
                 ↓
            Supplier Counter
                 ↓
            Continue until agreement or failure.
        """

        print()
        print("=" * 70)
        print("STARTING MULTI-ROUND SUPPLY CHAIN NEGOTIATION")
        print("=" * 70)

        product = self.get_product(
            product_id
        )

        if product is None:
            raise ValueError(
                f"Product {product_id} not found."
            )

        supplier = self.get_supplier(
            supplier_id
        )

        if supplier is None:
            raise ValueError(
                f"Supplier {supplier_id} not found."
            )

        if supplier["status"] != "ACTIVE":
            raise ValueError(
                "Selected supplier is not active."
            )

        quantity = int(quantity)
        maximum_price = float(maximum_price)
        maximum_delivery_days = int(
            maximum_delivery_days
        )
        max_rounds = max(
            1,
            int(max_rounds)
        )

        print()
        print("Product:")
        print(
            f"{product['product_id']} | "
            f"{product['product_name']}"
        )

        print()
        print("Supplier:")
        print(
            f"{supplier['supplier_id']} | "
            f"{supplier['supplier_name']}"
        )

        print()
        print(
            f"Requested quantity : {quantity}"
        )

        print(
            f"Maximum price      : "
            f"{maximum_price:.2f}"
        )

        print(
            f"Maximum delivery   : "
            f"{maximum_delivery_days} days"
        )

        print(
            f"Supplier risk      : "
            f"{float(supplier['risk_score']):.4f}"
        )

        print(
            f"Maximum rounds     : "
            f"{max_rounds}"
        )

        # -------------------------------------------------
        # CREATE NEGOTIATION
        # -------------------------------------------------

        negotiation_id = self.create_negotiation(
            product_id,
            supplier_id,
            quantity,
            maximum_price,
            maximum_delivery_days
        )

        print()
        print(
            f"Negotiation ID: {negotiation_id}"
        )

        # -------------------------------------------------
        # INITIAL BUYER OFFER
        # -------------------------------------------------

        buyer_offer = self.generate_buyer_offer(
            product,
            quantity,
            maximum_price,
            maximum_delivery_days
        )

        previous_supplier_offer = None

        # -------------------------------------------------
        # MULTI-ROUND BARGAINING
        # -------------------------------------------------

        for round_number in range(
            1,
            max_rounds + 1
        ):

            print()
            print("=" * 70)
            print(
                f"NEGOTIATION ROUND {round_number}"
            )
            print("=" * 70)

            # ---------------------------------------------
            # BUYER MESSAGE
            # ---------------------------------------------

            if round_number == 1:
                buyer_message_type = "OFFER"
            else:
                buyer_message_type = "COUNTER_OFFER"

            buyer_message = (
                f"Round {round_number}: Buyer proposes "
                f"{buyer_offer['quantity']} units at "
                f"{buyer_offer['price']:.2f} per unit "
                f"with delivery within "
                f"{buyer_offer['delivery_days']} days."
            )

            self.add_message(
                negotiation_id,
                "BUYER_AGENT",
                buyer_message_type,
                buyer_offer["quantity"],
                buyer_offer["price"],
                buyer_offer["delivery_days"],
                buyer_message
            )

            print()
            print("BUYER AGENT OFFER")
            print("-" * 70)
            print(buyer_message)

            # ---------------------------------------------
            # SUPPLIER EVALUATES BUYER'S OFFER
            # ---------------------------------------------

            supplier_evaluation = (
                self.evaluate_buyer_offer_for_supplier(
                    product,
                    supplier,
                    buyer_offer
                )
            )

            print()
            print("SUPPLIER AGENT EVALUATION")
            print("-" * 70)

            print(
                f"Quantity acceptable : "
                f"{supplier_evaluation['quantity_acceptable']}"
            )

            print(
                f"Delivery acceptable : "
                f"{supplier_evaluation['delivery_acceptable']}"
            )

            print(
                f"Price acceptable    : "
                f"{supplier_evaluation['price_acceptable']}"
            )

            print(
                f"Supplier required price: "
                f"{supplier_evaluation['required_price']:.2f}"
            )

            # ---------------------------------------------
            # SUPPLIER ACCEPTS BUYER OFFER
            # ---------------------------------------------

            if supplier_evaluation["accepted"]:

                accept_message = (
                    f"Round {round_number}: Supplier accepts "
                    f"the buyer offer at "
                    f"{buyer_offer['price']:.2f} per unit "
                    f"with delivery within "
                    f"{buyer_offer['delivery_days']} days."
                )

                self.add_message(
                    negotiation_id,
                    "SUPPLIER_AGENT",
                    "ACCEPT",
                    buyer_offer["quantity"],
                    buyer_offer["price"],
                    buyer_offer["delivery_days"],
                    accept_message
                )

                self.update_negotiation_status(
                    negotiation_id,
                    "ACCEPTED"
                )

                decision_reason = (
                    "Multi-round negotiation accepted. "
                    f"Agreement was reached in round "
                    f"{round_number}. "
                    "The supplier accepted the buyer's "
                    "price, quantity and delivery constraints."
                )

                decision_id = self.save_decision(
                    product_id,
                    supplier_id,
                    quantity,
                    buyer_offer["price"],
                    buyer_offer["delivery_days"],
                    float(supplier["risk_score"]),
                    decision_reason
                )

                result = {
                    "negotiation_id": negotiation_id,
                    "status": "ACCEPTED",
                    "rounds": round_number,
                    "supplier_id": supplier_id,
                    "supplier_name": supplier[
                        "supplier_name"
                    ],
                    "quantity": quantity,
                    "final_price": buyer_offer[
                        "price"
                    ],
                    "delivery_days": buyer_offer[
                        "delivery_days"
                    ],
                    "supplier_risk": float(
                        supplier["risk_score"]
                    ),
                    "decision_id": decision_id
                }

                self.log_action(
                    "multi_round_negotiation",
                    {
                        "negotiation_id": negotiation_id,
                        "product_id": product_id,
                        "supplier_id": supplier_id,
                        "quantity": quantity,
                        "maximum_price": maximum_price,
                        "maximum_delivery_days":
                            maximum_delivery_days,
                        "max_rounds": max_rounds
                    },
                    result
                )

                print()
                print("=" * 70)
                print("NEGOTIATION ACCEPTED")
                print("=" * 70)

                print(
                    f"Negotiation ID : "
                    f"{negotiation_id}"
                )

                print(
                    f"Rounds         : "
                    f"{round_number}"
                )

                print(
                    f"Final price    : "
                    f"{buyer_offer['price']:.2f}"
                )

                print(
                    f"Delivery       : "
                    f"{buyer_offer['delivery_days']} days"
                )

                print(
                    f"Decision ID    : "
                    f"{decision_id}"
                )

                return result

            # ---------------------------------------------
            # SUPPLIER COUNTER-OFFER
            # ---------------------------------------------

            counter_offer = (
                self.generate_supplier_counter_offer(
                    product=product,
                    supplier=supplier,
                    buyer_offer=buyer_offer,
                    maximum_price=maximum_price,
                    maximum_delivery_days=maximum_delivery_days,
                    round_number=round_number,
                    previous_supplier_offer=(
                        previous_supplier_offer
                    )
                )
            )

            supplier_message = (
                f"Round {round_number}: Supplier proposes "
                f"{counter_offer['quantity']} units at "
                f"{counter_offer['price']:.2f} per unit "
                f"with delivery within "
                f"{counter_offer['delivery_days']} days."
            )

            self.add_message(
                negotiation_id,
                "SUPPLIER_AGENT",
                "COUNTER_OFFER",
                counter_offer["quantity"],
                counter_offer["price"],
                counter_offer["delivery_days"],
                supplier_message
            )

            print()
            print("SUPPLIER AGENT COUNTER-OFFER")
            print("-" * 70)
            print(supplier_message)

            # ---------------------------------------------
            # BUYER EVALUATES SUPPLIER COUNTER
            # ---------------------------------------------

            buyer_evaluation = (
                self.evaluate_counter_offer(
                    counter_offer,
                    maximum_price,
                    maximum_delivery_days,
                    supplier
                )
            )

            print()
            print("BUYER AGENT EVALUATION")
            print("-" * 70)

            print(
                f"Price acceptable    : "
                f"{buyer_evaluation['price_acceptable']}"
            )

            print(
                f"Delivery acceptable : "
                f"{buyer_evaluation['delivery_acceptable']}"
            )

            print(
                f"Risk acceptable     : "
                f"{buyer_evaluation['risk_acceptable']}"
            )

            # ---------------------------------------------
            # BUYER ACCEPTS SUPPLIER COUNTER
            # ---------------------------------------------

            if buyer_evaluation["accepted"]:

                final_message = (
                    f"Round {round_number}: Buyer accepts "
                    f"the supplier counter-offer because "
                    "price, delivery and supplier risk "
                    "satisfy the configured constraints."
                )

                self.add_message(
                    negotiation_id,
                    "BUYER_AGENT",
                    "ACCEPT",
                    counter_offer["quantity"],
                    counter_offer["price"],
                    counter_offer["delivery_days"],
                    final_message
                )

                self.update_negotiation_status(
                    negotiation_id,
                    "ACCEPTED"
                )

                decision_reason = (
                    "Multi-round negotiation accepted. "
                    f"Agreement was reached in round "
                    f"{round_number}. "
                    "The supplier counter-offer satisfied "
                    "maximum price, maximum delivery time "
                    "and supplier risk constraints."
                )

                decision_id = self.save_decision(
                    product_id,
                    supplier_id,
                    quantity,
                    counter_offer["price"],
                    counter_offer["delivery_days"],
                    float(supplier["risk_score"]),
                    decision_reason
                )

                result = {
                    "negotiation_id": negotiation_id,
                    "status": "ACCEPTED",
                    "rounds": round_number,
                    "supplier_id": supplier_id,
                    "supplier_name": supplier[
                        "supplier_name"
                    ],
                    "quantity": quantity,
                    "final_price": counter_offer[
                        "price"
                    ],
                    "delivery_days": counter_offer[
                        "delivery_days"
                    ],
                    "supplier_risk": float(
                        supplier["risk_score"]
                    ),
                    "decision_id": decision_id
                }

                self.log_action(
                    "multi_round_negotiation",
                    {
                        "negotiation_id": negotiation_id,
                        "product_id": product_id,
                        "supplier_id": supplier_id,
                        "quantity": quantity,
                        "maximum_price": maximum_price,
                        "maximum_delivery_days":
                            maximum_delivery_days,
                        "max_rounds": max_rounds
                    },
                    result
                )

                print()
                print("=" * 70)
                print("NEGOTIATION ACCEPTED")
                print("=" * 70)

                print(
                    f"Negotiation ID : "
                    f"{negotiation_id}"
                )

                print(
                    f"Rounds         : "
                    f"{round_number}"
                )

                print(
                    f"Final price    : "
                    f"{counter_offer['price']:.2f}"
                )

                print(
                    f"Delivery       : "
                    f"{counter_offer['delivery_days']} days"
                )

                print(
                    f"Decision ID    : "
                    f"{decision_id}"
                )

                return result

            # ---------------------------------------------
            # MAXIMUM ROUND CHECK
            # ---------------------------------------------

            if round_number >= max_rounds:
                break

            # ---------------------------------------------
            # BUYER MAKES A NEW COUNTER-OFFER
            # ---------------------------------------------

            next_buyer_offer = (
                self.generate_buyer_counter_offer(
                    current_offer=buyer_offer,
                    supplier_counter=counter_offer,
                    maximum_price=maximum_price,
                    maximum_delivery_days=
                        maximum_delivery_days
                )
            )

            print()
            print("BUYER AGENT COUNTER-OFFER")
            print("-" * 70)

            print(
                f"Buyer proposes "
                f"{next_buyer_offer['quantity']} units at "
                f"{next_buyer_offer['price']:.2f} per unit "
                f"with delivery within "
                f"{next_buyer_offer['delivery_days']} days."
            )

            # Save supplier offer as previous state
            # before starting the next bargaining round.
            previous_supplier_offer = counter_offer

            buyer_offer = next_buyer_offer

        # -------------------------------------------------
        # NEGOTIATION FAILED
        # -------------------------------------------------

        rejection_message = (
            "Negotiation failed because the buyer and "
            "supplier could not reach an agreement within "
            f"{max_rounds} rounds."
        )

        self.add_message(
            negotiation_id,
            "BUYER_AGENT",
            "REJECT",
            quantity,
            buyer_offer["price"],
            buyer_offer["delivery_days"],
            rejection_message
        )

        self.update_negotiation_status(
            negotiation_id,
            "FAILED"
        )

        result = {
            "negotiation_id": negotiation_id,
            "status": "FAILED",
            "rounds": max_rounds,
            "supplier_id": supplier_id,
            "supplier_name": supplier[
                "supplier_name"
            ],
            "quantity": quantity,
            "final_price": None,
            "counter_price": (
                counter_offer["price"]
                if "counter_offer" in locals()
                else None
            ),
            "delivery_days": None,
            "supplier_risk": float(
                supplier["risk_score"]
            ),
            "decision_id": None
        }

        self.log_action(
            "multi_round_negotiation",
            {
                "negotiation_id": negotiation_id,
                "product_id": product_id,
                "supplier_id": supplier_id,
                "quantity": quantity,
                "maximum_price": maximum_price,
                "maximum_delivery_days":
                    maximum_delivery_days,
                "max_rounds": max_rounds
            },
            result
        )

        print()
        print("=" * 70)
        print("NEGOTIATION FAILED")
        print("=" * 70)

        print(
            f"Negotiation ID : "
            f"{negotiation_id}"
        )

        print(
            f"Rounds         : "
            f"{max_rounds}"
        )

        print(
            "No agreement was reached."
        )

        return result

# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 70)
    print("TESTING NEGOTIATION AGENT")
    print("=" * 70)

    try:

        agent = NegotiationAgent()

        # -------------------------------------------------
        # Test with real MySQL product and supplier
        # -------------------------------------------------

        result = agent.negotiate(
            product_id=1,
            supplier_id=1,
            quantity=500,
            maximum_price=1300.00,
            maximum_delivery_days=7
        )

        print()
        print("Negotiation Agent test completed successfully.")

    except Exception as e:

        print()
        print("=" * 70)
        print("NEGOTIATION AGENT TEST FAILED")
        print("=" * 70)

        print(
            f"Error: {e}"
        )

        print()
        print(
            "Check that MySQL is running and the "
            "database tables are available."
        )
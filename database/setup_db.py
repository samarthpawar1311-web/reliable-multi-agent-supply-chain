import sys
from pathlib import Path

# Add project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mysql.connector
from backend.config import get_db_config, get_db_connection, DB_NAME
from backend.security import hash_password

def connect_server():
    """Connect to MySQL server without selecting a specific database."""
    cfg = get_db_config(database=None)
    return mysql.connector.connect(**cfg)

def connect_db():
    """Connect to target MySQL database."""
    return get_db_connection(database=DB_NAME)

def column_exists(cur, table, column):
    cur.execute(
        "SELECT COUNT(*) n FROM information_schema.columns WHERE table_schema=%s AND table_name=%s AND column_name=%s",
        (DB_NAME, table, column),
    )
    return cur.fetchone()["n"] > 0

def main():
    print(f"Connecting to MySQL server to ensure database '{DB_NAME}' exists...")
    c = connect_server()
    cur = c.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    cur.close()
    c.close()

    c = connect_db()
    cur = c.cursor(dictionary=True)

    tables = [
        (
            "suppliers",
            """CREATE TABLE IF NOT EXISTS suppliers(
                supplier_id INT AUTO_INCREMENT PRIMARY KEY,
                supplier_name VARCHAR(100) NOT NULL,
                location VARCHAR(150),
                reliability_score DECIMAL(5,2) DEFAULT 0,
                average_lead_time DECIMAL(10,2) DEFAULT 0,
                capacity INT DEFAULT 0,
                risk_score DECIMAL(5,4) DEFAULT 0,
                status ENUM('ACTIVE','INACTIVE') DEFAULT 'ACTIVE',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "products",
            """CREATE TABLE IF NOT EXISTS products(
                product_id INT AUTO_INCREMENT PRIMARY KEY,
                product_name VARCHAR(150) NOT NULL,
                category VARCHAR(100),
                unit_cost DECIMAL(12,2) NOT NULL,
                safety_stock INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "inventory",
            """CREATE TABLE IF NOT EXISTS inventory(
                inventory_id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                current_quantity INT DEFAULT 0,
                quantity INT DEFAULT 0,
                reserved_quantity INT DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY(product_id) REFERENCES products(product_id) ON DELETE CASCADE
            )""",
        ),
        (
            "supplier_performance",
            """CREATE TABLE IF NOT EXISTS supplier_performance(
                performance_id INT AUTO_INCREMENT PRIMARY KEY,
                supplier_id INT NOT NULL,
                order_id VARCHAR(100),
                promised_days INT,
                actual_days INT,
                promised_quantity INT,
                delivered_quantity INT,
                quality_score DECIMAL(6,2),
                delay_flag INT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(supplier_id) REFERENCES suppliers(supplier_id) ON DELETE CASCADE
            )""",
        ),
        (
            "demand_history",
            """CREATE TABLE IF NOT EXISTS demand_history(
                demand_id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT,
                demand_date DATE,
                quantity INT,
                FOREIGN KEY(product_id) REFERENCES products(product_id) ON DELETE SET NULL
            )""",
        ),
        (
            "risk_predictions",
            """CREATE TABLE IF NOT EXISTS risk_predictions(
                prediction_id INT AUTO_INCREMENT PRIMARY KEY,
                order_id VARCHAR(100),
                risk_probability DECIMAL(8,6),
                risk_level VARCHAR(30),
                model_name VARCHAR(120),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "users",
            """CREATE TABLE IF NOT EXISTS users(
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                full_name VARCHAR(120) NOT NULL,
                email VARCHAR(190) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                role ENUM('CUSTOMER','SUPPLIER','ADMIN') NOT NULL,
                supplier_id INT NULL,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "customers",
            """CREATE TABLE IF NOT EXISTS customers(
                customer_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL UNIQUE,
                company_name VARCHAR(150) NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )""",
        ),
        (
            "procurement_requests",
            """CREATE TABLE IF NOT EXISTS procurement_requests(
                request_id INT AUTO_INCREMENT PRIMARY KEY,
                customer_id INT NOT NULL,
                product_id INT NOT NULL,
                quantity INT NOT NULL,
                required_delivery_days INT NOT NULL,
                maximum_price DECIMAL(12,2) NOT NULL,
                decision VARCHAR(60),
                delivery_risk DECIMAL(8,6),
                supplier_risk DECIMAL(8,6),
                combined_risk DECIMAL(8,6),
                risk_level VARCHAR(30),
                selected_supplier_id INT NULL,
                status ENUM('ANALYZING','OPEN','NEGOTIATING','ACCEPTED','REJECTED','CANCELLED','FAILED') DEFAULT 'ANALYZING',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )""",
        ),
        (
            "negotiations",
            """CREATE TABLE IF NOT EXISTS negotiations(
                negotiation_id INT AUTO_INCREMENT PRIMARY KEY,
                request_id INT NULL,
                product_id INT NOT NULL,
                supplier_id INT NOT NULL,
                customer_id INT NULL,
                requested_quantity INT NOT NULL,
                maximum_price DECIMAL(12,2),
                maximum_delivery_days INT,
                status ENUM('ONGOING','ACCEPTED','REJECTED','FAILED') DEFAULT 'ONGOING',
                current_round INT DEFAULT 0,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP NULL
            )""",
        ),
        (
            "offers",
            """CREATE TABLE IF NOT EXISTS offers(
                offer_id INT AUTO_INCREMENT PRIMARY KEY,
                request_id INT NOT NULL,
                negotiation_id INT NULL,
                sender_user_id INT NOT NULL,
                sender_role ENUM('CUSTOMER','SUPPLIER') NOT NULL,
                round_no INT NOT NULL,
                quantity INT NOT NULL,
                unit_price DECIMAL(12,2) NOT NULL,
                delivery_days INT NOT NULL,
                action ENUM('OFFER','COUNTER','ACCEPT','REJECT') NOT NULL,
                reason VARCHAR(255),
                ai_recommendation VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(request_id) REFERENCES procurement_requests(request_id) ON DELETE CASCADE,
                FOREIGN KEY(sender_user_id) REFERENCES users(user_id)
            )""",
        ),
        (
            "negotiation_messages",
            """CREATE TABLE IF NOT EXISTS negotiation_messages(
                message_id INT AUTO_INCREMENT PRIMARY KEY,
                negotiation_id INT NOT NULL,
                sender_type ENUM('BUYER_AGENT','SUPPLIER_AGENT','CUSTOMER','SUPPLIER') NOT NULL,
                message_type ENUM('OFFER','COUNTER_OFFER','ACCEPT','REJECT','INFO') NOT NULL,
                quantity INT,
                price DECIMAL(12,2),
                delivery_days INT,
                message_text TEXT,
                round_no INT DEFAULT 1,
                sender_user_id INT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(negotiation_id) REFERENCES negotiations(negotiation_id) ON DELETE CASCADE
            )""",
        ),
        (
            "decisions",
            """CREATE TABLE IF NOT EXISTS decisions(
                decision_id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT,
                selected_supplier_id INT,
                quantity INT NOT NULL,
                final_price DECIMAL(12,2),
                expected_delivery_days INT,
                risk_score DECIMAL(6,5),
                decision_reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "orders",
            """CREATE TABLE IF NOT EXISTS orders(
                order_id INT AUTO_INCREMENT PRIMARY KEY,
                request_id INT NULL,
                customer_id INT NULL,
                product_id INT,
                supplier_id INT,
                quantity INT,
                unit_price DECIMAL(12,2),
                offered_price DECIMAL(12,2),
                delivery_days INT,
                expected_delivery_date DATE NULL,
                actual_delivery_date DATE NULL,
                status VARCHAR(40) DEFAULT 'CONFIRMED',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "agent_logs",
            """CREATE TABLE IF NOT EXISTS agent_logs(
                log_id INT AUTO_INCREMENT PRIMARY KEY,
                agent_name VARCHAR(100) NOT NULL,
                action VARCHAR(150) NOT NULL,
                input_data JSON,
                output_data JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
        (
            "platform_sessions",
            """CREATE TABLE IF NOT EXISTS platform_sessions(
                session_token CHAR(64) PRIMARY KEY,
                user_id INT NOT NULL,
                expires_at DATETIME NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )""",
        ),
    ]

    for name, sql in tables:
        cur.execute(sql)
    c.commit()

    # Apply schema migrations for existing database columns
    column_migrations = [
        ("negotiations", "customer_id", "INT NULL"),
        ("negotiations", "request_id", "INT NULL"),
        ("negotiations", "current_round", "INT DEFAULT 0"),
        ("negotiation_messages", "round_no", "INT DEFAULT 1"),
        ("negotiation_messages", "sender_user_id", "INT NULL"),
        ("orders", "request_id", "INT NULL"),
        ("orders", "customer_id", "INT NULL"),
        ("orders", "unit_price", "DECIMAL(12,2) NULL"),
        ("orders", "delivery_days", "INT NULL"),
        ("inventory", "current_quantity", "INT DEFAULT 0"),
        ("inventory", "quantity", "INT DEFAULT 0"),
    ]
    for table, column, definition in column_migrations:
        if not column_exists(cur, table, column):
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    # Synchronize inventory quantity columns if needed
    if column_exists(cur, "inventory", "current_quantity") and column_exists(cur, "inventory", "quantity"):
        cur.execute("UPDATE inventory SET quantity = current_quantity WHERE quantity = 0 AND current_quantity > 0")
        cur.execute("UPDATE inventory SET current_quantity = quantity WHERE current_quantity = 0 AND quantity > 0")

    # Update enum for negotiation_messages if needed
    try:
        cur.execute("ALTER TABLE negotiation_messages MODIFY COLUMN sender_type ENUM('BUYER_AGENT','SUPPLIER_AGENT','CUSTOMER','SUPPLIER') NOT NULL")
    except Exception:
        pass

    # Update enum for procurement_requests status
    try:
        cur.execute("ALTER TABLE procurement_requests MODIFY COLUMN status ENUM('ANALYZING','OPEN','NEGOTIATING','ACCEPTED','REJECTED','CANCELLED','FAILED') DEFAULT 'ANALYZING'")
    except Exception:
        pass

    # Seed suppliers (100 verified suppliers)
    from database.seed_100_suppliers import SUPPLIERS_100
    all_suppliers = SUPPLIERS_100
    cur.execute("SELECT supplier_name FROM suppliers")
    existing_suppliers = {r["supplier_name"].lower() for r in cur.fetchall()}
    for s_name, loc, rel, lt, cap, rsk in all_suppliers:
        if s_name.lower() not in existing_suppliers:
            cur.execute(
                "INSERT INTO suppliers(supplier_name,location,reliability_score,average_lead_time,capacity,risk_score) VALUES(%s,%s,%s,%s,%s,%s)",
                (s_name, loc, rel, lt, cap, rsk),
            )

    # Seed products (across multiple categories)
    all_products = [
        ("Industrial Sensor", "Electronics", 1200, 200),
        ("Control Module", "Electronics", 2500, 100),
        ("Power Controller", "Electrical", 1800, 150),
        ("IoT Gateway Unit", "Electronics", 3200, 80),
        ("Precision Servomotor", "Machinery", 4500, 60),
        ("High-Torque Actuator", "Machinery", 3800, 75),
        ("Heavy Duty Alloy Casing", "Materials", 950, 300),
        ("Lithium Power Pack", "Electrical", 5400, 50),
    ]
    cur.execute("SELECT product_name FROM products")
    existing_products = {r["product_name"].lower() for r in cur.fetchall()}
    for p_name, cat, cost, safety in all_products:
        if p_name.lower() not in existing_products:
            cur.execute(
                "INSERT INTO products(product_name,category,unit_cost,safety_stock) VALUES(%s,%s,%s,%s)",
                (p_name, cat, cost, safety),
            )

    # Ensure all products have an inventory record
    cur.execute("SELECT product_id FROM products")
    all_prod_ids = [row["product_id"] for row in cur.fetchall()]
    for pid in all_prod_ids:
        cur.execute("SELECT COUNT(*) n FROM inventory WHERE product_id=%s", (pid,))
        if cur.fetchone()["n"] == 0:
            cur.execute(
                "INSERT INTO inventory(product_id,current_quantity,quantity,reserved_quantity) VALUES(%s, 350, 350, 0)",
                (pid,),
            )

    # Seed demo users (Customer, Admin, and all 100 Suppliers)
    cur.execute("SELECT email FROM users")
    existing_emails = {r["email"].lower() for r in cur.fetchall()}

    # Base demo users
    base_users = [
        ("Demo Customer", "customer@demo.local", "Customer@123", "CUSTOMER", None),
        ("System Admin", "admin@demo.local", "Admin@123", "ADMIN", None),
    ]
    for name, email, pwd, role, sid in base_users:
        if email.lower() not in existing_emails:
            cur.execute(
                "INSERT INTO users(full_name,email,password_hash,role,supplier_id) VALUES(%s,%s,%s,%s,%s)",
                (name, email, hash_password(pwd), role, sid),
            )
            uid = cur.lastrowid
            if role == "CUSTOMER":
                cur.execute(
                    "INSERT INTO customers(user_id,company_name) VALUES(%s,%s)",
                    (uid, "Apex Industrial Solutions Pvt Ltd"),
                )

    # Create supplier users for all suppliers
    cur.execute("SELECT supplier_id, supplier_name FROM suppliers ORDER BY supplier_id")
    for s in cur.fetchall():
        s_email = f"supplier{s['supplier_id']}@demo.local"
        if s_email.lower() not in existing_emails:
            cur.execute(
                "INSERT INTO users(full_name,email,password_hash,role,supplier_id) VALUES(%s,%s,%s,%s,%s)",
                (s["supplier_name"], s_email, hash_password("Supplier@123"), "SUPPLIER", s["supplier_id"]),
            )

    # Ensure the customer row exists for customer@demo.local
    cur.execute("SELECT user_id FROM users WHERE role='CUSTOMER' LIMIT 1")
    cust_user = cur.fetchone()
    if cust_user:
        cur.execute("SELECT COUNT(*) n FROM customers WHERE user_id=%s", (cust_user["user_id"],))
        if cur.fetchone()["n"] == 0:
            cur.execute(
                "INSERT INTO customers(user_id,company_name) VALUES(%s,%s)",
                (cust_user["user_id"], "Apex Industrial Solutions Pvt Ltd"),
            )

    # Ensure supplier_performance records exist for all active suppliers
    cur.execute("SELECT supplier_id, supplier_name, reliability_score, average_lead_time, risk_score FROM suppliers")
    active_sups = cur.fetchall()
    for s in active_sups:
        sid = s["supplier_id"]
        cur.execute("SELECT COUNT(*) AS n FROM supplier_performance WHERE supplier_id=%s", (sid,))
        rec_count = cur.fetchone()["n"]
        if rec_count < 50:
            # Generate realistic sample performance records consistent with supplier attributes
            import random
            avg_lt = int(float(s["average_lead_time"] or 7))
            rel = float(s["reliability_score"] or 90) / 100.0
            rsk = float(s["risk_score"] or 0.1)

            perf_rows = []
            for i in range(150):
                promised = max(3, avg_lt + random.randint(-1, 2))
                is_delay = 1 if random.random() > rel else 0
                actual = promised + random.randint(1, 4) if is_delay else max(2, promised - random.randint(0, 1))
                qty_prom = random.choice([50, 100, 150, 200, 250, 500])
                qty_del = qty_prom if not (random.random() < rsk * 0.5) else int(qty_prom * random.uniform(0.7, 0.95))
                quality = round(random.uniform(85.0, 99.5) if not is_delay else random.uniform(70.0, 88.0), 2)
                perf_rows.append((
                    sid,
                    None,
                    promised,
                    actual,
                    qty_prom,
                    qty_del,
                    quality,
                    is_delay
                ))
            cur.executemany(
                """
                INSERT INTO supplier_performance(
                    supplier_id, order_id, promised_days, actual_days,
                    promised_quantity, delivered_quantity, quality_score, delay_flag
                ) VALUES(%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                perf_rows
            )

    c.commit()
    cur.close()
    c.close()
    print("Database setup and migration completed successfully.")

if __name__ == "__main__":
    main()

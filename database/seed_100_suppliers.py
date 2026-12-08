import sys
import os
from pathlib import Path
import random

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mysql.connector
from backend.config import get_db_connection, DB_NAME
from backend.security import hash_password

# 100 Verified Industrial Suppliers
SUPPLIERS_100 = [
    # 1 - 10: Original Greek Suppliers
    ("Supplier Alpha", "Pune", 96.00, 7.00, 5000, 0.08),
    ("Supplier Beta", "Mumbai", 82.00, 11.00, 7000, 0.21),
    ("Supplier Gamma", "Nashik", 89.00, 9.00, 4500, 0.15),
    ("Supplier Delta", "Ahmedabad", 74.00, 14.00, 9000, 0.32),
    ("Supplier Epsilon", "Bengaluru", 98.00, 5.00, 6000, 0.05),
    ("Supplier Zeta", "Chennai", 91.00, 8.00, 7500, 0.12),
    ("Supplier Eta", "Delhi NCR", 94.00, 6.00, 5500, 0.09),
    ("Supplier Theta", "Hyderabad", 86.00, 10.00, 8000, 0.18),
    ("Supplier Iota", "Kolkata", 78.00, 13.00, 10000, 0.27),
    ("Supplier Kappa", "Coimbatore", 93.00, 7.00, 6200, 0.11),

    # 11 - 24: Greek Extension
    ("Supplier Lambda", "Vadodara", 95.50, 6.00, 5800, 0.07),
    ("Supplier Mu", "Gurugram", 88.00, 8.00, 6500, 0.14),
    ("Supplier Nu", "Surat", 92.00, 7.00, 7200, 0.10),
    ("Supplier Xi", "Jaipur", 85.00, 10.00, 8500, 0.19),
    ("Supplier Omicron", "Noida", 90.00, 8.00, 6000, 0.13),
    ("Supplier Pi", "Faridabad", 87.50, 9.00, 7800, 0.16),
    ("Supplier Rho", "Indore", 93.50, 6.50, 5200, 0.09),
    ("Supplier Sigma", "Nagpur", 83.00, 11.50, 9200, 0.22),
    ("Supplier Tau", "Bhopal", 86.50, 9.50, 6800, 0.17),
    ("Supplier Upsilon", "Visakhapatnam", 89.50, 8.50, 7400, 0.13),
    ("Supplier Phi", "Kochi", 94.00, 6.00, 5600, 0.08),
    ("Supplier Chi", "Ludhiana", 84.50, 10.50, 8200, 0.20),
    ("Supplier Psi", "Kanpur", 79.00, 12.50, 9500, 0.26),
    ("Supplier Omega", "Rajkot", 97.00, 5.50, 6100, 0.06),

    # 25 - 50: Precision Engineering & Core Component Leaders
    ("Apex Global Tech", "Sanand", 98.50, 4.50, 6800, 0.04),
    ("Bharat Precision Forge", "Jamshedpur", 92.50, 7.50, 11000, 0.11),
    ("Titan Heavy Industries", "Hosur", 96.00, 6.00, 8500, 0.07),
    ("Zenith Advanced Dynamics", "Bengaluru", 97.50, 5.00, 7200, 0.05),
    ("Quantum Micro-Sensors", "Hyderabad", 95.00, 6.50, 4800, 0.08),
    ("Sterling Metal Works", "Belagavi", 88.50, 8.50, 6400, 0.14),
    ("Vardhman Electronics", "Chandigarh", 91.00, 7.00, 5900, 0.12),
    ("Synergy Automation Corp", "Chennai", 94.50, 6.00, 7600, 0.08),
    ("Dynamic Drive Systems", "Mysuru", 90.50, 8.00, 6300, 0.12),
    ("Precision Machining Ltd", "Aurangabad", 86.00, 9.50, 7100, 0.18),
    ("Continental Components", "Pune", 96.50, 5.50, 8000, 0.06),
    ("NexGen Power Modules", "Noida", 93.00, 7.00, 5400, 0.10),
    ("Vayu Aerospace Parts", "Bengaluru", 99.00, 4.00, 3500, 0.03),
    ("Orbit Electricals", "Vadodara", 87.00, 9.00, 7900, 0.16),
    ("Trident Fasteners", "Ludhiana", 85.50, 10.00, 12000, 0.19),
    ("Paramount Castings", "Kolhapur", 88.00, 8.50, 9500, 0.15),
    ("Matrix Robotics Solutions", "Gurugram", 95.00, 5.50, 4200, 0.07),
    ("Hindusthan Bearings", "Ranchi", 84.00, 11.00, 8800, 0.21),
    ("Falcon Toolings", "Faridabad", 89.00, 8.00, 6700, 0.14),
    ("Radiant Energy Packs", "Ahmedabad", 92.50, 6.50, 5800, 0.10),
    ("Surya Photovoltaics", "Jaipur", 90.00, 7.50, 6400, 0.13),
    ("Kirloskar Flow Systems", "Nashik", 94.00, 6.50, 7500, 0.09),
    ("Godrej Precision Equip", "Mumbai", 95.50, 6.00, 7000, 0.07),
    ("Tata Advanced Materials", "Hosur", 97.00, 5.00, 8200, 0.05),
    ("Larsen Micro-Engines", "Hazira", 98.00, 4.80, 7500, 0.04),
    ("Mahindra Component Works", "Chakan", 93.50, 6.80, 8900, 0.09),

    # 51 - 75: Automotive, Heavy Machinery & Electronics Giants
    ("Bajaj Precision Tools", "Waluj", 91.50, 7.50, 6800, 0.11),
    ("Lucas TVS Alternators", "Chennai", 94.00, 6.20, 8500, 0.08),
    ("Sundram Fasteners Tech", "Madurai", 95.00, 5.80, 10500, 0.07),
    ("Bharat Forge Advanced", "Baramati", 96.50, 5.20, 9800, 0.06),
    ("Ashoka Machine Tools", "Batala", 83.50, 11.00, 7200, 0.22),
    ("Crompton Industrial Drives", "Bhopal", 90.00, 8.00, 6400, 0.13),
    ("Havells Switchgear Tech", "Haridwar", 93.50, 6.50, 7800, 0.09),
    ("Schneider Grid Systems", "Bengaluru", 97.00, 5.00, 6200, 0.05),
    ("ABB Power Converters", "Vadodara", 96.00, 5.50, 5900, 0.07),
    ("Siemens Industrial Gear", "Kalwa", 97.50, 4.80, 6600, 0.05),
    ("Bosch Motion Solutions", "Bidadi", 98.00, 4.50, 7400, 0.04),
    ("Denso Thermal Systems", "Manesar", 94.50, 6.00, 8200, 0.08),
    ("Valeo Friction Materials", "Sanand", 92.00, 7.00, 7600, 0.11),
    ("Magna Stamping Works", "Sanand", 91.00, 7.50, 11500, 0.12),
    ("Motherson Wiring Tech", "Noida", 95.00, 5.80, 13000, 0.07),
    ("Endurance Auto Systems", "Pithampur", 89.50, 8.00, 8400, 0.14),
    ("Uno Minda Electronics", "Bawal", 93.00, 6.50, 7900, 0.10),
    ("Gabriel Shock Absorbers", "Khadki", 92.50, 6.80, 7100, 0.10),
    ("Subros Thermal Devices", "Noida", 88.50, 8.20, 6500, 0.15),
    ("Lumax Automotive Lighting", "Dharuhera", 90.00, 7.80, 8300, 0.13),
    ("Varroc Lighting Systems", "Chakan", 93.00, 6.50, 8700, 0.10),
    ("Jamna Auto Springs", "Yamuna Nagar", 87.50, 9.00, 10200, 0.16),
    ("Rane Steering Systems", "Puducherry", 94.00, 6.20, 6900, 0.08),
    ("Suprajit Cables", "Bengaluru", 95.50, 5.50, 12500, 0.06),
    ("Sandhar Locking Systems", "Gurugram", 89.00, 8.00, 7500, 0.14),

    # 76 - 100: Raw Materials, Structural Alloys, Advanced Logistics & Rubber
    ("Sharda Motor Exhaust", "Greater Noida", 88.00, 8.50, 8100, 0.15),
    ("Jay Bharat Maruti Stampings", "Gurugram", 92.00, 7.00, 9400, 0.11),
    ("Omax Auto Heavy Parts", "Dharuhera", 85.00, 10.00, 8600, 0.19),
    ("Fiem Industries Tech", "Kundli", 89.50, 8.00, 6300, 0.14),
    ("Munjal Showa Dampers", "Manesar", 93.50, 6.50, 7700, 0.09),
    ("Rico Auto Machined Parts", "Dharuhera", 87.00, 9.00, 8900, 0.16),
    ("Sona BLW Precision", "Gurugram", 96.00, 5.20, 8200, 0.06),
    ("BKT Industrial Wheels", "Waluj", 91.00, 7.50, 9500, 0.12),
    ("Balkrishna Heavy Tyres", "Bhuj", 90.00, 8.00, 11000, 0.13),
    ("MRF Conveyor Belts", "Arakkonam", 94.50, 6.20, 10800, 0.08),
    ("Apollo Tyres Industrial", "Limda", 93.00, 6.80, 9900, 0.10),
    ("CEAT Specialized Drives", "Halol", 91.50, 7.20, 8500, 0.11),
    ("JK Tyre Engineered Rubber", "Kankroli", 89.00, 8.20, 9200, 0.14),
    ("TVS Srichakra Mouldings", "Madurai", 93.50, 6.50, 7800, 0.09),
    ("Wheels India Heavy Rims", "Sriperumbudur", 94.00, 6.00, 8600, 0.08),
    ("Steel Strips Wheel Works", "Dappar", 86.50, 9.50, 9300, 0.17),
    ("Kalyani Strategic Alloys", "Pune", 97.00, 5.00, 9600, 0.05),
    ("Mukand Industrial Steels", "Thane", 88.00, 8.80, 11200, 0.15),
    ("Jindal Stainless Precision", "Hisar", 95.00, 6.00, 14000, 0.07),
    ("SAIL Alloy Steels", "Durgapur", 84.00, 11.00, 16000, 0.21),
    ("RINL Long Products", "Visakhapatnam", 87.00, 9.50, 15000, 0.16),
    ("Hindalco Extrusions", "Renukoot", 93.50, 6.50, 13500, 0.09),
    ("Nalco Smelter Components", "Angul", 89.00, 8.50, 12800, 0.14),
    ("Vedanta Aluminium Works", "Jharsuguda", 92.00, 7.00, 18000, 0.11),
    ("Century Metal Recycling", "Tatarpur", 88.50, 8.50, 14500, 0.15),
]

def seed_database():
    print(f"Total suppliers defined: {len(SUPPLIERS_100)}")
    c = get_db_connection(database=DB_NAME)
    cur = c.cursor(dictionary=True)

    try:
        # 1. Insert/Update all 100 suppliers
        cur.execute("SELECT supplier_id, supplier_name FROM suppliers")
        existing = {r["supplier_name"].lower(): r["supplier_id"] for r in cur.fetchall()}

        for s_name, loc, rel, lt, cap, rsk in SUPPLIERS_100:
            if s_name.lower() in existing:
                # Update attributes to ensure consistency
                cur.execute(
                    """
                    UPDATE suppliers 
                    SET location=%s, reliability_score=%s, average_lead_time=%s, capacity=%s, risk_score=%s, status='ACTIVE'
                    WHERE supplier_name=%s
                    """,
                    (loc, rel, lt, cap, rsk, s_name)
                )
            else:
                cur.execute(
                    """
                    INSERT INTO suppliers (supplier_name, location, reliability_score, average_lead_time, capacity, risk_score, status)
                    VALUES (%s, %s, %s, %s, %s, %s, 'ACTIVE')
                    """,
                    (s_name, loc, rel, lt, cap, rsk)
                )

        c.commit()

        # Fetch all suppliers map
        cur.execute("SELECT supplier_id, supplier_name FROM suppliers ORDER BY supplier_id")
        sup_rows = cur.fetchall()
        print(f"Total suppliers in DB now: {len(sup_rows)}")

        # 2. Ensure each supplier has an active user account in `users` table
        cur.execute("SELECT email FROM users")
        existing_emails = {r["email"].lower() for r in cur.fetchall()}

        users_to_insert = []
        pwd_hash = hash_password("Supplier@123")

        for s in sup_rows:
            sid = s["supplier_id"]
            email = f"supplier{sid}@demo.local"
            if email.lower() not in existing_emails:
                users_to_insert.append((
                    s["supplier_name"],
                    email,
                    pwd_hash,
                    "SUPPLIER",
                    sid
                ))

        if users_to_insert:
            cur.executemany(
                "INSERT INTO users (full_name, email, password_hash, role, supplier_id) VALUES (%s, %s, %s, %s, %s)",
                users_to_insert
            )
            c.commit()
            print(f"Created {len(users_to_insert)} new supplier login accounts (supplierX@demo.local / Supplier@123).")

        # 3. Ensure supplier_performance records exist for all suppliers (at least 100 records each)
        cur.execute("SELECT supplier_id, supplier_name, reliability_score, average_lead_time, risk_score FROM suppliers")
        all_sups = cur.fetchall()

        perf_inserts = []
        random.seed(42)

        for s in all_sups:
            sid = s["supplier_id"]
            cur.execute("SELECT COUNT(*) AS n FROM supplier_performance WHERE supplier_id=%s", (sid,))
            cnt = cur.fetchone()["n"]
            if cnt < 50:
                avg_lt = int(float(s["average_lead_time"] or 7))
                rel = float(s["reliability_score"] or 90) / 100.0
                rsk = float(s["risk_score"] or 0.1)

                for _ in range(150):
                    promised = max(3, avg_lt + random.randint(-1, 2))
                    is_delay = 1 if random.random() > rel else 0
                    actual = promised + random.randint(1, 4) if is_delay else max(2, promised - random.randint(0, 1))
                    qty_prom = random.choice([50, 100, 150, 200, 250, 500])
                    qty_del = qty_prom if not (random.random() < rsk * 0.5) else int(qty_prom * random.uniform(0.7, 0.95))
                    quality = round(random.uniform(85.0, 99.5) if not is_delay else random.uniform(70.0, 88.0), 2)
                    perf_inserts.append((
                        sid,
                        None,
                        promised,
                        actual,
                        qty_prom,
                        qty_del,
                        quality,
                        is_delay
                    ))

        if perf_inserts:
            print(f"Generating {len(perf_inserts)} performance telemetry records across suppliers...")
            cur.executemany(
                """
                INSERT INTO supplier_performance (
                    supplier_id, order_id, promised_days, actual_days,
                    promised_quantity, delivered_quantity, quality_score, delay_flag
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                perf_inserts
            )
            c.commit()

        # Generate standalone SQL script
        sql_path = PROJECT_ROOT / "database" / "seed_100_suppliers.sql"
        with open(sql_path, "w", encoding="utf-8") as f:
            f.write("-- =====================================================\n")
            f.write("-- 100 VERIFIED INDUSTRIAL SUPPLIERS SEED SCRIPT\n")
            f.write("-- Multi-Agent Supply Chain Management Platform\n")
            f.write("-- =====================================================\n\n")
            f.write("USE supply_chain_ai;\n\n")
            f.write("INSERT INTO suppliers (supplier_name, location, reliability_score, average_lead_time, capacity, risk_score, status)\nVALUES\n")
            values = []
            for s_name, loc, rel, lt, cap, rsk in SUPPLIERS_100:
                values.append(f"  ('{s_name}', '{loc}', {rel:.2f}, {lt:.2f}, {cap}, {rsk:.4f}, 'ACTIVE')")
            f.write(",\n".join(values))
            f.write("\nON DUPLICATE KEY UPDATE\n")
            f.write("  location=VALUES(location),\n")
            f.write("  reliability_score=VALUES(reliability_score),\n")
            f.write("  average_lead_time=VALUES(average_lead_time),\n")
            f.write("  capacity=VALUES(capacity),\n")
            f.write("  risk_score=VALUES(risk_score),\n")
            f.write("  status='ACTIVE';\n\n")

        print(f"Generated standalone SQL file: {sql_path}")
        print("ALL 100 SUPPLIERS SEEDED SUCCESSFULLY IN MYSQL!")

    finally:
        cur.close()
        c.close()

if __name__ == "__main__":
    seed_database()

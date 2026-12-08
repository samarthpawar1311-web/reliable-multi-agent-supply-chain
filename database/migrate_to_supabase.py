"""
Create Supabase PostgreSQL schema and migrate data from local MySQL
(`supply_chain_ai`) into Supabase PostgreSQL, preserving IDs and resetting sequences.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
import mysql.connector
import psycopg2
from psycopg2.extras import execute_values

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import (
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    _parse_postgres_url,
    _SERIAL_PKS,
)


def main():
    pg_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("SUPABASE_DB_URL")
        or os.getenv("POSTGRES_URL")
        or ""
    ).strip()
    if not pg_url:
        raise RuntimeError("DATABASE_URL (or SUPABASE_DB_URL) environment variable is required.")

    pg_cfg = _parse_postgres_url(pg_url)
    print(f"Connecting to Supabase PostgreSQL at {pg_cfg['host']}:{pg_cfg['port']}...")
    pg_conn = psycopg2.connect(**pg_cfg)
    pg_cur = pg_conn.cursor()

    schema_sql = (PROJECT_ROOT / "database" / "supabase_schema.sql").read_text(encoding="utf-8")
    pg_cur.execute(schema_sql)
    pg_conn.commit()
    print("Supabase schema created/verified.")

    # Connect to local MySQL to transfer real data
    print(f"Connecting to local MySQL '{DB_NAME}' at {DB_HOST}:{DB_PORT}...")
    my_conn = mysql.connector.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD, database=DB_NAME
    )
    my_cur = my_conn.cursor()

    def copy_table(table: str, cols: list[str], where_sql: str = "", page_size: int = 2000, transform=None):
        pg_cur.execute(f"SELECT COUNT(*) FROM {table}")
        existing = pg_cur.fetchone()[0]
        if existing > 0:
            print(f"  [SKIP] {table}: already has {existing:,} rows in Supabase.")
            return

        col_sql = ", ".join(cols)
        my_cur.execute(f"SELECT {col_sql} FROM {table} {where_sql}")
        total = 0
        while True:
            batch = my_cur.fetchmany(page_size)
            if not batch:
                break
            if transform:
                batch = [transform(r) for r in batch]
            placeholders = ", ".join(["%s"] * len(cols))
            execute_values(
                pg_cur,
                f"INSERT INTO {table} ({col_sql}) VALUES %s ON CONFLICT DO NOTHING",
                batch,
                template=f"({placeholders})",
                page_size=page_size,
            )
            pg_conn.commit()
            total += len(batch)
        print(f"  [OK] {table}: migrated {total:,} rows.")

    copy_table(
        "suppliers",
        ["supplier_id", "supplier_name", "location", "reliability_score", "average_lead_time", "capacity", "risk_score", "status", "created_at"],
    )
    copy_table(
        "products",
        ["product_id", "product_name", "category", "unit_cost", "safety_stock", "created_at"],
    )
    copy_table(
        "inventory",
        ["inventory_id", "product_id", "current_quantity", "quantity", "reserved_quantity", "last_updated"],
    )
    copy_table(
        "users",
        ["user_id", "full_name", "email", "password_hash", "role", "supplier_id", "is_active", "created_at"],
        transform=lambda r: (r[0], r[1], r[2], r[3], r[4], r[5], bool(r[6]), r[7]),
    )
    copy_table("customers", ["customer_id", "user_id", "company_name"])
    copy_table(
        "procurement_requests",
        ["request_id", "customer_id", "product_id", "quantity", "required_delivery_days", "maximum_price", "decision", "delivery_risk", "supplier_risk", "combined_risk", "risk_level", "selected_supplier_id", "status", "created_at", "updated_at"],
    )
    copy_table(
        "negotiations",
        ["negotiation_id", "request_id", "product_id", "supplier_id", "customer_id", "requested_quantity", "maximum_price", "maximum_delivery_days", "status", "current_round", "started_at", "completed_at"],
    )
    copy_table(
        "offers",
        ["offer_id", "request_id", "negotiation_id", "sender_user_id", "sender_role", "round_no", "quantity", "unit_price", "delivery_days", "action", "reason", "ai_recommendation", "created_at"],
    )
    copy_table(
        "negotiation_messages",
        ["message_id", "negotiation_id", "sender_type", "message_type", "quantity", "price", "delivery_days", "message_text", "round_no", "sender_user_id", "created_at"],
    )
    copy_table(
        "decisions",
        ["decision_id", "product_id", "selected_supplier_id", "quantity", "final_price", "expected_delivery_days", "risk_score", "decision_reason", "created_at"],
    )
    copy_table(
        "agent_logs",
        ["log_id", "agent_name", "action", "input_data", "output_data", "created_at"],
    )
    copy_table(
        "supplier_performance",
        ["performance_id", "supplier_id", "order_id", "promised_days", "actual_days", "promised_quantity", "delivered_quantity", "quality_score", "delay_flag", "recorded_at"],
        page_size=5000,
    )
    # Migrate representative historical orders (last 20,000 rows including all recent negotiation orders)
    copy_table(
        "orders",
        ["order_id", "request_id", "customer_id", "product_id", "supplier_id", "quantity", "unit_price", "offered_price", "delivery_days", "expected_delivery_date", "actual_delivery_date", "status", "created_at"],
        where_sql="ORDER BY order_id DESC LIMIT 20000",
        page_size=5000,
    )

    # Reset PostgreSQL SERIAL sequences to MAX(pk)
    for table, pk in _SERIAL_PKS.items():
        pg_cur.execute(
            f"SELECT setval(pg_get_serial_sequence(%s, %s), COALESCE((SELECT MAX({pk}) FROM {table}), 1), true)",
            (table, pk),
        )
    pg_conn.commit()
    print("All PostgreSQL SERIAL sequences synchronized.")

    my_cur.close()
    my_conn.close()
    pg_cur.close()
    pg_conn.close()
    print("Supabase migration completed successfully!")


if __name__ == "__main__":
    main()

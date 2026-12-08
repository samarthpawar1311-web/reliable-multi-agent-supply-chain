from datetime import datetime, timedelta
import secrets
import mysql.connector
from backend.security import hash_password

from backend.config import conn, get_db_connection



def seed_platform():
    c = conn(); cur = c.cursor(dictionary=True)
    try:
        cur.execute("SELECT COUNT(*) n FROM users")
        if cur.fetchone()['n'] == 0:
            customers = [('Demo Customer','customer@demo.local',hash_password('Customer@123'),'CUSTOMER',None),
                         ('System Admin','admin@demo.local',hash_password('Admin@123'),'ADMIN',None)]
            cur.executemany("INSERT INTO users(full_name,email,password_hash,role,supplier_id) VALUES(%s,%s,%s,%s,%s)", customers)
            cur.execute("SELECT supplier_id,supplier_name FROM suppliers ORDER BY supplier_id")
            suppliers = cur.fetchall()
            for s in suppliers:
                email = f"supplier{s['supplier_id']}@demo.local"
                cur.execute("INSERT INTO users(full_name,email,password_hash,role,supplier_id) VALUES(%s,%s,%s,'SUPPLIER',%s)",
                            (s['supplier_name'], email, hash_password('Supplier@123'), s['supplier_id']))
            cur.execute("SELECT user_id FROM users WHERE role='CUSTOMER' LIMIT 1")
            uid = cur.fetchone()['user_id']
            cur.execute("INSERT INTO customers(user_id,company_name) VALUES(%s,%s)",(uid,'Demo Procurement Pvt Ltd'))
        c.commit()
    finally:
        cur.close(); c.close()


def create_session(user_id):
    token = secrets.token_hex(32)
    c=conn(); cur=c.cursor()
    try:
        cur.execute("INSERT INTO platform_sessions(session_token,user_id,expires_at) VALUES(%s,%s,%s)",
                    (token,user_id,datetime.now()+timedelta(hours=12)))
        c.commit(); return token
    finally:
        cur.close(); c.close()

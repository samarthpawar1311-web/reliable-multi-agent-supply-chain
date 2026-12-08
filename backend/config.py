import os
import re
from pathlib import Path
from urllib.parse import unquote

# Project Root
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env():
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip())
        except Exception:
            pass


load_env()

# Database configuration with environment variable support
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("SUPABASE_DB_URL")
    or os.getenv("POSTGRES_URL")
    or ""
).strip()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "change_me")
DB_NAME = os.getenv("DB_NAME", "supply_chain_ai")

_SERIAL_PKS = {
    "users": "user_id",
    "customers": "customer_id",
    "suppliers": "supplier_id",
    "products": "product_id",
    "inventory": "inventory_id",
    "procurement_requests": "request_id",
    "negotiations": "negotiation_id",
    "offers": "offer_id",
    "negotiation_messages": "message_id",
    "decisions": "decision_id",
    "orders": "order_id",
    "agent_logs": "log_id",
    "risk_predictions": "risk_id",
    "supplier_performance": "performance_id",
    "demand_history": "demand_id",
}


def is_postgres() -> bool:
    url = (
        os.getenv("DATABASE_URL")
        or os.getenv("SUPABASE_DB_URL")
        or os.getenv("POSTGRES_URL")
        or DATABASE_URL
    ).strip()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _parse_postgres_url(url: str) -> dict:
    # Handle passwords containing literal '@' safely by splitting on the last '@'
    body = url.split("://", 1)[1]
    query_str = ""
    if "?" in body:
        body, query_str = body.split("?", 1)

    auth_part, host_part = body.rsplit("@", 1)
    user, password = auth_part.split(":", 1)
    user = unquote(user)
    password = unquote(password)

    if "/" in host_part:
        host_port, dbname = host_part.split("/", 1)
    else:
        host_port, dbname = host_part, "postgres"

    if ":" in host_port:
        host, port_str = host_port.rsplit(":", 1)
        port = int(port_str)
    else:
        host, port = host_port, 5432

    sslmode = "require"
    if "sslmode=" in query_str:
        for pair in query_str.split("&"):
            if pair.startswith("sslmode="):
                sslmode = pair.split("=", 1)[1] or "require"

    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "dbname": dbname or "postgres",
        "sslmode": sslmode,
        "connect_timeout": 10,
    }


def _translate_mysql_to_pg(sql: str) -> str:
    # SUM(col='VAL') -> SUM(CASE WHEN col='VAL' THEN 1 ELSE 0 END)
    sql = re.sub(
        r"\bSUM\s*\(\s*([a-zA-Z0-9_.]+)\s*=\s*('[^']*')\s*\)",
        r"SUM(CASE WHEN \1 = \2 THEN 1 ELSE 0 END)",
        sql,
        flags=re.IGNORECASE,
    )
    # DATEDIFF(a, b) -> (a::date - b::date)
    sql = re.sub(
        r"\bDATEDIFF\s*\(\s*([^,()]+?)\s*,\s*([^()]+?)\s*\)",
        r"(\1::date - \2::date)",
        sql,
        flags=re.IGNORECASE,
    )
    # u.is_active = 1 / is_active = 1 -> is_active = TRUE
    sql = re.sub(
        r"\b([a-zA-Z0-9_.]*is_active)\s*=\s*1\b",
        r"\1 = TRUE",
        sql,
        flags=re.IGNORECASE,
    )
    return sql


class _PgCursorWrapper:
    """Wraps a psycopg2 cursor so dictionary=True and lastrowid match MySQL."""

    def __init__(self, raw_cursor, is_dict: bool = False):
        self._cur = raw_cursor
        self._is_dict = is_dict
        self.lastrowid = None

    def execute(self, query: str, params=None):
        sql = _translate_mysql_to_pg(query)
        self.lastrowid = None

        # Detect single INSERT without RETURNING so cur.lastrowid works transparently
        stripped = sql.lstrip()
        m_ins = re.match(r"^INSERT\s+INTO\s+([a-zA-Z0-9_]+)\b", stripped, flags=re.IGNORECASE)
        added_returning_pk = None
        if m_ins and "RETURNING" not in sql.upper():
            tbl = m_ins.group(1).lower()
            pk = _SERIAL_PKS.get(tbl)
            if pk:
                sql = sql.rstrip().rstrip(";") + f" RETURNING {pk}"
                added_returning_pk = pk

        if params is None:
            self._cur.execute(sql)
        else:
            self._cur.execute(sql, params)

        if added_returning_pk:
            row = self._cur.fetchone()
            if row is not None:
                self.lastrowid = row[added_returning_pk] if self._is_dict else row[0]

        return self

    def executemany(self, query: str, seq_of_params):
        from psycopg2.extras import execute_batch

        sql = _translate_mysql_to_pg(query)
        execute_batch(self._cur, sql, seq_of_params, page_size=500)
        return self

    def fetchone(self):
        row = self._cur.fetchone()
        if row is not None and self._is_dict:
            return dict(row)
        return row

    def fetchall(self):
        rows = self._cur.fetchall()
        if self._is_dict:
            return [dict(r) for r in rows]
        return rows

    def close(self):
        self._cur.close()

    @property
    def rowcount(self):
        return self._cur.rowcount

    def __getattr__(self, item):
        return getattr(self._cur, item)


class _PgConnWrapper:
    """Wraps a psycopg2 connection with a MySQL-compatible .cursor(dictionary=...) API."""

    def __init__(self, raw_conn):
        self._conn = raw_conn

    def cursor(self, dictionary: bool = False):
        if dictionary:
            from psycopg2.extras import RealDictCursor

            return _PgCursorWrapper(self._conn.cursor(cursor_factory=RealDictCursor), is_dict=True)
        return _PgCursorWrapper(self._conn.cursor(), is_dict=False)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __getattr__(self, item):
        return getattr(self._conn, item)


def get_db_config(database=DB_NAME):
    if is_postgres():
        url = (
            os.getenv("DATABASE_URL")
            or os.getenv("SUPABASE_DB_URL")
            or os.getenv("POSTGRES_URL")
            or DATABASE_URL
        ).strip()
        return _parse_postgres_url(url)

    cfg = {
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
    }
    if database:
        cfg["database"] = database
    return cfg


def get_db_connection(database=DB_NAME):
    if is_postgres():
        import psycopg2

        cfg = get_db_config(database=database)
        raw = psycopg2.connect(**cfg)
        return _PgConnWrapper(raw)

    import mysql.connector

    cfg = get_db_config(database=database)
    return mysql.connector.connect(**cfg)


def conn():
    """Default connection shortcut compatible with existing codebase."""
    return get_db_connection()

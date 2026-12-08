import os
from pathlib import Path
import mysql.connector

# Project Root
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Read .env file if it exists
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
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "change_me")
DB_NAME = os.getenv("DB_NAME", "supply_chain_ai")

def get_db_config(database=DB_NAME):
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
    cfg = get_db_config(database=database)
    return mysql.connector.connect(**cfg)

def conn():
    """Default connection shortcut compatible with existing codebase."""
    return get_db_connection()

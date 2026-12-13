import logging
import sqlite3
from pathlib import Path
from ..config import DEFAULTS
from .migrations_autocenter import (
    add_column_if_missing,
    create_technical_catalog_tables,
    run_autocenter_migrations,
)

logger = logging.getLogger(__name__)

CURRENT_SCHEMA_VERSION = 3


def _migrate_v1(conn: sqlite3.Connection) -> None:
    """v1: Colunas extras de audit_log e módulo AutoCenter completo."""
    cur = conn.cursor()
    add_column_if_missing(cur, "audit_log", "origem", "TEXT")
    add_column_if_missing(cur, "audit_log", "before_payload", "TEXT")
    add_column_if_missing(cur, "audit_log", "after_payload", "TEXT")
    add_column_if_missing(cur, "audit_log", "user_id", "INTEGER")
    run_autocenter_migrations(conn=conn)


def _migrate_v2(conn: sqlite3.Connection) -> None:
    """v2: Tabelas e índices do Catálogo Técnico."""
    cur = conn.cursor()
    create_technical_catalog_tables(cur)


def _migrate_v3(conn: sqlite3.Connection) -> None:
    """v3: Colunas vin/color/current_km em vehicles, km_entrada em service_orders, reminded em accounts_receivable."""
    cur = conn.cursor()
    add_column_if_missing(cur, "vehicles", "color", "TEXT")
    add_column_if_missing(cur, "vehicles", "vin", "TEXT")
    add_column_if_missing(cur, "vehicles", "current_km", "INTEGER")
    add_column_if_missing(cur, "service_orders", "km_entrada", "INTEGER")
    add_column_if_missing(cur, "accounts_receivable", "reminded", "INTEGER DEFAULT 0")


MIGRATIONS = [
    (1, _migrate_v1),
    (2, _migrate_v2),
    (3, _migrate_v3),
]


def init_db(db_path: str = None):
    db_path = db_path or DEFAULTS["DB_PATH"]
    db_dir = Path(db_path).parent
    db_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")

        cur = conn.cursor()
        schema_path = Path(__file__).parent / "schema.sql"
        with open(schema_path, "r", encoding="utf-8") as f:
            sql = f.read()
        cur.executescript(sql)

        cur.execute("PRAGMA user_version")
        current_version = cur.fetchone()[0]

        for version, migrate_fn in MIGRATIONS:
            if current_version < version:
                logger.info("Aplicando migração de banco de dados v%d em %s", version, db_path)
                migrate_fn(conn)
                conn.execute(f"PRAGMA user_version = {version}")
                conn.commit()
                current_version = version

        conn.commit()
    finally:
        conn.close()
    return db_path


if __name__ == '__main__':
    print("Initializing DB at", init_db())

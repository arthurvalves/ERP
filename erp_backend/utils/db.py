import sqlite3
import logging
import threading
from typing import Any, List, Tuple, Generator, Optional
from contextlib import contextmanager
from ..config import DEFAULTS
import os

DB_PATH = os.environ.get('DB_PATH', 'erp.db')

_logger = logging.getLogger(__name__)
_pragmas_applied = set()
_pragmas_lock = threading.Lock()


def _apply_db_wide_pragmas(conn: sqlite3.Connection, db_path: str):
    """Aplica journal_mode=WAL e synchronous=NORMAL apenas uma vez por processo/arquivo."""
    key = os.path.abspath(db_path)
    if key in _pragmas_applied:
        return
    with _pragmas_lock:
        if key in _pragmas_applied:
            return
        try:
            conn.execute('PRAGMA journal_mode=WAL;')
            conn.execute('PRAGMA synchronous=NORMAL;')
        except sqlite3.Error:
            _logger.warning("Não foi possível ativar WAL/synchronous em %s", db_path, exc_info=True)
        _pragmas_applied.add(key)


def get_connection(db_path: str = None):
    db_path = db_path or DEFAULTS.get("DB_PATH", "erp.db")
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON;')
    _apply_db_wide_pragmas(conn, db_path)
    return conn

def fetchone(query: str, params: Tuple = (), conn: Optional[sqlite3.Connection] = None):
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    cur = conn.cursor()
    cur.execute(query, params)
    row = cur.fetchone()
    if close_conn:
        conn.close()
    return row

def fetchall(query: str, params: Tuple = (), conn: Optional[sqlite3.Connection] = None):
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()
    if close_conn:
        conn.close()
    return rows

def execute(query: str, params: Tuple = (), conn: Optional[sqlite3.Connection] = None):
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    cur = conn.cursor()
    cur.execute(query, params)
    if close_conn:
        conn.commit()
    lastrowid = cur.lastrowid
    if close_conn:
        conn.close()
    return lastrowid

def execute_with_conn(conn, query: str, params: Tuple = ()): 
    cur = conn.cursor()
    cur.execute(query, params)
    return cur.lastrowid


class _TxConnection:
    """Proxy que torna commit()/rollback() internos no-ops dentro de transaction().

    O controle (BEGIN IMMEDIATE / COMMIT / ROLLBACK) é feito exclusivamente pelo
    context manager; chamadas a conn.commit() de código legado não quebram a transação.
    """
    def __init__(self, conn):
        object.__setattr__(self, '_conn', conn)

    def commit(self):
        pass

    def rollback(self):
        raise sqlite3.OperationalError("rollback() manual não é permitido dentro de transaction(); lance uma exceção.")

    def close(self):
        pass

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __setattr__(self, name, value):
        setattr(self._conn, name, value)


@contextmanager
def transaction(db_path: str = None) -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection(db_path)
    conn.isolation_level = None  # autocommit: BEGIN/COMMIT/ROLLBACK explícitos
    try:
        conn.execute('BEGIN IMMEDIATE')
        yield _TxConnection(conn)
        conn.execute('COMMIT')
    except BaseException:
        try:
            if conn.in_transaction:
                conn.execute('ROLLBACK')
        except sqlite3.Error:
            _logger.exception("Falha ao executar ROLLBACK")
        raise
    finally:
        conn.close()

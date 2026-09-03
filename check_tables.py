import sqlite3
import sys
conn = sqlite3.connect('erp.db')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
print([r[0] for r in cur.fetchall()])

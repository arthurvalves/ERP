from ..utils.db import fetchall, execute
from datetime import datetime

def get_payables(search_term: str = "") -> list:
    """Busca as contas a pagar ordenadas por data de vencimento."""
    sql = """
        SELECT ap.*, s.razao_social as supplier_name,
               (julianday(ap.due_date) - julianday('now', 'localtime')) as days_until_due
        FROM accounts_payable ap
        LEFT JOIN suppliers s ON ap.supplier_id = s.id
        WHERE ap.status != 'paid'
    """
    params = []
    if search_term:
        sql += " AND (s.razao_social LIKE ? OR ap.installment_number LIKE ?)"
        params.extend([f"%{search_term}%", f"%{search_term}%"])
        
    sql += " ORDER BY ap.due_date ASC"
    
    return fetchall(sql, tuple(params))

def settle_payable(payable_id: int):
    """Quita uma conta a pagar."""
    sql = "UPDATE accounts_payable SET status='paid', payment_date=datetime('now', 'localtime') WHERE id=?"
    return execute(sql, (payable_id,))

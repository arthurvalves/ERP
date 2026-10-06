from ..utils.db import fetchall
from datetime import datetime
import pytz # Recommended to install: pip install pytz
try:
    import pytz # Recommended to install: pip install pytz
except ImportError:
    pytz = None

def _get_utc_date_range(start_date: datetime, end_date: datetime) -> tuple:
    """Converte datas locais para um intervalo de strings em UTC para queries SQL."""
    if pytz:
        try:
            local_tz = pytz.timezone("America/Sao_Paulo") # Ou seu fuso horǭrio local
            start_utc = local_tz.localize(start_date.replace(hour=0, minute=0, second=0)).astimezone(pytz.utc)
            end_utc = local_tz.localize(end_date.replace(hour=23, minute=59, second=59)).astimezone(pytz.utc)
            return (start_utc.strftime('%Y-%m-%d %H:%M:%S'), end_utc.strftime('%Y-%m-%d %H:%M:%S'))
        except pytz.UnknownTimeZoneError: pass
    return (start_date.strftime('%Y-%m-%d 00:00:00'), end_date.strftime('%Y-%m-%d 23:59:59'))

def get_technician_productivity(start_date: datetime, end_date: datetime):
    """
    Calcula a produtividade dos tǸcnicos em um determinado perodo.
    Retorna o nome do tǸcnico, a quantidade de servios/itens e o valor total gerado.
    """
    sql = """
        SELECT
            u.username as technician_name,
            COUNT(soi.id) as total_items,
            SUM(soi.quantidade * soi.preco_unitario) as total_value, SUM(soi.quantidade * soi.preco_unitario * COALESCE(u.commission_rate, 0.4)) as commission_value
        FROM
            service_order_items soi
        JOIN
            users u ON soi.technician_id = u.id
        JOIN
            service_orders so ON soi.service_order_id = so.id
        WHERE
            soi.technician_id IS NOT NULL AND so.data_abertura BETWEEN ? AND ?
        GROUP BY
            u.id, u.username
        ORDER BY
            total_value DESC;
    """
    params = _get_utc_date_range(start_date, end_date)
    return fetchall(sql, params)

def get_sales_by_period(start_date: datetime, end_date: datetime):
    """
    Busca e totaliza as vendas por forma de pagamento em um determinado perodo.
    """
    sql = """
        SELECT
            forma_pagamento,
            COUNT(id) as total_sales,
            SUM(total) as total_value
        FROM sales
        WHERE data BETWEEN ? AND ?
        GROUP BY forma_pagamento
        ORDER BY total_value DESC;
    """
    params = _get_utc_date_range(start_date, end_date)
    return fetchall(sql, params)

def get_abc_curve(start_date: datetime, end_date: datetime):
    """
    Retorna a Curva ABC de produtos (baseada no valor total gerado).
    Combina Vendas Diretas (sales_items) + Ordens de Servio (service_order_items).
    """
    sql = """
        WITH AllSales AS (
            SELECT 
                si.product_id,
                si.quantidade,
                si.preco_unitario
            FROM sales_items si
            JOIN sales s ON si.sale_id = s.id
            WHERE s.data BETWEEN ? AND ?

            UNION ALL

            SELECT
                soi.product_id,
                soi.quantidade,
                soi.preco_unitario
            FROM service_order_items soi
            JOIN service_orders so ON soi.service_order_id = so.id
            WHERE so.status = 'Faturada' AND so.data_fechamento BETWEEN ? AND ?
        )
        SELECT 
            p.nome as product_name,
            p.sku,
            SUM(a.quantidade) as total_qty,
            SUM(a.quantidade * a.preco_unitario) as total_value
        FROM AllSales a
        JOIN products p ON a.product_id = p.id
        GROUP BY p.id, p.nome, p.sku
        ORDER BY total_value DESC;
    """
    params = _get_utc_date_range(start_date, end_date)
    return fetchall(sql, params + params)

def get_cash_flow_projection():
    """
    Retorna o saldo projetado agrupado por dia (apenas status 'pending').
    """
    sql = """
        WITH Fluxo AS (
            SELECT 
                due_date as dt,
                SUM(amount) as entrada,
                0 as saida
            FROM accounts_receivable
            WHERE status = 'pending'
            GROUP BY due_date
            
            UNION ALL
            
            SELECT 
                due_date as dt,
                0 as entrada,
                SUM(amount) as saida
            FROM accounts_payable
            WHERE status = 'pending'
            GROUP BY due_date
        )
        SELECT 
            dt,
            SUM(entrada) as entradas,
            SUM(saida) as saidas,
            SUM(entrada) - SUM(saida) as saldo_dia
        FROM Fluxo
        WHERE date(dt) >= date('now', 'localtime') AND date(dt) <= date('now', 'localtime', '+60 days')
        GROUP BY dt
        ORDER BY dt ASC;
    """
    return fetchall(sql)

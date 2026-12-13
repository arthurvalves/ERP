from ..utils.db import fetchall

MAINTENANCE_RULES = [
    {'keyword': '%OLEO%', 'interval_km': 10000, 'alert_type': 'Troca de Óleo'},
    {'keyword': '%PNEU%', 'interval_km': 10000, 'alert_type': 'Rodízio/Alinhamento'},
    {'keyword': '%CORREIA%', 'interval_km': 40000, 'alert_type': 'Correia Dentada'},
]

def get_maintenance_alerts():
    """
    Busca veículos que precisam de manutenção preventiva com base em regras flexíveis de km.
    """
    all_alerts = []
    
    for rule in MAINTENANCE_RULES:
        sql = """
            WITH LastService AS (
                SELECT
                    so.vehicle_id,
                    MAX(COALESCE(so.km_entrada, v.current_km)) as km_at_last_change
                FROM service_order_items soi
                JOIN products p ON soi.product_id = p.id
                JOIN service_orders so ON soi.service_order_id = so.id
                JOIN vehicles v ON so.vehicle_id = v.id
                WHERE p.nome LIKE ?
                GROUP BY so.vehicle_id
            )
            SELECT
                v.id as vehicle_id,
                v.plate,
                v.model,
                v.current_km,
                loc.km_at_last_change,
                c.nome_razao_social as customer_name,
                c.telefone as customer_phone
            FROM vehicles v
            JOIN customers c ON v.customer_id = c.id
            LEFT JOIN LastService loc ON v.id = loc.vehicle_id
            WHERE
                v.current_km IS NOT NULL AND v.current_km > 0
                AND (loc.km_at_last_change IS NOT NULL AND (v.current_km - loc.km_at_last_change) >= ?)
            ORDER BY (v.current_km - loc.km_at_last_change) DESC;
        """
        # Note: Changed to loc.km_at_last_change IS NOT NULL to avoid alerting for 
        # services the vehicle never had recorded here (e.g., brand new customer).
        
        rows = fetchall(sql, (rule['keyword'], rule['interval_km']))
        for row in rows:
            alert = dict(row)
            alert['alert_type'] = rule['alert_type']
            alert['interval_km'] = rule['interval_km']
            all_alerts.append(alert)
            
    return all_alerts

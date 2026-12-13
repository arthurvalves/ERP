from erp_backend.utils.db import fetchall, fetchone

def get_vehicle_history_by_plate(plate: str):
    plate = plate.strip().upper()
    if not plate:
        return None, []

    vehicle_data = fetchone("""
        SELECT v.*, c.nome_razao_social, c.telefone
        FROM vehicles v
        JOIN customers c ON v.customer_id = c.id
        WHERE v.plate = ?
    """, (plate,))

    if not vehicle_data:
        return None, []

    service_orders = fetchall("""
        SELECT * FROM service_orders
        WHERE vehicle_id = ?
        ORDER BY data_abertura DESC
    """, (vehicle_data['id'],))

    if not service_orders:
        return dict(vehicle_data), []

    history = []
    for so in service_orders:
        so_dict = dict(so)
        items = fetchall("""
            SELECT i.*, p.nome as product_name, u.username as technician_name
            FROM service_order_items i
            JOIN products p ON i.product_id = p.id
            LEFT JOIN users u ON i.technician_id = u.id
            WHERE i.service_order_id = ?
        """, (so['id'],))
        so_dict['items'] = [dict(item) for item in items]
        history.append(so_dict)

    return dict(vehicle_data), history

def get_active_warranties_for_vehicle(vehicle_id: int):
    query = """
        SELECT p.nome, COALESCE(so.data_fechamento, so.data_abertura) as data_fechamento, p.dias_garantia, 
               date(COALESCE(so.data_fechamento, so.data_abertura), '+' || p.dias_garantia || ' days') as validade
        FROM service_order_items soi
        JOIN service_orders so ON soi.service_order_id = so.id
        JOIN products p ON soi.product_id = p.id
        WHERE so.vehicle_id = ? AND so.status = 'Faturada'
          AND p.dias_garantia > 0
          AND date(COALESCE(so.data_fechamento, so.data_abertura), '+' || p.dias_garantia || ' days') >= date('now', 'localtime')
    """
    return fetchall(query, (vehicle_id,))

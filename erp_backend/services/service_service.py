from ..utils.db import fetchall, execute, get_connection
from typing import List, Optional

def get_all_services(search_term: str = "") -> List[dict]:
    """Busca todos os serviços (produtos com is_servico = 1)."""
    sql = "SELECT id, sku, nome as name, preco_venda as standard_price, referencia as description, categoria_id as category FROM products WHERE is_servico = 1"
    params = ()
    if search_term:
        sql += " AND (nome LIKE ? OR sku LIKE ?)"
        params = (f"%{search_term}%", f"%{search_term}%")
    sql += " ORDER BY nome"
    return fetchall(sql, params)

def create_or_update_service(service_data: dict, service_id: Optional[int] = None):
    """Cria um novo serviço ou atualiza um existente na tabela products."""
    name = service_data.get('name', '')
    sku = service_data.get('sku', '')
    desc = service_data.get('description', '')
    price = service_data.get('standard_price', 0.0)
    
    # Busca ID da categoria 'Serviços' ou usa NULL
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM categories WHERE nome = 'Serviços'")
    row = cur.fetchone()
    cat_id = row['id'] if row else None
    conn.close()

    if service_id:
        sql = "UPDATE products SET nome=?, sku=?, referencia=?, preco_venda=?, is_servico=1, categoria_id=? WHERE id=?"
        params = (name, sku, desc, price, cat_id, service_id)
    else:
        sql = "INSERT INTO products (nome, sku, referencia, preco_venda, is_servico, categoria_id) VALUES (?, ?, ?, ?, 1, ?)"
        params = (name, sku, desc, price, cat_id)
    return execute(sql, params)

def delete_service(service_id: int):
    """Exclui um serviço do catálogo (tabela products)."""
    return execute("DELETE FROM products WHERE id = ? AND is_servico = 1", (service_id,))
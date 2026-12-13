from ..models.product import Product
from ..utils.db import fetchone, fetchall, execute, execute_with_conn
from typing import Optional, List, Dict, Any
from ..core.normalizer import normalize
from ..core.nfe.nfe_xml_parser import map_supplier_cfop_to_sale_cfop
from ..utils.audit import log
from ..core.events.event_bus import emit
from . import pricing_service


def _clean_ean(raw_ean: Optional[str]) -> Optional[str]:
    if not raw_ean:
        return None
    val = str(raw_ean).strip()
    if not val or "SEM GTIN" in val.upper() or val == "0" or set(val) == {"0"}:
        return None
    return val


def create_product_from_nfe(
    item_data: Dict[str, Any],
    supplier_id: Optional[int],
    chave_acesso: str,
    categoria_id: Optional[int] = None,
    conn=None,
) -> Dict[str, Any]:
    """
    Cria um produto a partir de um item de NF-e, calculando preço de venda via pricing_service
    e mapeando o CFOP do fornecedor para o CFOP interno de venda.
    """
    cprod = str(item_data.get('cProd') or '').strip()
    chave_tail = (chave_acesso or '000000')[-6:]
    sku = f"SKU-{chave_tail}-{cprod}" if cprod else f"SKU-{chave_tail}"

    # Garante unicidade do SKU caso já exista
    suffix = 1
    base_sku = sku
    while fetchone("SELECT id FROM products WHERE sku = ?", (sku,), conn=conn):
        suffix += 1
        sku = f"{base_sku}-{suffix}"

    nome = (item_data.get('xProd') or '').strip()
    nome_norm = normalize(nome)
    ean = _clean_ean(item_data.get('cEAN')) or _clean_ean(item_data.get('cEANTrib'))
    ncm = (item_data.get('NCM') or '').strip()
    custo = float(item_data.get('custo_real', item_data.get('vUnCom', 0.0)) or 0.0)
    cfop_padrao = item_data.get('cfop_venda_padrao') or map_supplier_cfop_to_sale_cfop(item_data.get('CFOP', ''))

    preco_venda, margem_padrao = pricing_service.calculate_sale_price_and_margin(
        custo=custo,
        categoria_id=categoria_id,
        conn=conn,
    )

    sql = """
    INSERT INTO products (
        sku, nome, nome_normalizado, codigo_barras, ncm, referencia,
        fornecedor_id, categoria_id, custo, margem_padrao, preco_venda,
        estoque_atual, cfop_padrao
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
    """
    params = (
        sku,
        nome,
        nome_norm,
        ean,
        ncm,
        cprod,
        supplier_id,
        categoria_id,
        custo,
        margem_padrao,
        preco_venda,
        cfop_padrao,
    )
    if conn is not None:
        product_id = execute_with_conn(conn, sql, params)
    else:
        product_id = execute(sql, params)

    log(
        'product',
        product_id,
        'create',
        {
            'sku': sku,
            'nome': nome,
            'categoria_id': categoria_id,
            'fonte_categoria': 'auto',
            'custo': custo,
            'margem_padrao': margem_padrao,
            'preco_venda': preco_venda,
            'cfop_padrao': cfop_padrao,
        },
        conn=conn,
    )

    try:
        emit('ProductCreated', {'product_id': product_id, 'sku': sku})
    except Exception:
        pass

    return {
        'id': product_id,
        'sku': sku,
        'nome': nome,
        'nome_normalizado': nome_norm,
        'codigo_barras': ean,
        'ncm': ncm,
        'referencia': cprod,
        'fornecedor_id': supplier_id,
        'categoria_id': categoria_id,
        'custo': custo,
        'margem_padrao': margem_padrao,
        'preco_venda': preco_venda,
        'estoque_atual': 0.0,
        'cfop_padrao': cfop_padrao,
    }


def create_product(product: Product, conn=None) -> int:
    sql = """
    INSERT INTO products (sku,nome,nome_normalizado,codigo_barras,ncm,referencia,fornecedor_id,categoria_id,custo,margem_padrao,preco_venda,estoque_atual)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """
    nome_normalizado = product.nome_normalizado or normalize(product.nome)
    params = (product.sku, product.nome, nome_normalizado, product.codigo_barras, product.ncm, product.referencia, product.fornecedor_id, product.categoria_id, product.custo, product.margem_padrao, product.preco_venda, product.estoque_atual)
    existing = fetchone("SELECT id FROM products WHERE sku = ?", (product.sku,))
    if existing:
        pid = existing["id"]
        update_sql = """
        UPDATE products
           SET nome = ?, nome_normalizado = ?, codigo_barras = COALESCE(codigo_barras, ?),
               ncm = COALESCE(ncm, ?), referencia = COALESCE(referencia, ?),
               fornecedor_id = COALESCE(fornecedor_id, ?), categoria_id = COALESCE(categoria_id, ?),
               custo = CASE WHEN custo = 0 OR custo IS NULL THEN ? ELSE custo END,
               margem_padrao = COALESCE(margem_padrao, ?),
               preco_venda = CASE WHEN preco_venda = 0 OR preco_venda IS NULL THEN ? ELSE preco_venda END
         WHERE id = ?
        """
        update_params = (
            product.nome,
            nome_normalizado,
            product.codigo_barras,
            product.ncm,
            product.referencia,
            product.fornecedor_id,
            product.categoria_id,
            product.custo,
            product.margem_padrao,
            product.preco_venda,
            pid,
        )
        if conn is not None:
            execute_with_conn(conn, update_sql, update_params)
        else:
            execute(update_sql, update_params)
        log('product', pid, 'UPSERT', {'sku': product.sku, 'nome': product.nome}, conn=conn)
        return pid
    if conn is not None:
        pid = execute_with_conn(conn, sql, params)
    else:
        pid = execute(sql, params)
    log('product', pid, 'CREATE', {'sku': product.sku, 'nome': product.nome}, conn=conn)
    try:
        emit('ProductCreated', {'product_id': pid, 'sku': product.sku})
    except Exception:
        pass
    return pid

def get_by_sku(sku: str) -> Optional[Product]:
    row = fetchone("SELECT * FROM products WHERE sku = ?", (sku,))
    if not row:
        return None
    return Product.from_row(row)

def update_stock(product_id: int, delta: float):
    # Direct stock edits are not allowed. Stock is derived from stock_movements.
    raise RuntimeError('Direct stock update is not allowed; use stock movements')

def search_by_barcode(barcode: str) -> Optional[Product]:
    """
    Busca um produto pelo código de barras (EAN) ou pelo SKU.
    A busca por SKU é um fallback útil para quando o código de barras não está cadastrado.
    """
    row = fetchone("SELECT * FROM products WHERE codigo_barras = ? OR sku = ?", (barcode, barcode))
    return Product.from_row(row) if row else None

def get_purchase_suggestions() -> List[dict]:
    """
    Retorna uma lista de produtos cujo estoque atual está abaixo do estoque mínimo.
    """
    sql = """
        SELECT id, nome, sku, estoque_atual, estoque_minimo, fornecedor_id
        FROM products
        WHERE estoque_minimo > 0 AND estoque_atual <= estoque_minimo
        ORDER BY nome;
    """
    return fetchall(sql)

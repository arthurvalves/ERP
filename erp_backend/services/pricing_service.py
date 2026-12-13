from typing import Optional, Tuple
from ..utils.db import fetchone

DEFAULT_MARGIN = 50.0


def calculate_price(custo: float, margem: float) -> float:
    """Calcula preço de venda aplicando margem percentual sobre o custo."""
    custo_val = float(custo or 0.0)
    margem_val = float(margem or 0.0)
    if custo_val <= 0:
        return 0.0
    return round(custo_val * (1.0 + margem_val / 100.0), 2)


def get_effective_margin(
    categoria_id: Optional[int] = None,
    product_margin: Optional[float] = None,
    conn=None,
) -> float:
    """Retorna a margem efetiva: margem do produto (>0), margem da categoria (>0), ou padrão (50%)."""
    if product_margin is not None and float(product_margin) > 0:
        return float(product_margin)

    if categoria_id:
        row = fetchone(
            "SELECT margem_padrao FROM categories WHERE id = ?",
            (categoria_id,),
            conn=conn,
        )
        if row and row["margem_padrao"] is not None and float(row["margem_padrao"]) > 0:
            return float(row["margem_padrao"])

    return DEFAULT_MARGIN


def calculate_sale_price_and_margin(
    custo: float,
    categoria_id: Optional[int] = None,
    product_margin: Optional[float] = None,
    conn=None,
) -> Tuple[float, float]:
    """Calcula (preco_venda, margem_aplicada) a partir do custo e categoria."""
    margem = get_effective_margin(categoria_id=categoria_id, product_margin=product_margin, conn=conn)
    preco = calculate_price(custo, margem)
    return preco, margem


def suggest_sale_price(
    custo: float,
    categoria_id: Optional[int] = None,
    product_margin: Optional[float] = None,
    conn=None,
) -> float:
    """Retorna apenas o preço de venda sugerido para o custo e categoria informados."""
    preco, _ = calculate_sale_price_and_margin(
        custo=custo,
        categoria_id=categoria_id,
        product_margin=product_margin,
        conn=conn,
    )
    return preco


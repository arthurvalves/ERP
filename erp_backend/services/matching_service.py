import difflib
import re
from typing import Optional, List, Dict, Any, Set

from ..models.product import Product
from ..services.product_service import search_by_barcode
from ..core.normalizer import normalize
from ..utils.db import fetchall

# simple in-memory cache for normalized product names -> list of products
_product_cache = []


def _clean_ean(raw_ean: Optional[str]) -> Optional[str]:
    if not raw_ean:
        return None
    val = str(raw_ean).strip()
    if not val or "SEM GTIN" in val.upper():
        return None
    if val == "0" or set(val) == {"0"}:
        return None
    return val


def parse_xprod(xprod: str) -> Dict[str, str]:
    """
    Extrai código, descrição e marca do padrão de autopeças 'CODIGO DESCRICAO - MARCA'.
    Ex.: 'PSL55 FILTRO OLEO - TEC' -> {'code': 'PSL55', 'description': 'FILTRO OLEO', 'brand': 'TEC'}
    """
    text = (xprod or "").strip()
    if not text:
        return {"code": "", "description": "", "brand": ""}

    brand = ""
    left = text
    if " - " in text:
        head, tail = text.rsplit(" - ", 1)
        tail_clean = tail.strip()
        if tail_clean and len(tail_clean) <= 30:
            brand = tail_clean.upper()
            left = head.strip()

    code = ""
    description = left
    parts = left.split(None, 1)
    if parts:
        first_tok = parts[0].strip().upper()
        # Códigos de peça contêm ao menos um dígito (ex: PSL55, 7PK1530, OC261, 72104, RO4811)
        if re.search(r"\d", first_tok) and len(first_tok) >= 2:
            code = first_tok
            description = parts[1].strip() if len(parts) > 1 else ""

    return {"code": code, "description": description, "brand": brand}


def _extract_part_codes(text: str) -> Set[str]:
    """Extrai tokens alfanuméricos com dígitos (códigos de peça) para evitar falsos positivos no fuzzy."""
    norm = normalize(text)
    tokens = norm.split()
    return {t for t in tokens if re.search(r"\d", t) and len(t) >= 2}


def match_product_by_barcode(barcode: str) -> Optional[Product]:
    return search_by_barcode(barcode)


def _load_candidates():
    rows = fetchall('SELECT * FROM products')
    return [dict(r) for r in rows]


def fuzzy_match_by_name(name: str, min_score: float = 0.85) -> Optional[Product]:
    global _product_cache
    target = normalize(name)
    target_codes = _extract_part_codes(name)
    if not _product_cache:
        candidates = _load_candidates()
        _product_cache = candidates
    else:
        candidates = _product_cache

    best = None
    best_score = 0.0
    for c in candidates:
        cand_raw = c.get('nome') or c.get('nome_normalizado') or ''
        cand_codes = _extract_part_codes(cand_raw)
        if target_codes and cand_codes and target_codes != cand_codes:
            continue
        cand_name = normalize(cand_raw)
        score = difflib.SequenceMatcher(None, target, cand_name).ratio()
        if score > best_score:
            best_score = score
            best = c
    if best and best_score >= min_score:
        return Product.from_row(best)
    return None


def find_product_match(
    item_data: Dict[str, Any],
    all_products: List[Dict[str, Any]],
    supplier_id: Optional[int],
) -> Dict[str, Any]:
    """
    Centralized function to find a product match for an NFe item.
    Priority:
      1) EAN (ignoring 'SEM GTIN', empty, '0')
      2) Extracted code + brand (or code against product sku)
      3) Supplier + cProd mapping
      4) Fuzzy match ONLY as manual review suggestion ('REVISAR', never auto-merge)
    """
    # 1. Match by EAN (Barcode)
    ean = _clean_ean(item_data.get('cEAN')) or _clean_ean(item_data.get('cEANTrib'))
    if ean:
        product = next(
            (p for p in all_products if _clean_ean(p.get('codigo_barras')) == ean),
            None,
        )
        if product:
            return {
                'product': product,
                'confidence': 100,
                'match_type': 'ean',
                'needs_review': False,
            }

    # 2. Match by extracted code + brand (or code against product sku)
    xprod = item_data.get('xProd', '') or ''
    parsed = parse_xprod(xprod)
    item_code = parsed['code']
    item_brand = parsed['brand']

    if item_code:
        # 2a. Exact code + brand against product name
        if item_brand:
            for p in all_products:
                p_parsed = parse_xprod(p.get('nome') or '')
                if p_parsed['code'] == item_code and p_parsed['brand'] == item_brand:
                    return {
                        'product': p,
                        'confidence': 100,
                        'match_type': 'code_brand',
                        'needs_review': False,
                    }

        # 2b. Exact code against product SKU
        for p in all_products:
            p_sku = str(p.get('sku') or '').strip().upper()
            if p_sku and p_sku == item_code:
                return {
                    'product': p,
                    'confidence': 100,
                    'match_type': 'sku',
                    'needs_review': False,
                }

    # 3. Match by Supplier + Reference Code (cProd)
    cprod = str(item_data.get('cProd') or '').strip()
    if supplier_id and cprod:
        product = next(
            (
                p for p in all_products
                if p.get('fornecedor_id') == supplier_id
                and str(p.get('referencia') or '').strip() == cprod
            ),
            None,
        )
        if product:
            return {
                'product': product,
                'confidence': 100,
                'match_type': 'supplier_ref',
                'needs_review': False,
            }

    # 4. Fuzzy Match by Name — ONLY as manual review suggestion ('REVISAR')
    item_name_norm = normalize(xprod)
    item_part_codes = _extract_part_codes(xprod)
    best_ratio, best_match = 0.0, None
    for p in all_products:
        cand_raw = p.get('nome') or p.get('nome_normalizado') or ''
        if not cand_raw:
            continue
        cand_part_codes = _extract_part_codes(cand_raw)
        # Rejeita fuzzy se códigos alfanuméricos de peça diferem (ex: PSL55 vs PSL56)
        if item_part_codes and cand_part_codes and item_part_codes != cand_part_codes:
            continue
        db_norm = normalize(cand_raw)
        ratio = difflib.SequenceMatcher(None, item_name_norm, db_norm).ratio()
        if ratio > best_ratio:
            best_ratio, best_match = ratio, p

    if best_match and best_ratio >= 0.85:
        return {
            'product': best_match,
            'confidence': min(int(best_ratio * 100), 99),
            'match_type': 'fuzzy_name',
            'status': 'REVISAR',
            'needs_review': True,
        }

    return {
        'product': None,
        'confidence': 0,
        'match_type': 'none',
        'needs_review': False,
    }


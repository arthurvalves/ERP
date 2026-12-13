import re
from typing import Optional, Dict, List
from ..utils.db import fetchone, execute
from ..core.normalizer import normalize
from . import category_service

# Dicionário de palavras-chave para categorização de produtos.
# As chaves devem estar normalizadas (minúsculas, sem acentos).
# O matching usa prioridade por maior correspondência tokenizada (mais tokens, depois mais caracteres).
KEYWORD_CATEGORY_MAP: Dict[str, str] = {
    "motor": "Motor",
    "oleo": "Lubrificação",
    "oleo lubrificante": "Lubrificação",
    "filtro oleo": "Lubrificação",
    "filtro de oleo": "Lubrificação",
    "lubrificante": "Lubrificação",
    "ignicao": "Ignição",
    "vela": "Ignição",
    "bobina ignicao": "Ignição",
    "combustivel": "Alimentação",
    "filtro combustivel": "Alimentação",
    "filtro de combustivel": "Alimentação",
    "filtro oleo combustivel": "Alimentação",
    "bomba combustivel": "Alimentação",
    "bomba de combustivel": "Alimentação",
    "bico injetor": "Alimentação",
    "filtro ar": "Admissão e Escape",
    "filtro de ar": "Admissão e Escape",
    "filtro cabine": "Climatização",
    "filtro ar condicionado": "Climatização",
    "ar condicionado": "Climatização",
    "radiador": "Arrefecimento",
    "mangueira": "Arrefecimento",
    "correia": "Transmissão",
    "correia micro v": "Transmissão",
    "correia alternador": "Transmissão",
    "tensor correia": "Transmissão",
    "tensor": "Transmissão",
    "polia": "Transmissão",
    "embreagem": "Transmissão",
    "freio": "Freios",
    "pastilha": "Freios",
    "disco de freio": "Freios",
    "disco freio": "Freios",
    "amortecedor": "Suspensão",
    "pivo": "Suspensão",
    "bandeja": "Suspensão",
    "terminal de direcao": "Direção",
    "terminal direcao": "Direção",
    "caixa de direcao": "Direção",
    "roda": "Rodas e Cubos",
    "rolamento": "Rodas e Cubos",
    "bateria": "Sistema Elétrico",
    "alternador": "Sistema Elétrico",
    "farol": "Iluminação",
    "lanterna": "Iluminação",
    "lampada": "Iluminação",
    "sensor": "Sensores e Eletrônica",
    "parachoque": "Carroceria",
    "parabrisa": "Vidros",
    "limpador": "Limpadores",
    "palheta": "Limpadores",
    "trava": "Fechaduras e Segurança",
    "borracha": "Borrachas e Vedação",
    "parafuso": "Fixação",
    "aditivo": "Fluidos e Produtos Químicos",
}


def _tokens_contain_subsequence(tokens: List[str], kw_tokens: List[str]) -> bool:
    n = len(kw_tokens)
    if n == 0 or n > len(tokens):
        return False
    for i in range(len(tokens) - n + 1):
        if tokens[i:i + n] == kw_tokens:
            return True
    return False


def match_category_name_by_keywords(nome_produto: str) -> Optional[str]:
    """Retorna o nome da categoria usando maior correspondência tokenizada (longest-match)."""
    nome_normalizado = normalize(nome_produto)
    if not nome_normalizado:
        return None
    tokens = nome_normalizado.split()

    best_category: Optional[str] = None
    best_score = (0, 0)

    for keyword, category_name in KEYWORD_CATEGORY_MAP.items():
        kw_norm = normalize(keyword)
        kw_tokens = kw_norm.split()
        if _tokens_contain_subsequence(tokens, kw_tokens):
            score = (len(kw_tokens), len(kw_norm))
            if score > best_score:
                best_score = score
                best_category = category_name

    return best_category


def guess_category_id(ncm: str, nome_produto: str, conn=None) -> Optional[int]:
    """
    Adivinha a categoria de um produto:
    1. Palavras-chave (longest-match tokenizado) têm prioridade para que NCM compartilhado
       (ex: 84212300 entre filtro de óleo e filtro de combustível) não sobrescreva uma
       identificação clara pelo nome.
    2. Fallback para aprendizado por prefixo de NCM (8, 6, 4, 2 dígitos).
    """
    # 1. Palavras-chave no nome do produto (maior prioridade quando há match claro)
    category_name = match_category_name_by_keywords(nome_produto)
    if category_name:
        category = category_service.get_category_by_name(category_name, conn=conn)
        if category:
            return category['id']

    # 2. Fallback por prefixo de NCM aprendido (do mais específico para o mais genérico)
    ncm_digits = re.sub(r"\D", "", str(ncm or ""))
    if ncm_digits:
        for length in (8, 6, 4, 2):
            if len(ncm_digits) < length:
                continue
            prefix = ncm_digits[:length]
            row = fetchone(
                "SELECT categoria_id FROM ncm_category_map WHERE ncm_prefix = ?",
                (prefix,),
                conn=conn,
            )
            if row:
                return row['categoria_id']

    return None


def learn_ncm_category(ncm: str, categoria_id: int, conn=None, prefix_length: int = 6) -> bool:
    """
    Grava ou atualiza o mapeamento de um prefixo de NCM para uma categoria.
    Usa INSERT OR REPLACE para garantir que o prefixo seja único.
    Retorna True se gravou com sucesso.
    """
    ncm_digits = re.sub(r"\D", "", str(ncm or ""))
    if not ncm_digits or not categoria_id or len(ncm_digits) < prefix_length:
        return False

    ncm_prefix = ncm_digits[:prefix_length]
    sql = "INSERT OR REPLACE INTO ncm_category_map (ncm_prefix, categoria_id) VALUES (?, ?)"
    execute(sql, (ncm_prefix, int(categoria_id)), conn=conn)
    return True

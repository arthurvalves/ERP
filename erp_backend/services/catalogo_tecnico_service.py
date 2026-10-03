"""
Data Access Object para o Catálogo Técnico de Veículos.
Provê métodos para consultar marcas, modelos, versões e fichas técnicas.
"""
from erp_backend.utils.db import fetchall, fetchone


def get_marcas():
    """Retorna todas as marcas ordenadas alfabeticamente."""
    return fetchall("SELECT id, nome FROM veiculos_marcas ORDER BY nome ASC")


def get_modelos(marca_id: int):
    """Retorna modelos de uma marca, ordenados alfabeticamente."""
    return fetchall(
        "SELECT id, nome FROM veiculos_modelos WHERE marca_id = ? ORDER BY nome ASC",
        (marca_id,)
    )


def get_versoes(modelo_id: int):
    """
    Retorna versões de um modelo com nome amigável.
    Ex: '1.0 12V Turbo Flex (2020-)'
    """
    sql = """
        SELECT 
            id,
            motorizacao || ' (' || ano_inicio || '-' || COALESCE(CAST(ano_fim AS TEXT), '') || ')' AS nome_amigavel,
            ano_inicio,
            ano_fim,
            motorizacao
        FROM veiculos_versoes
        WHERE modelo_id = ?
        ORDER BY ano_inicio DESC
    """
    return fetchall(sql, (modelo_id,))


def get_ficha_tecnica(versao_id: int):
    """
    Retorna a ficha técnica completa de uma versão, agrupada por categoria.
    Faz LEFT JOIN com products para trazer nome e estoque do produto interno.
    
    Retorno:
    {
        "Óleo do Motor": {
            "icone": "🛢️",
            "items": [
                {
                    "id": 1,
                    "descricao_tecnica": "SAE 5W30...",
                    "capacidade": "4.0L com filtro",
                    "referencia_mercado": "Tecfil PSL150",
                    "torque_aperto": "30 Nm",
                    "produto_interno_id": None,
                    "produto_nome": None,
                    "estoque_atual": None
                }
            ]
        }
    }
    """
    sql = """
        SELECT
            et.id,
            ce.nome AS categoria,
            ce.icone,
            et.descricao_tecnica,
            et.capacidade,
            et.referencia_mercado,
            et.torque_aperto,
            et.produto_interno_id,
            p.nome AS produto_nome,
            p.estoque_atual
        FROM especificacoes_tecnicas et
        JOIN categorias_especificacoes ce ON et.categoria_especificacao_id = ce.id
        LEFT JOIN products p ON et.produto_interno_id = p.id
        WHERE et.veiculo_versao_id = ?
        ORDER BY ce.id ASC
    """
    rows = fetchall(sql, (versao_id,))

    ficha = {}
    for row in rows:
        cat = row['categoria']
        if cat not in ficha:
            ficha[cat] = {
                "icone": row['icone'] or "",
                "items": []
            }
        ficha[cat]["items"].append({
            "id": row['id'],
            "descricao_tecnica": row['descricao_tecnica'],
            "capacidade": row['capacidade'],
            "referencia_mercado": row['referencia_mercado'],
            "torque_aperto": row['torque_aperto'],
            "produto_interno_id": row['produto_interno_id'],
            "produto_nome": row['produto_nome'],
            "estoque_atual": row['estoque_atual'],
        })

    return ficha


def get_versao_info(versao_id: int):
    """Retorna info completa da versão (incluindo marca e modelo) para exibição."""
    sql = """
        SELECT
            vm.nome AS marca,
            vmod.nome AS modelo,
            vv.motorizacao,
            vv.ano_inicio,
            vv.ano_fim
        FROM veiculos_versoes vv
        JOIN veiculos_modelos vmod ON vv.modelo_id = vmod.id
        JOIN veiculos_marcas vm ON vmod.marca_id = vm.id
        WHERE vv.id = ?
    """
    return fetchone(sql, (versao_id,))


def buscar_aplicacoes_da_peca(referencia_texto: str) -> list:
    """
    Dada uma string de referência de mercado (ex: 'PSL55 / WO121'),
    busca todos os veículos compatíveis usando o primeiro código antes da barra.
    """
    if not referencia_texto or referencia_texto.upper() == 'N/A':
        return []
        
    codigo = referencia_texto.split('/')[0].strip()
    if not codigo:
        return []
        
    sql = """
        SELECT DISTINCT
            vm.nome AS marca,
            vmod.nome AS modelo,
            vv.motorizacao,
            vv.ano_inicio,
            vv.ano_fim
        FROM especificacoes_tecnicas et
        JOIN veiculos_versoes vv ON et.veiculo_versao_id = vv.id
        JOIN veiculos_modelos vmod ON vv.modelo_id = vmod.id
        JOIN veiculos_marcas vm ON vmod.marca_id = vm.id
        WHERE et.referencia_mercado LIKE ?
        ORDER BY vm.nome, vmod.nome, vv.motorizacao
    """
    
    rows = fetchall(sql, (f"%{codigo}%",))
    
    resultados = []
    for row in rows:
        anos = f"{row['ano_inicio']}-{row['ano_fim'] or ''}"
        resultados.append(f"{row['marca']} {row['modelo']} {row['motorizacao']} ({anos})")
        
    return resultados

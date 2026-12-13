import json
import sqlite3
from erp_backend.utils.db import get_connection
from erp_backend.core.nfe.nfe_xml_parser import (
    parse_nfe_xml,
    map_supplier_cfop_to_sale_cfop,
    map_supplier_cfop_to_entry_cfop,
)
from erp_backend.services.matching_service import find_product_match
from erp_backend.services import categorization_service, pricing_service, product_service
from erp_backend.services.stock_service import record_movement
from erp_backend.core.events.event_bus import emit


def normalize_string(s: str) -> str:
    """Normaliza strings para auxiliar no matching de produtos."""
    return s.strip().upper() if s else ""


def process_nfe_xml(xml_content: str):
    """Processa XML da NF-e com matching de produtos, movimentação de estoque, e auditoria completa."""
    nfe_data = parse_nfe_xml(xml_content)
    chave = nfe_data['header']['chave_acesso']

    if not chave:
        raise ValueError("XML inválido: Chave de acesso ausente.")

    conn = get_connection()
    # Garantir que os resultados permitam acesso como dicionário para o matching
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    try:
        # 1. IDEMPOTÊNCIA: Verifica se a NF-e já foi importada
        cur.execute("SELECT id FROM purchases WHERE chave_acesso = ?", (chave,))
        if cur.fetchone():
            cur.execute("""
                INSERT INTO audit_log (entidade, acao, origem, payload)
                VALUES ('nfe', 'tentativa_duplicada', 'nfe_xml_import', ?)
            """, (json.dumps({"chave": chave}),))
            conn.commit()
            return {"status": "ignored", "reason": "duplicate", "chave": chave}

        # 2. FORNECEDOR (EMITENTE)
        cnpj = nfe_data['supplier']['cnpj']
        cur.execute("SELECT id FROM suppliers WHERE cnpj = ?", (cnpj,))
        sup = cur.fetchone()

        if sup:
            supplier_id = sup['id']
            cur.execute("""
                INSERT INTO audit_log (entidade, entidade_id, acao, origem, payload)
                VALUES ('supplier', ?, 'update', 'nfe_xml_import', ?)
            """, (supplier_id, json.dumps({"cnpj": cnpj})))
        else:
            addr = f"{nfe_data['supplier']['rua']}, {nfe_data['supplier']['numero']} - {nfe_data['supplier']['bairro']}"
            cur.execute("""
                INSERT INTO suppliers (razao_social, cnpj, ie, endereco, cidade, uf)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (nfe_data['supplier']['razao_social'], cnpj, nfe_data['supplier']['ie'],
                  addr, nfe_data['supplier']['cidade'], nfe_data['supplier']['uf']))
            supplier_id = cur.lastrowid

            cur.execute("""
                INSERT INTO audit_log (entidade, entidade_id, acao, origem, payload)
                VALUES ('supplier', ?, 'create', 'nfe_xml_import', ?)
            """, (supplier_id, json.dumps({"cnpj": cnpj})))

        # 3. REGISTRO DE COMPRA (Criado antes para gerar ID de referência)
        cur.execute("""
            INSERT INTO purchases (chave_acesso, supplier_id, valor_total, data_emissao)
            VALUES (?, ?, ?, ?)
        """, (chave, supplier_id, nfe_data['header']['valor_total'], nfe_data['header']['data_emissao']))
        purchase_id = cur.lastrowid

        # 4. MATCHING DE PRODUTOS
        cur.execute("""
            SELECT id, sku, nome, nome_normalizado, codigo_barras, ncm, referencia,
                   fornecedor_id, custo, margem_padrao, preco_venda, estoque_atual,
                   categoria_id, cfop_padrao
            FROM products
        """)
        all_products = [dict(row) for row in cur.fetchall()]

        review_items = []

        for item in nfe_data['items']:
            match_result = find_product_match(item, all_products, supplier_id)
            # NUNCA faz auto-merge de fuzzy match; apenas matches determinísticos (EAN, code+brand/sku, supplier+cProd)
            is_auto_match = (
                match_result.get('product') is not None
                and not match_result.get('needs_review', False)
                and match_result.get('match_type') in ('ean', 'code_brand', 'sku', 'supplier_ref')
            )
            matched_product = match_result['product'] if is_auto_match else None

            if match_result.get('needs_review') and match_result.get('product') is not None:
                review_items.append({
                    'cProd': item.get('cProd'),
                    'xProd': item.get('xProd'),
                    'suggested_product_id': match_result['product']['id'],
                    'confidence': match_result.get('confidence', 0),
                })

            qtd = float(item.get('qtd_efetiva', item.get('qCom', 1.0)) or 1.0)
            new_cost = float(item.get('custo_real', item.get('vUnCom', 0.0)) or 0.0)
            cfop_entrada = item.get('cfop_entrada') or map_supplier_cfop_to_entry_cfop(item.get('CFOP', ''))
            cfop_venda = item.get('cfop_venda_padrao') or map_supplier_cfop_to_sale_cfop(item.get('CFOP', ''))

            # 5. CRIAÇÃO OU ATUALIZAÇÃO DO PRODUTO
            if not matched_product:
                categoria_id = categorization_service.guess_category_id(item['NCM'], item['xProd'], conn=conn)
                created = product_service.create_product_from_nfe(
                    item_data=item,
                    supplier_id=supplier_id,
                    chave_acesso=chave,
                    categoria_id=categoria_id,
                    conn=conn,
                )
                product_id = created['id']
                old_stock = 0.0
                all_products.append(created)
            else:
                product_id = matched_product['id']
                old_cost = float(matched_product.get('custo') or 0.0)
                old_stock = float(matched_product.get('estoque_atual') or 0.0)
                old_preco = float(matched_product.get('preco_venda') or 0.0)
                old_margem = float(matched_product.get('margem_padrao') or 0.0)
                categoria_id = matched_product.get('categoria_id')

                # Se produto já tem categoria definida pelo usuário, reforça aprendizado de NCM
                if categoria_id and item.get('NCM'):
                    categorization_service.learn_ncm_category(item['NCM'], categoria_id, conn=conn)
                elif not categoria_id:
                    categoria_guess = categorization_service.guess_category_id(item['NCM'], item['xProd'], conn=conn)
                    if categoria_guess:
                        categoria_id = categoria_guess
                        cur.execute("UPDATE products SET categoria_id = ? WHERE id = ?", (categoria_guess, product_id))
                        cur.execute("""
                            INSERT INTO audit_log (entidade, entidade_id, acao, origem, payload)
                            VALUES ('product', ?, 'update_categoria', 'nfe_xml_import', ?)
                        """, (product_id, json.dumps({"categoria_id": categoria_guess, "fonte_categoria": "auto"})))

                # Atualiza CFOP padrão apenas se estiver vazio (nunca sobrescreve com CFOP bruto do fornecedor)
                existing_cfop = (matched_product.get('cfop_padrao') or '').strip()
                if not existing_cfop and cfop_venda:
                    cur.execute("UPDATE products SET cfop_padrao = ? WHERE id = ?", (cfop_venda, product_id))

                # Atualiza custo e recalcula preco_venda via pricing_service quando preco_venda == 0 ou custo mudou
                new_preco = old_preco
                new_margem = old_margem
                if new_cost > 0 and (old_preco <= 0 or abs(old_cost - new_cost) > 1e-6):
                    suggested_preco, applied_margin = pricing_service.calculate_sale_price_and_margin(
                        custo=new_cost,
                        categoria_id=categoria_id,
                        product_margin=old_margem if old_margem > 0 else None,
                        conn=conn,
                    )
                    new_preco = suggested_preco
                    if new_margem <= 0:
                        new_margem = applied_margin

                cur.execute(
                    "UPDATE products SET custo = ?, preco_venda = ?, margem_padrao = ? WHERE id = ?",
                    (new_cost, new_preco, new_margem, product_id),
                )
                matched_product['custo'] = new_cost
                matched_product['preco_venda'] = new_preco
                matched_product['margem_padrao'] = new_margem
                matched_product['estoque_atual'] = old_stock + qtd

                cur.execute("""
                    INSERT INTO audit_log (entidade, entidade_id, acao, origem, before_payload, after_payload)
                    VALUES ('product', ?, 'update_cost', 'nfe_xml_import', ?, ?)
                """, (
                    product_id,
                    json.dumps({"custo": old_cost, "preco_venda": old_preco}),
                    json.dumps({"custo": new_cost, "preco_venda": new_preco}),
                ))

                # Histórico de Custo
                if abs(old_cost - new_cost) > 1e-6:
                    cur.execute("""
                        INSERT INTO product_cost_history (product_id, old_cost, new_cost, supplier_id, nf_e_id)
                        VALUES (?, ?, ?, ?, ?)
                    """, (product_id, old_cost, new_cost, supplier_id, purchase_id))

            # 6. MOVIMENTAÇÃO DE ESTOQUE (Centralizada via stock_service)
            record_movement(product_id, 'entrada', qtd, new_cost, 'NF-e', purchase_id, conn=conn)

            cur.execute("""
                INSERT INTO audit_log (entidade, entidade_id, acao, origem, before_payload, after_payload)
                VALUES ('stock', ?, 'add', 'nfe_xml_import', ?, ?)
            """, (
                product_id,
                json.dumps({"estoque_atual": old_stock}),
                json.dumps({"estoque_atual": old_stock + qtd, "cfop_entrada": cfop_entrada}),
            ))

            # 7. REGISTRO DOS ITENS DA COMPRA
            cur.execute("""
                INSERT INTO purchase_items (purchase_id, product_id, descricao_xml, quantidade, valor_unitario, ncm)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (purchase_id, product_id, item['xProd'], qtd, new_cost, item['NCM']))

        # 8. CONTAS A PAGAR (Duplicatas)
        for dup in nfe_data.get('duplicatas', []):
            if dup['vencimento'] and dup['valor'] > 0:
                cur.execute("""
                    INSERT INTO accounts_payable (purchase_id, supplier_id, installment_number, amount, due_date)
                    VALUES (?, ?, ?, ?, ?)
                """, (purchase_id, supplier_id, dup['numero'], dup['valor'], dup['vencimento']))

        conn.commit()

        # 9. DISPARO DE EVENTOS DESACOPLADOS
        emit('NFeImported', {"chave_acesso": chave, "purchase_id": purchase_id})

        return {
            "status": "success",
            "chave": chave,
            "purchase_id": purchase_id,
            "sem_protocolo": nfe_data.get('sem_protocolo', False),
            "review_items": review_items,
        }

    finally:
        if conn:
            conn.close()

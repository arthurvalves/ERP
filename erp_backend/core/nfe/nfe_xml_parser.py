import re
import xml.etree.ElementTree as ET
from typing import Dict, Any


_ST_SUPPLIER_CFOPS = {"5401", "5403", "5404", "5405", "6401", "6403", "6404"}
_NORMAL_SUPPLIER_CFOPS = {"5101", "5102", "6101", "6102"}


def map_supplier_cfop_to_sale_cfop(supplier_cfop: str) -> str:
    """Mapeia o CFOP de saída do fornecedor para o CFOP padrão de venda interna."""
    cfop = re.sub(r"\D", "", str(supplier_cfop or ""))
    if not cfop:
        return ""
    if cfop in _ST_SUPPLIER_CFOPS or cfop.startswith(("54", "64")):
        return "5405"
    if cfop in _NORMAL_SUPPLIER_CFOPS or cfop.startswith(("51", "61")):
        return "5102"
    return "5102"


def map_supplier_cfop_to_entry_cfop(supplier_cfop: str) -> str:
    """Mapeia CFOP de saída do fornecedor (5xxx/6xxx) para CFOP de entrada (1xxx/2xxx)."""
    cfop = re.sub(r"\D", "", str(supplier_cfop or ""))
    if len(cfop) == 4:
        if cfop.startswith("5"):
            return "1" + cfop[1:]
        if cfop.startswith("6"):
            return "2" + cfop[1:]
    return cfop


def parse_nfe_xml(xml_content: str) -> Dict[str, Any]:
    """Lê uma string XML de NF-e e retorna um dicionário com os dados estruturados."""
    root = ET.fromstring(xml_content)

    # Validação do protocolo de autorização SEFAZ (protNFe)
    prot_nfe = root.find('.//{*}protNFe')
    sem_protocolo = False
    c_stat = None
    x_motivo = None
    if prot_nfe is not None:
        c_stat = (prot_nfe.findtext('.//{*}cStat') or '').strip()
        x_motivo = (prot_nfe.findtext('.//{*}xMotivo') or '').strip()
        if c_stat != '100':
            raise ValueError(
                f"NF-e não autorizada pela SEFAZ (cStat={c_stat or 'ausente'}: "
                f"{x_motivo or 'motivo não informado'})."
            )
    else:
        sem_protocolo = True

    # Chave de acesso: prioriza protNFe/infProt/chNFe; fallback para infNFe[@Id] sem prefixo 'NFe'
    chave = root.findtext('.//{*}protNFe/{*}infProt/{*}chNFe') or root.findtext('.//{*}chNFe')
    if not chave:
        inf_nfe = root.find('.//{*}infNFe')
        if inf_nfe is not None:
            raw_id = (inf_nfe.attrib.get('Id') or '').strip()
            if raw_id.upper().startswith('NFE'):
                raw_id = raw_id[3:]
            chave = raw_id or None

    numero = root.findtext('.//{*}nNF')
    serie = root.findtext('.//{*}serie')
    data_emissao = root.findtext('.//{*}dhEmi')
    valor_total = float(root.findtext('.//{*}vNF') or 0.0)
    natureza = root.findtext('.//{*}natOp')
    tipo = root.findtext('.//{*}tpNF')

    # Dados do Destinatário
    dest_cnpj = root.findtext('.//{*}dest/{*}CNPJ') or root.findtext('.//{*}dest/{*}CPF')
    dest_nome = root.findtext('.//{*}dest/{*}xNome')
    destinatario = {
        'cnpj': dest_cnpj,
        'nome': dest_nome,
    }

    # Dados do Fornecedor (Emitente)
    supplier = {
        'cnpj': root.findtext('.//{*}emit/{*}CNPJ'),
        'razao_social': root.findtext('.//{*}emit/{*}xNome'),
        'nome_fantasia': root.findtext('.//{*}emit/{*}xFant'),
        'ie': root.findtext('.//{*}emit/{*}IE'),
        'rua': root.findtext('.//{*}emit/{*}enderEmit/{*}xLgr'),
        'numero': root.findtext('.//{*}emit/{*}enderEmit/{*}nro'),
        'bairro': root.findtext('.//{*}emit/{*}enderEmit/{*}xBairro'),
        'cidade': root.findtext('.//{*}emit/{*}enderEmit/{*}xMun'),
        'uf': root.findtext('.//{*}emit/{*}enderEmit/{*}UF'),
        'cep': root.findtext('.//{*}emit/{*}enderEmit/{*}CEP'),
    }

    # Itens da NF-e
    items = []
    for det in root.findall('.//{*}det'):
        prod = det.find('.//{*}prod')
        imposto = det.find('.//{*}imposto')
        if prod is not None:
            v_prod = float(prod.findtext('.//{*}vProd') or 0.0)
            u_com = prod.findtext('.//{*}uCom')
            q_com = float(prod.findtext('.//{*}qCom') or 1.0)
            v_un_com = float(prod.findtext('.//{*}vUnCom') or 0.0)

            u_trib = prod.findtext('.//{*}uTrib')
            q_trib_raw = prod.findtext('.//{*}qTrib')
            v_un_trib_raw = prod.findtext('.//{*}vUnTrib')
            q_trib = float(q_trib_raw) if q_trib_raw is not None and q_trib_raw.strip() != '' else q_com
            v_un_trib = float(v_un_trib_raw) if v_un_trib_raw is not None and v_un_trib_raw.strip() != '' else v_un_com

            v_frete = float(prod.findtext('.//{*}vFrete') or 0.0)
            v_seguro = float(prod.findtext('.//{*}vSeg') or 0.0)
            v_outros = float(prod.findtext('.//{*}vOutro') or 0.0)
            v_desc = float(prod.findtext('.//{*}vDesc') or 0.0)

            v_ipi = 0.0
            v_st = 0.0
            if imposto is not None:
                v_ipi = float(imposto.findtext('.//{*}vIPI') or 0.0)
                v_st = float(imposto.findtext('.//{*}vICMSST') or 0.0)

            custo_total_item = (v_prod + v_frete + v_seguro + v_outros + v_ipi + v_st) - v_desc

            # Quando uTrib != uCom ou qTrib != qCom (com qTrib > 0), usa quantidade/custo tributável
            u_com_norm = (u_com or '').strip().upper()
            u_trib_norm = (u_trib or '').strip().upper()
            usa_tributavel = (
                q_trib > 0
                and ((u_trib_norm and u_com_norm and u_trib_norm != u_com_norm) or abs(q_trib - q_com) > 1e-6)
            )
            qtd_efetiva = q_trib if usa_tributavel else q_com
            unidade_efetiva = (u_trib if (usa_tributavel and u_trib) else u_com)
            if usa_tributavel:
                custo_unitario_real = custo_total_item / q_trib if q_trib > 0 else v_un_trib
            else:
                custo_unitario_real = custo_total_item / q_com if q_com > 0 else v_un_com

            raw_cfop = prod.findtext('.//{*}CFOP') or ''

            items.append({
                'cProd': prod.findtext('.//{*}cProd'),
                'xProd': prod.findtext('.//{*}xProd'),
                'cEAN': prod.findtext('.//{*}cEAN'),
                'cEANTrib': prod.findtext('.//{*}cEANTrib'),
                'NCM': prod.findtext('.//{*}NCM'),
                'CFOP': raw_cfop,
                'cfop_entrada': map_supplier_cfop_to_entry_cfop(raw_cfop),
                'cfop_venda_padrao': map_supplier_cfop_to_sale_cfop(raw_cfop),
                'uCom': u_com,
                'qCom': q_com,
                'vUnCom': v_un_com,
                'uTrib': u_trib,
                'qTrib': q_trib,
                'vUnTrib': v_un_trib,
                'usa_tributavel': usa_tributavel,
                'qtd_efetiva': qtd_efetiva,
                'unidade_efetiva': unidade_efetiva,
                'vProd': v_prod,
                'custo_real': custo_unitario_real,
            })

    # Contas a Pagar (Duplicatas)
    duplicatas = []
    for dup in root.findall('.//{*}dup'):
        num_dup = dup.findtext('.//{*}nDup')
        vencimento = dup.findtext('.//{*}dVenc')
        valor = float(dup.findtext('.//{*}vDup') or 0.0)
        duplicatas.append({
            'numero': num_dup,
            'vencimento': vencimento,
            'valor': valor
        })

    return {
        'header': {
            'chave_acesso': chave,
            'numero': numero,
            'serie': serie,
            'data_emissao': data_emissao,
            'valor_total': valor_total,
            'natureza_operacao': natureza,
            'tipo': tipo,
            'dest_cnpj': dest_cnpj,
            'sem_protocolo': sem_protocolo,
            'cStat': c_stat,
            'xMotivo': x_motivo,
        },
        'destinatario': destinatario,
        'sem_protocolo': sem_protocolo,
        'supplier': supplier,
        'items': items,
        'duplicatas': duplicatas,
    }

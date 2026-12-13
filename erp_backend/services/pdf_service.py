from fpdf import FPDF
import datetime
import os
from ..config import COMPANY
from .os_service import enrich_os_data

_enrich_os_data = enrich_os_data

_TYPO_MAP = str.maketrans({
    "\u2014": "-",
    "\u2013": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "*",
    "\u2026": "...",
    "\u00a0": " ",
})


def _s(text) -> str:
    """Sanitiza texto para latin-1 (compatível com fontes core Helvetica do FPDF)."""
    if text is None:
        return ""
    return str(text).translate(_TYPO_MAP).encode("latin-1", "replace").decode("latin-1")


def _count_multicell_lines(pdf: FPDF, width: float, height: float, text: str) -> int:
    """Conta linhas de multi_cell usando a API do fpdf2 (dry_run=True, output='LINES'), com fallback 1.7.x."""
    if not text:
        return 1
    try:
        lines = pdf.multi_cell(width, height, text, dry_run=True, output="LINES")
        return max(1, len(lines))
    except TypeError:
        lines = pdf.multi_cell(width, height, text, split_only=True)
        return max(1, len(lines))


def generate_os_pdf(filepath: str, os_data: dict, items: list):
    data = _enrich_os_data(os_data, items)

    pdf = FPDF(format='A4')
    pdf.add_page()

    # 1. MARGENS E FONTE
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=20)

    # 2. CABEÇALHO COM DADOS DA EMPRESA (config.COMPANY)
    pdf.set_xy(15, 15)
    pdf.set_font('Helvetica', 'B', 14)
    pdf.cell(108, 7, _s(COMPANY.get("nome", "AUTOCENTER")), border=0, ln=1, align='L')

    pdf.set_font('Helvetica', '', 8.5)
    pdf.set_x(15)
    pdf.cell(108, 4.5, _s(f"CNPJ: {COMPANY.get('cnpj', '')}  |  Fone: {COMPANY.get('telefone', '')}"), border=0, ln=1, align='L')
    pdf.set_x(15)
    pdf.cell(108, 4.5, _s(f"{COMPANY.get('endereco', '')} - {COMPANY.get('cidade_cep', '')}"), border=0, ln=1, align='L')

    # Bloco com fundo cinza claro à direita
    pdf.set_fill_color(240, 240, 240)
    pdf.rect(125, 15, 70, 18, style='F')

    pdf.set_font('Helvetica', 'B', 11)
    pdf.set_xy(125, 17)
    pdf.cell(70, 5, f"O.S. N°: {int(data.get('id', 0) or 0):05d}", border=0, ln=1, align='C')
    pdf.set_font('Helvetica', '', 9.5)
    pdf.set_xy(125, 22.5)
    pdf.cell(70, 4.5, _s(f"Status: {data.get('status', 'N/A')}"), border=0, ln=1, align='C')
    pdf.set_xy(125, 27)
    pdf.set_font('Helvetica', '', 8.5)
    pdf.cell(70, 4.5, f"Emissão: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}", border=0, ln=1, align='C')

    # --- 3. DADOS DO CLIENTE E VEÍCULO ---
    pdf.set_xy(15, 38)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(0, 6, "Dados do Cliente e Veículo", border=0, ln=1)

    y_box = pdf.get_y()
    box_h = 26
    pdf.rect(15, y_box, 180, box_h)
    pdf.line(105, y_box, 105, y_box + box_h)
    pdf.line(15, y_box + 13, 195, y_box + 13)

    cliente_nome = _s(data.get('cliente_nome') or 'Não informado')[:38]
    cliente_tel = _s(data.get('cliente_telefone') or 'Não informado')[:25]
    veiculo = _s(data.get('veiculo') or 'N/A')[:36]
    placa = _s(data.get('placa') or 'N/A')[:14]
    km_raw = data.get('km')
    km_str = f"{km_raw} km" if km_raw not in (None, '') else "Não informado"
    tecnico = _s(data.get('tecnico') or 'Não atribuído')[:34]

    pdf.set_font('Helvetica', '', 9.5)
    # Linha 1 do box: Cliente | Telefone
    pdf.set_xy(17, y_box + 4)
    pdf.cell(86, 5, f"Cliente: {cliente_nome}")
    pdf.set_xy(108, y_box + 4)
    pdf.cell(85, 5, f"Telefone: {cliente_tel}")

    # Linha 2 do box: Veículo + Placa | KM + Técnico
    pdf.set_xy(17, y_box + 15)
    pdf.cell(86, 4.5, f"Veículo: {veiculo}")
    pdf.set_xy(17, y_box + 20)
    pdf.cell(86, 4.5, f"Placa: {placa}")

    pdf.set_xy(108, y_box + 15)
    pdf.cell(85, 4.5, f"KM: {km_str}")
    pdf.set_xy(108, y_box + 20)
    pdf.cell(85, 4.5, f"Técnico: {tecnico}")

    # --- BLOCO DIAGNÓSTICO (ALTURA DINÂMICA COMPORTADA) ---
    pdf.set_xy(15, y_box + box_h + 6)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(0, 6, "Diagnóstico / Relato do Cliente", border=0, ln=1)

    desc = _s(data.get('descricao_problema') or '').strip()

    y_box_desc = pdf.get_y()
    pdf.set_font('Helvetica', '', 10)

    num_linhas = _count_multicell_lines(pdf, 174, 5, desc)
    altura_calculada = max(18, (num_linhas * 5) + 6)

    pdf.rect(15, y_box_desc, 180, altura_calculada)
    pdf.set_xy(18, y_box_desc + 3)
    pdf.multi_cell(174, 5, desc, border=0)

    pdf.set_xy(15, y_box_desc + altura_calculada + 8)

    # --- 4. TABELA DE ITENS ---
    pdf.set_font('Helvetica', 'B', 10)
    pdf.set_fill_color(40, 40, 40)
    pdf.set_text_color(255, 255, 255)

    pdf.cell(130, 8, "  Descrição", border=0, fill=True)
    pdf.cell(20, 8, "Qtd", border=0, align='C', fill=True)
    pdf.cell(30, 8, "Subtotal  ", border=0, align='R', fill=True, ln=1)

    pdf.set_text_color(0, 0, 0)
    pdf.set_font('Helvetica', '', 10)

    for it in (items or []):
        t = _s(it.get('tipo', 'peca')).upper()
        q = float(it.get('quantidade', 0))
        vu = float(it.get('preco_unitario', 0.0))
        sub = (q * vu) - float(it.get('desconto_item', 0.0))
        nome = _s(f" [{t}] {it.get('nome', '')}")

        pdf.cell(130, 8, nome[:70], border='B')
        pdf.cell(20, 8, f"{q:.2f}", border='B', align='C')
        pdf.cell(30, 8, f"R$ {sub:.2f}", border='B', align='R', ln=1)

    pdf.ln(4)

    # --- 5. TOTALIZADORES ---
    pdf.set_font('Helvetica', '', 10)
    pdf.cell(150, 6, "Total Peças:", align='R')
    pdf.cell(30, 6, f"R$ {float(data.get('total_pecas', 0.0)):.2f}", align='R', ln=1)

    pdf.cell(150, 6, "Total M.O.:", align='R')
    pdf.cell(30, 6, f"R$ {float(data.get('total_servicos', 0.0)):.2f}", align='R', ln=1)

    pdf.set_font('Helvetica', 'B', 11)
    pdf.cell(150, 8, "TOTAL GERAL:", align='R')
    pdf.cell(30, 8, f"R$ {float(data.get('total_geral', 0.0)):.2f}", align='R', ln=1)

    # --- 6. INFORMAÇÕES DE GARANTIA ---
    garantia_dias = int(data.get('garantia_dias', COMPANY.get('garantia_padrao_dias', 90)) or 90)
    pdf.ln(4)
    pdf.set_font('Helvetica', 'B', 9.5)
    pdf.cell(0, 5, "Termo de Garantia", border=0, ln=1)
    pdf.set_font('Helvetica', '', 8.5)
    garantia_texto = (
        f"Garantia de {garantia_dias} dias para serviços executados e peças fornecidas, "
        f"contados a partir da data de entrega/fechamento desta Ordem de Serviço, "
        f"mediante apresentação deste documento."
    )
    pdf.multi_cell(180, 4.5, garantia_texto, border=0)

    # --- 7. ASSINATURAS (BLINDADAS CONTRA QUEBRA DE PÁGINA) ---
    if pdf.get_y() > 240:
        pdf.add_page()

    pdf.set_y(-30)
    pdf.set_font('Helvetica', '', 10)

    y_line = pdf.get_y()
    pdf.line(25, y_line, 85, y_line)
    pdf.line(125, y_line, 185, y_line)

    pdf.set_y(y_line + 2)
    pdf.cell(10, 5, "", border=0)
    pdf.cell(60, 5, "Assinatura Cliente", align='C')
    pdf.cell(40, 5, "", border=0)
    pdf.cell(60, 5, "Assinatura Técnico", align='C', ln=1)

    pdf.output(filepath)


def generate_quote_pdf(filepath: str, quote_data: dict, items: list):
    """Gera o PDF A4 de um Orçamento."""
    pdf = FPDF(format='A4')
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=20)

    # 1. Cabeçalho da empresa
    pdf.set_xy(15, 15)
    pdf.set_font('Helvetica', 'B', 14)
    pdf.cell(108, 7, _s(COMPANY.get("nome", "AUTOCENTER")), border=0, ln=1, align='L')

    pdf.set_font('Helvetica', '', 8.5)
    pdf.set_x(15)
    pdf.cell(108, 4.5, _s(f"CNPJ: {COMPANY.get('cnpj', '')}  |  Fone: {COMPANY.get('telefone', '')}"), border=0, ln=1, align='L')
    pdf.set_x(15)
    pdf.cell(108, 4.5, _s(f"{COMPANY.get('endereco', '')} - {COMPANY.get('cidade_cep', '')}"), border=0, ln=1, align='L')

    # Bloco do número do orçamento à direita
    pdf.set_fill_color(240, 240, 240)
    pdf.rect(125, 15, 70, 18, style='F')

    pdf.set_font('Helvetica', 'B', 11)
    pdf.set_xy(125, 17)
    pdf.cell(70, 5, f"ORÇAMENTO N°: {int(quote_data.get('id', 0) or 0):05d}", border=0, ln=1, align='C')
    pdf.set_font('Helvetica', '', 9.5)
    pdf.set_xy(125, 22.5)
    pdf.cell(70, 4.5, _s(f"Status: {quote_data.get('status', 'Pendente')}"), border=0, ln=1, align='C')
    pdf.set_xy(125, 27)
    pdf.set_font('Helvetica', '', 8.5)
    pdf.cell(70, 4.5, f"Emissão: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}", border=0, ln=1, align='C')

    # 2. Dados do Cliente e Veículo
    pdf.set_xy(15, 38)
    pdf.set_font('Helvetica', 'B', 10)
    pdf.cell(0, 6, "Dados do Cliente e Veículo", border=0, ln=1)

    y_box = pdf.get_y()
    box_h = 20
    pdf.rect(15, y_box, 180, box_h)
    pdf.line(105, y_box, 105, y_box + box_h)
    pdf.line(15, y_box + 10, 195, y_box + 10)

    cliente_nome = _s(quote_data.get('cliente_nome') or 'Não informado')[:38]
    cliente_tel = _s(quote_data.get('cliente_telefone') or 'Não informado')[:25]
    veiculo = _s(quote_data.get('veiculo') or 'N/A')[:36]
    placa = _s(quote_data.get('placa') or 'N/A')[:14]

    pdf.set_font('Helvetica', '', 9.5)
    pdf.set_xy(17, y_box + 2.5)
    pdf.cell(86, 5, f"Cliente: {cliente_nome}")
    pdf.set_xy(108, y_box + 2.5)
    pdf.cell(85, 5, f"Telefone: {cliente_tel}")

    pdf.set_xy(17, y_box + 12.5)
    pdf.cell(86, 5, f"Veículo: {veiculo}")
    pdf.set_xy(108, y_box + 12.5)
    pdf.cell(85, 5, f"Placa: {placa}")

    pdf.set_xy(15, y_box + box_h + 8)

    # 3. Tabela de itens
    pdf.set_font('Helvetica', 'B', 10)
    pdf.set_fill_color(40, 40, 40)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(130, 8, "  Descrição", border=0, fill=True)
    pdf.cell(20, 8, "Qtd", border=0, align='C', fill=True)
    pdf.cell(30, 8, "Subtotal  ", border=0, align='R', fill=True, ln=1)

    pdf.set_text_color(0, 0, 0)
    pdf.set_font('Helvetica', '', 10)

    total_pecas = 0.0
    total_servicos = 0.0
    for it in (items or []):
        is_srv = bool(it.get('is_servico')) or str(it.get('tipo', '')).lower() == 'servico'
        t = "SERVICO" if is_srv else "PECA"
        q = float(it.get('quantidade', 0))
        vu = float(it.get('preco_unitario', 0.0))
        sub = q * vu
        if is_srv:
            total_servicos += sub
        else:
            total_pecas += sub
        nome = _s(f" [{t}] {it.get('nome', '')}")
        pdf.cell(130, 8, nome[:70], border='B')
        pdf.cell(20, 8, f"{q:.2f}", border='B', align='C')
        pdf.cell(30, 8, f"R$ {sub:.2f}", border='B', align='R', ln=1)

    total_geral = total_pecas + total_servicos if items else float(quote_data.get('total', 0.0) or 0.0)

    pdf.ln(4)
    pdf.set_font('Helvetica', '', 10)
    pdf.cell(150, 6, "Total Peças:", align='R')
    pdf.cell(30, 6, f"R$ {total_pecas:.2f}", align='R', ln=1)
    pdf.cell(150, 6, "Total M.O.:", align='R')
    pdf.cell(30, 6, f"R$ {total_servicos:.2f}", align='R', ln=1)

    pdf.set_font('Helvetica', 'B', 11)
    pdf.cell(150, 8, "TOTAL DO ORÇAMENTO:", align='R')
    pdf.cell(30, 8, f"R$ {total_geral:.2f}", align='R', ln=1)

    pdf.ln(6)
    pdf.set_font('Helvetica', 'B', 9.5)
    pdf.cell(0, 5, "Observações", border=0, ln=1)
    pdf.set_font('Helvetica', '', 8.5)
    pdf.multi_cell(
        180,
        4.5,
        "Este orçamento tem validade de 7 dias a partir da data de emissão e está sujeito à disponibilidade de peças em estoque. "
        "Os serviços somente serão executados após aprovação do cliente.",
        border=0,
    )

    pdf.output(filepath)

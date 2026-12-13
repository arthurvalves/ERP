import json
import os
import datetime
import unicodedata
from ..config import COMPANY
from .os_service import enrich_os_data


def _ascii_safe(text: str) -> str:
    return unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")

CONFIG_FILE = "printer_config.json"

def get_default_printer() -> str:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f).get("printer", "TXT (Salvar arquivo)")
        except Exception:
            pass
    return "TXT (Salvar arquivo)"

def set_default_printer(printer_name: str):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump({"printer": printer_name}, f)

def get_available_printers() -> list:
    # Em um ambiente real Windows, usaríamos win32print.EnumPrinters
    # Aqui vamos mockar impressoras clássicas de balcão e a opção virtual PDF/TXT
    return [
        "TXT (Salvar arquivo)",
        "PDF (Salvar arquivo)",
        "LPT1 (ESC/POS Direto)",
        "COM1 (ESC/POS Serial)",
        "Impressora Termica USB 80mm",
        "Microsoft Print to PDF"
    ]

def format_line(left: str, right: str, width: int = 40) -> str:
    spaces = width - len(left) - len(right)
    if spaces < 0:
        left = left[:width - len(right) - 1]
        spaces = 1
    return f"{left}{' ' * spaces}{right}"

def generate_os_receipt_text(os_id: int, os_data: dict, items: list) -> str:
    now = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    enriched = enrich_os_data({**(os_data or {}), "id": os_id or (os_data or {}).get("id")}, items)

    placa = _ascii_safe(enriched.get("placa", ""))[:10]
    status = _ascii_safe(enriched.get("status", ""))[:10]
    veiculo = _ascii_safe(enriched.get("veiculo", ""))[:30]
    cliente = _ascii_safe(enriched.get("cliente_nome", "") or "NAO INFORMADO")[:31]
    km_raw = enriched.get("km")
    km_str = _ascii_safe(str(km_raw))[:35] if km_raw not in (None, "") else "NAO INFORMADO"
    tecnico = _ascii_safe(enriched.get("tecnico", "") or "NAO INFORMADO")[:31]

    lines = []
    lines.append(COMPANY["nome"].center(40))
    lines.append(COMPANY["cnpj"].center(40))
    lines.append(COMPANY["endereco"].center(40))
    lines.append(COMPANY["cidade_cep"].center(40))
    lines.append("ORDEM DE SERVICO".center(40))
    lines.append("-" * 40)
    lines.append(format_line(f"OS NUM: {os_id:05d}", now))
    lines.append(format_line(f"PLACA: {placa}", f"STATUS: {status}"))
    lines.append(f"VEICULO: {veiculo}")
    lines.append(f"CLIENTE: {cliente}")
    lines.append(f"KM: {km_str}")
    lines.append(f"TECNICO: {tecnico}")
    lines.append("-" * 40)
    lines.append(format_line("QTD  DESCRICAO", "SUBTOTAL"))
    lines.append("-" * 40)
    
    for item in items:
        qtd = float(item['quantidade'])
        vu = float(item['preco_unitario'])
        subt = (qtd * vu) - float(item.get('desconto_item', 0.0))
        nome = str(item.get('nome', ''))[:28].upper()
        
        # Linha principal do item
        lines.append(format_line(f"{qtd:.2f}x {nome}", f"R$ {subt:.2f}"))
        
    lines.append("-" * 40)
    lines.append(format_line("TOTAL PECAS:", f"R$ {os_data.get('total_pecas',0):.2f}"))
    lines.append(format_line("TOTAL M.O.:", f"R$ {os_data.get('total_servicos',0):.2f}"))
    lines.append("-" * 40)
    lines.append(format_line("TOTAL GERAL:", f"R$ {os_data.get('total_geral',0):.2f}"))
    lines.append("=" * 40)
    lines.append("ASSINATURA DO CLIENTE".center(40))
    lines.append("")
    lines.append("_________________________________".center(40))
    lines.append("=" * 40)
    return "\n".join(lines)

def generate_receipt_text(sale_id: int, cart: list, total: float, payment_method: str, desconto_total: float = 0.0) -> str:
    now = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    
    lines = [COMPANY["nome"].center(40)]
    lines.append(COMPANY["cnpj"].center(40))
    lines.append(COMPANY["endereco"].center(40))
    lines.append(COMPANY["cidade_cep"].center(40))
    lines.append(f"FONE: {COMPANY['telefone']}".center(40))
    lines.append("-" * 40)
    lines.append(format_line("VENDA / CUPOM", now))
    lines.append(format_line(f"DOC: {sale_id:06d}", "OPERADOR: CAIXA 01"))
    lines.append("-" * 40)
    lines.append("CLIENTE: CONSUMIDOR FINAL")
    lines.append("CPF/CNPJ: NAO INFORMADO")
    lines.append("-" * 40)
    
    for item in cart:
        prod = item['product']
        qtd = float(item['quantidade'])
        vu = float(item['preco_unitario'])
        desc_item = float(item.get('desconto_item', 0.0))
        subt = (qtd * vu) - desc_item
        
        nome = (prod.nome or "PRODUTO").upper()[:30]
        sku = (prod.sku or "0000")[:6]
        
        lines.append(f"{sku}  {nome}")
        left_line = f"       {qtd:.2f} X {vu:.2f}"
        right_line = f"SUBTOTAL: {subt:.2f}"
        lines.append(format_line(left_line, right_line))
        if desc_item > 0:
            lines.append(format_line("       DESC. ITEM:", f"-{desc_item:.2f}"))
        
    lines.append("-" * 40)
    subtotal_geral = total + desconto_total
    lines.append(format_line("SUBTOTAL:", f"{subtotal_geral:.2f}"))
    lines.append(format_line("DESCONTO TOTAL:", f"{desconto_total:.2f}"))
    lines.append("-" * 40)
    lines.append(format_line("TOTAL:", f"{total:.2f}"))
    lines.append(format_line("PAGAMENTO:", payment_method.upper()))
    lines.append("=" * 40)
    lines.append("OBRIGADO PELA PREFERENCIA".center(40))
    lines.append("VOLTE SEMPRE!".center(40))
    lines.append("=" * 40)
    
    return "\n".join(lines)

def save_receipt_pdf(text: str, filepath: str):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import mm
    
    width = 80 * mm
    lines = text.split('\n')
    height = (len(lines) * 12) + 40 
    c = canvas.Canvas(filepath, pagesize=(width, height))
    c.setFont("Courier-Bold", 9)
    y = height - 20
    for line in lines:
        c.drawString(10, y, line)
        y -= 12
    c.save()

def save_receipt_txt(text: str, filepath: str):
    """Salva o texto do cupom em um arquivo .txt simples, ideal para impressoras térmicas."""
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(text)
    except IOError as e:
        raise IOError(f"Não foi possível salvar o arquivo de texto do cupom: {e}") from e

def print_raw_text(printer_name: str, text: str) -> bool:
    """Envia o texto cru diretamente para a fila da impressora térmica usando pywin32."""
    try:
        import win32print
        
        # Converte para latin-1 (padrão de impressoras térmicas) ou cp850
        raw_data = text.encode('latin-1', errors='replace') 
        
        hprinter = win32print.OpenPrinter(printer_name)
        try:
            win32print.StartDocPrinter(hprinter, 1, ("Cupom Thermal", None, "RAW"))
            win32print.StartPagePrinter(hprinter)
            win32print.WritePrinter(hprinter, raw_data)
            
            # Comando ESC/POS universal de corte de papel (Cut) e avanço de linhas
            win32print.WritePrinter(hprinter, b"\n\n\n\n\n\x1d\x56\x00") 
            
            win32print.EndPagePrinter(hprinter)
            win32print.EndDocPrinter(hprinter)
        finally:
            win32print.ClosePrinter(hprinter)
            
        return True
    except ImportError:
        print("pywin32 não instalado, fallback para os.startfile")
        return False
    except Exception as e:
        print(f"Erro ao imprimir via win32print: {e}")
        return False
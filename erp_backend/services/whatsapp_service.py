import ctypes
import logging
import os
import re
import struct
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from datetime import date, datetime
from typing import Optional, Union

logger = logging.getLogger(__name__)
_tls = threading.local()
_send_lock = threading.Lock()


def normalize_phone(telefone: Optional[str]) -> Optional[str]:
    """Normaliza telefone brasileiro para formato DDI+DDD+Número (12 ou 13 dígitos) ou None."""
    if not telefone:
        return None
    digits = "".join(ch for ch in str(telefone) if ch.isdigit())
    if len(digits) in (10, 11):
        return "55" + digits
    if digits.startswith("55") and len(digits) in (12, 13):
        return digits
    return None


def _to_date(due_date: Union[datetime, date, str]) -> date:
    if isinstance(due_date, datetime):
        return due_date.date()
    if isinstance(due_date, date):
        return due_date
    return datetime.strptime(str(due_date)[:10], "%Y-%m-%d").date()


def build_os_message(os_id: int) -> str:
    """Monta mensagem detalhada da Ordem de Serviço com peças, mão de obra e totais."""
    try:
        from ..utils.db import fetchall, fetchone

        os_row = fetchone(
            """
            SELECT so.id, so.status, so.total_pecas, so.total_servicos, so.total_geral,
                   so.km_entrada, so.descricao_problema,
                   c.nome_razao_social AS cliente_nome,
                   v.plate, v.brand, v.model, v.year, v.current_km
            FROM service_orders so
            LEFT JOIN customers c ON c.id = so.customer_id
            LEFT JOIN vehicles v ON v.id = so.vehicle_id
            WHERE so.id = ?
            """,
            (os_id,),
        )
        if not os_row:
            return (
                f"Olá! Segue sua Ordem de Serviço Nº {os_id:05d}.\n\n"
                "O documento completo pode ser consultado em nossa oficina.\n"
                "Qualquer dúvida, estamos à disposição."
            )

        items = fetchall(
            """
            SELECT soi.tipo, soi.quantidade, soi.preco_unitario, soi.desconto_item, p.nome
            FROM service_order_items soi
            JOIN products p ON p.id = soi.product_id
            WHERE soi.service_order_id = ?
            ORDER BY CASE WHEN soi.tipo = 'peca' THEN 0 ELSE 1 END, soi.id
            """,
            (os_id,),
        )

        first_name = (os_row["cliente_nome"] or "").strip().split(" ")[0] or "Cliente"
        veic_parts = [p for p in (os_row["brand"], os_row["model"], str(os_row["year"] or "")) if p]
        veic_str = " ".join(veic_parts) or "Veículo"
        placa = os_row["plate"] or "--"
        km = os_row["km_entrada"] or os_row["current_km"]

        lines = [
            f"Olá, {first_name}! Segue o resumo da sua *Ordem de Serviço Nº {os_id:05d}* — *Odair AutoCenter*:",
            "",
            f"*Veículo:* {veic_str} | *Placa:* {placa}" + (f" | *KM:* {km}" if km else ""),
            f"*Status:* {os_row['status'] or 'Aberta'}",
        ]

        pecas = [it for it in items if it["tipo"] == "peca"]
        servs = [it for it in items if it["tipo"] != "peca"]

        if pecas:
            lines.append("")
            lines.append("*Peças / Produtos:*")
            for it in pecas:
                sub = (float(it["quantidade"]) * float(it["preco_unitario"])) - float(it["desconto_item"] or 0)
                q = int(it["quantidade"]) if float(it["quantidade"]).is_integer() else it["quantidade"]
                lines.append(f"• {q}x {it['nome']} — R$ {sub:.2f}")

        if servs:
            lines.append("")
            lines.append("*Mão de Obra / Serviços:*")
            for it in servs:
                sub = (float(it["quantidade"]) * float(it["preco_unitario"])) - float(it["desconto_item"] or 0)
                q = int(it["quantidade"]) if float(it["quantidade"]).is_integer() else it["quantidade"]
                lines.append(f"• {q}x {it['nome']} — R$ {sub:.2f}")

        lines.extend([
            "",
            f"Peças: R$ {float(os_row['total_pecas'] or 0):.2f}",
            f"Mão de Obra: R$ {float(os_row['total_servicos'] or 0):.2f}",
            f"*TOTAL GERAL: R$ {float(os_row['total_geral'] or 0):.2f}*",
            "",
            "Segue sua OS em PDF abaixo.",
            "Qualquer dúvida, estamos à disposição!",
        ])
        return "\n".join(lines)
    except Exception:
        logger.exception("Erro ao montar mensagem detalhada da OS #%s", os_id)
        return (
            f"Olá! Segue sua Ordem de Serviço Nº {os_id:05d}.\n\n"
            "O documento completo pode ser consultado em nossa oficina.\n"
            "Qualquer dúvida, estamos à disposição."
        )


def build_installment_message(
    customer_name: str,
    due_date: Union[datetime, date, str],
    amount: float,
    installment_str: str,
) -> str:
    first_name = (customer_name or "").strip().split(" ")[0] or "Cliente"
    due_d = _to_date(due_date)
    due_date_formatted = due_d.strftime("%d/%m/%Y")
    today = datetime.now().date()

    if due_d < today:
        msg = (
            f"Olá, {first_name}! Notamos que sua parcela ({installment_str}) no valor de "
            f"R$ {float(amount):.2f} venceu em {due_date_formatted}.\n\n"
            "Caso já tenha efetuado o pagamento, por favor desconsidere. Qualquer dúvida, estamos à disposição!"
        )
    else:
        msg = (
            f"Olá, {first_name}! Passando para lembrar sobre sua parcela ({installment_str}) "
            f"no valor de R$ {float(amount):.2f}, com vencimento em {due_date_formatted}.\n\n"
            "Agradecemos a sua preferência!"
        )
    return msg


def build_maintenance_message(
    customer_name: str,
    vehicle_plate: str,
    vehicle_model: str,
    alert_type: str = "revisão periódica",
) -> str:
    first_name = (customer_name or "").strip().split(" ")[0] or "Cliente"
    msg = f"Olá, {first_name}! Tudo bem?\n\n"
    msg += (
        f"Notamos que o serviço de {alert_type} do seu {vehicle_model} "
        f"(placa {vehicle_plate}) está vencendo.\n\n"
    )
    msg += (
        "Gostaria de agendar um horário conosco para garantir que seu veículo continue "
        "rodando com segurança? Estamos à disposição!"
    )
    return msg


def copy_file_to_clipboard(filepath: str) -> bool:
    """Copia um arquivo para a área de transferência do Windows (CF_HDROP) para colar com Ctrl+V no WhatsApp."""
    if sys.platform != "win32" or not filepath or not os.path.exists(filepath):
        return False
    try:
        abs_path = os.path.abspath(filepath)
        # Estrutura DROPFILES (20 bytes): pFiles=20, pt=(0,0), fNC=0, fWide=1 (UTF-16LE)
        header = struct.pack("<IiiII", 20, 0, 0, 0, 1)
        files_bytes = (abs_path + "\0\0").encode("utf-16le")
        data = header + files_bytes

        CF_HDROP = 15
        GMEM_MOVEABLE = 0x0002

        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_int
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.restype = ctypes.c_void_p

        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_int
        user32.EmptyClipboard.argtypes = []
        user32.EmptyClipboard.restype = ctypes.c_int
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = ctypes.c_int

        h_global = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h_global:
            return False

        ptr = kernel32.GlobalLock(h_global)
        if not ptr:
            kernel32.GlobalFree(h_global)
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h_global)

        if not user32.OpenClipboard(None):
            kernel32.GlobalFree(h_global)
            return False
        try:
            user32.EmptyClipboard()
            if not user32.SetClipboardData(CF_HDROP, h_global):
                kernel32.GlobalFree(h_global)
                return False
            # Após SetClipboardData com sucesso, o sistema passa a ser dono de h_global
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        logger.exception("Falha ao copiar arquivo para a área de transferência: %s", filepath)
        return False


def _cleanup_old_temp_pdfs(out_dir: str, max_age_days: int = 7):
    """Remove PDFs temporários antigos para não acumular lixo em %TEMP%."""
    try:
        cutoff = time.time() - (max_age_days * 86400)
        for name in os.listdir(out_dir):
            if not name.lower().endswith(".pdf"):
                continue
            full = os.path.join(out_dir, name)
            try:
                if os.path.isfile(full) and os.path.getmtime(full) < cutoff:
                    os.remove(full)
            except OSError:
                pass
    except OSError:
        pass


def generate_os_pdf_for_whatsapp(
    os_id: int,
    os_data: Optional[dict] = None,
    items: Optional[list] = None,
) -> Optional[str]:
    """Gera o PDF da OS em pasta temporária e copia o arquivo para a área de transferência."""
    try:
        from ..utils.db import fetchall, fetchone
        from . import pdf_service

        if not os_data:
            row = fetchone(
                """
                SELECT so.id, so.status, so.total_pecas, so.total_servicos, so.total_geral,
                       so.km_entrada, so.descricao_problema,
                       v.plate AS placa,
                       TRIM(COALESCE(v.brand, '') || ' ' || COALESCE(v.model, '') || ' ' || COALESCE(CAST(v.year AS TEXT), '')) AS veiculo
                FROM service_orders so
                LEFT JOIN vehicles v ON v.id = so.vehicle_id
                WHERE so.id = ?
                """,
                (os_id,),
            )
            if not row:
                return None
            os_data = dict(row)
        else:
            os_data = dict(os_data)
            os_data.setdefault("id", os_id)

        if items is None:
            rows = fetchall(
                """
                SELECT soi.tipo, soi.quantidade, soi.preco_unitario, soi.desconto_item, p.nome
                FROM service_order_items soi
                JOIN products p ON p.id = soi.product_id
                WHERE soi.service_order_id = ?
                ORDER BY CASE WHEN soi.tipo = 'peca' THEN 0 ELSE 1 END, soi.id
                """,
                (os_id,),
            )
            items = [dict(r) for r in rows]

        placa_raw = str(os_data.get("placa") or os_data.get("plate") or "").strip().upper()
        placa_safe = re.sub(r"[^A-Z0-9-]", "", placa_raw)
        filename = f"OS_{int(os_id):05d}_{placa_safe}.pdf" if placa_safe else f"OS_{int(os_id):05d}.pdf"
        out_dir = os.path.join(tempfile.gettempdir(), "odair_erp_pdfs")
        os.makedirs(out_dir, exist_ok=True)
        _cleanup_old_temp_pdfs(out_dir, max_age_days=7)
        filepath = os.path.join(out_dir, filename)

        pdf_service.generate_os_pdf(filepath, os_data, items)
        copy_file_to_clipboard(filepath)
        return filepath
    except Exception:
        logger.exception("Erro ao gerar/copiar PDF da OS #%s para WhatsApp", os_id)
        return None


def copy_text_to_clipboard(text: str) -> bool:
    """Copia texto Unicode para a área de transferência do Windows (CF_UNICODETEXT)."""
    if sys.platform != "win32" or text is None:
        return False
    try:
        data = (str(text) + "\0").encode("utf-16le")
        CF_UNICODETEXT = 13
        GMEM_MOVEABLE = 0x0002

        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_int
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.restype = ctypes.c_void_p

        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_int
        user32.EmptyClipboard.argtypes = []
        user32.EmptyClipboard.restype = ctypes.c_int
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.argtypes = []
        user32.CloseClipboard.restype = ctypes.c_int

        h_global = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h_global:
            return False
        ptr = kernel32.GlobalLock(h_global)
        if not ptr:
            kernel32.GlobalFree(h_global)
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h_global)

        if not user32.OpenClipboard(None):
            kernel32.GlobalFree(h_global)
            return False
        try:
            user32.EmptyClipboard()
            if not user32.SetClipboardData(CF_UNICODETEXT, h_global):
                kernel32.GlobalFree(h_global)
                return False
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        logger.exception("Falha ao copiar texto para a área de transferência.")
        return False


def _get_foreground_window_title() -> str:
    """Retorna o título da janela ativa no Windows."""
    if sys.platform != "win32":
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


def _is_whatsapp_foreground() -> bool:
    return "whatsapp" in _get_foreground_window_title().lower()


def _is_whatsapp_window_open() -> bool:
    """Verifica rapidamente via Win32 EnumWindows se já existe uma janela do WhatsApp aberta."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        found = [False]
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def _cb(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    if "whatsapp" in buf.value.lower():
                        found[0] = True
                        return False
            return True

        user32.EnumWindows(WNDENUMPROC(_cb), 0)
        return found[0]
    except Exception:
        return True


def _send_key_combo(vk_codes: list[int]):
    """Envia combinação de teclas via Win32 keybd_event (pressiona em ordem, solta na ordem inversa)."""
    if sys.platform != "win32":
        return
    KEYEVENTF_KEYUP = 0x0002
    user32 = ctypes.windll.user32
    for vk in vk_codes:
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.03)
    for vk in reversed(vk_codes):
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.03)


def _auto_paste_and_send_worker(
    has_attachment: bool,
    chat_load_delay: float = 2.5,
    after_text_delay: float = 1.0,
    preview_delay: float = 2.5,
):
    """Aguarda o WhatsApp Desktop ficar em foco, envia o texto (Enter) e, se houver PDF, cola (Ctrl+V) e envia (Enter)."""
    VK_CONTROL = 0x11
    VK_V = 0x56
    VK_RETURN = 0x0D

    with _send_lock:
        # 1. Aguarda até 12s o WhatsApp vir para primeiro plano
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            if _is_whatsapp_foreground():
                break
            time.sleep(0.25)
        else:
            logger.warning("Auto-envio WhatsApp cancelado: janela do WhatsApp não ficou em foco em 12s.")
            return

        # 2. Aguarda a conversa do contato carregar no WhatsApp Desktop
        time.sleep(chat_load_delay)
        if not _is_whatsapp_foreground():
            logger.warning("Auto-envio WhatsApp cancelado: usuário mudou de janela antes do envio.")
            return

        # 3. Envia a mensagem de texto preenchida via whatsapp://send
        _send_key_combo([VK_RETURN])

        # 4. Se houver PDF copiado no clipboard: aguarda, cola (Ctrl+V), aguarda preview e envia (Enter)
        if has_attachment:
            time.sleep(after_text_delay)
            if not _is_whatsapp_foreground():
                logger.warning("Auto-envio WhatsApp cancelado antes de colar PDF: foco saiu do WhatsApp.")
                return
            _send_key_combo([VK_CONTROL, VK_V])
            time.sleep(preview_delay)
            if not _is_whatsapp_foreground():
                logger.warning("Auto-envio WhatsApp cancelado após colar PDF: foco saiu do WhatsApp.")
                return
            _send_key_combo([VK_RETURN])

        logger.info("Auto-envio WhatsApp executado (anexo=%s, delay=%.1fs).", has_attachment, chat_load_delay)


def _dispatch_whatsapp_message(phone_digits: str, msg: str):
    """Abre o WhatsApp desktop (protocolo whatsapp://) ou web (wa.me) com texto preenchido."""
    has_attachment = bool(getattr(_tls, "has_attachment", False))
    auto_send = sys.platform == "win32" and os.environ.get("ERP_WPP_AUTO_SEND", "1") == "1"
    was_open = _is_whatsapp_window_open() if auto_send else True
    chat_delay = 2.5 if was_open else 6.5
    text = urllib.parse.quote(msg, safe="")
    try:
        os.startfile(f"whatsapp://send?phone={phone_digits}&text={text}")
        if auto_send:
            t = threading.Thread(
                target=_auto_paste_and_send_worker,
                args=(has_attachment, chat_delay),
                daemon=True,
            )
            t.start()
            if os.environ.get("ERP_WPP_SYNC") == "1":
                t.join(timeout=25.0)
    except Exception:
        logger.debug("Protocolo whatsapp:// indisponível, abrindo wa.me no navegador.")
        webbrowser.open(f"https://wa.me/{phone_digits}?text={text}")


def send_os_whatsapp(
    telefone: str,
    os_id: int,
    os_data: Optional[dict] = None,
    items: Optional[list] = None,
    copy_pdf: bool = True,
) -> Optional[str]:
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    pdf_path = None
    if copy_pdf and os_id:
        pdf_path = generate_os_pdf_for_whatsapp(os_id, os_data=os_data, items=items)
    msg = build_os_message(os_id)
    _tls.has_attachment = bool(pdf_path)
    try:
        _dispatch_whatsapp_message(phone_digits, msg)
    finally:
        _tls.has_attachment = False
    return pdf_path


def _load_quote_full(quote_id: int):
    """Carrega dados completos do orçamento (com cliente e veículo) e itens."""
    from ..utils.db import fetchall, fetchone

    row = fetchone(
        """
        SELECT q.id, q.status, q.total, q.data_criacao,
               c.nome_razao_social AS cliente_nome, c.telefone AS cliente_telefone,
               v.plate AS placa, v.brand, v.model, v.year
        FROM quotes q
        LEFT JOIN customers c ON c.id = q.customer_id
        LEFT JOIN vehicles v ON v.id = q.vehicle_id
        WHERE q.id = ?
        """,
        (quote_id,),
    )
    if not row:
        return None, []
    q_data = dict(row)
    veic_parts = [p for p in (q_data.get("brand"), q_data.get("model"), str(q_data.get("year") or "")) if p]
    q_data["veiculo"] = " ".join(veic_parts) or "Veículo"

    items = fetchall(
        """
        SELECT i.quantidade, i.preco_unitario, p.nome, p.is_servico
        FROM quote_items i
        JOIN products p ON p.id = i.product_id
        WHERE i.quote_id = ?
        ORDER BY CASE WHEN COALESCE(p.is_servico, 0) = 0 THEN 0 ELSE 1 END, i.id
        """,
        (quote_id,),
    )
    return q_data, [dict(it) for it in items]


def build_quote_message(quote_id: int) -> str:
    """Monta mensagem detalhada de Orçamento com peças, mão de obra e total."""
    try:
        q_data, items = _load_quote_full(quote_id)
        if not q_data:
            return (
                f"Olá! Segue seu Orçamento Nº {int(quote_id):05d} — Odair AutoCenter.\n\n"
                "Segue seu orçamento em PDF abaixo.\n"
                "Qualquer dúvida ou para aprovar, estamos à disposição!"
            )

        first_name = (q_data.get("cliente_nome") or "").strip().split(" ")[0] or "Cliente"
        veic_str = q_data.get("veiculo") or "Veículo"
        placa = q_data.get("placa") or "--"

        lines = [
            f"Olá, {first_name}! Segue seu *Orçamento Nº {int(quote_id):05d}* — *Odair AutoCenter*:",
            "",
            f"*Veículo:* {veic_str} | *Placa:* {placa}",
        ]

        pecas = [it for it in items if not it.get("is_servico")]
        servs = [it for it in items if it.get("is_servico")]
        tot_p = 0.0
        tot_s = 0.0

        if pecas:
            lines.append("")
            lines.append("*Peças / Produtos:*")
            for it in pecas:
                sub = float(it["quantidade"]) * float(it["preco_unitario"])
                tot_p += sub
                q = int(it["quantidade"]) if float(it["quantidade"]).is_integer() else it["quantidade"]
                lines.append(f"• {q}x {it['nome']} — R$ {sub:.2f}")

        if servs:
            lines.append("")
            lines.append("*Mão de Obra / Serviços:*")
            for it in servs:
                sub = float(it["quantidade"]) * float(it["preco_unitario"])
                tot_s += sub
                q = int(it["quantidade"]) if float(it["quantidade"]).is_integer() else it["quantidade"]
                lines.append(f"• {q}x {it['nome']} — R$ {sub:.2f}")

        tot_g = tot_p + tot_s if items else float(q_data.get("total") or 0.0)
        lines.extend([
            "",
            f"Peças: R$ {tot_p:.2f}",
            f"Mão de Obra: R$ {tot_s:.2f}",
            f"*TOTAL DO ORÇAMENTO: R$ {tot_g:.2f}*",
            "",
            "Segue seu orçamento em PDF abaixo.",
            "Qualquer dúvida ou para aprovar, estamos à disposição!",
        ])
        return "\n".join(lines)
    except Exception:
        logger.exception("Erro ao montar mensagem do Orçamento #%s", quote_id)
        return (
            f"Olá! Segue seu Orçamento Nº {int(quote_id):05d} — Odair AutoCenter.\n\n"
            "Segue seu orçamento em PDF abaixo."
        )


def generate_quote_pdf_for_whatsapp(quote_id: int) -> Optional[str]:
    """Gera o PDF do Orçamento em pasta temporária e copia para a área de transferência."""
    try:
        from . import pdf_service

        q_data, items = _load_quote_full(quote_id)
        if not q_data:
            return None

        placa_raw = str(q_data.get("placa") or "").strip().upper()
        placa_safe = re.sub(r"[^A-Z0-9-]", "", placa_raw)
        filename = f"Orcamento_{int(quote_id):05d}_{placa_safe}.pdf" if placa_safe else f"Orcamento_{int(quote_id):05d}.pdf"
        out_dir = os.path.join(tempfile.gettempdir(), "odair_erp_pdfs")
        os.makedirs(out_dir, exist_ok=True)
        _cleanup_old_temp_pdfs(out_dir, max_age_days=7)
        filepath = os.path.join(out_dir, filename)

        pdf_service.generate_quote_pdf(filepath, q_data, items)
        copy_file_to_clipboard(filepath)
        return filepath
    except Exception:
        logger.exception("Erro ao gerar/copiar PDF do Orçamento #%s para WhatsApp", quote_id)
        return None


def send_quote_whatsapp(
    quote_id: int,
    telefone: Optional[str] = None,
    copy_pdf: bool = True,
) -> Optional[str]:
    """Envia resumo + PDF do Orçamento pelo WhatsApp (puxa o telefone do cliente se não informado)."""
    if not telefone:
        q_data, _ = _load_quote_full(quote_id)
        telefone = (q_data or {}).get("cliente_telefone")
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    pdf_path = generate_quote_pdf_for_whatsapp(quote_id) if (copy_pdf and quote_id) else None
    msg = build_quote_message(quote_id)
    _tls.has_attachment = bool(pdf_path)
    try:
        _dispatch_whatsapp_message(phone_digits, msg)
    finally:
        _tls.has_attachment = False
    return pdf_path


def send_installment_due_date_whatsapp(
    telefone: str,
    customer_name: str,
    due_date: Union[datetime, date, str],
    amount: float,
    installment_str: str,
    installment_id: Optional[int] = None,
):
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    msg = build_installment_message(customer_name, due_date, amount, installment_str)
    _dispatch_whatsapp_message(phone_digits, msg)

    if installment_id is not None:
        from . import notification_service
        notification_service.mark_sent_by_ref(
            "receivable",
            installment_id,
            telefone=phone_digits,
            mensagem=msg,
            cliente_nome=customer_name,
        )


def build_vehicle_ready_message(
    customer_name: str,
    vehicle_model: str,
    vehicle_plate: str,
    os_id: int,
) -> str:
    first_name = (customer_name or "").strip().split(" ")[0] or "Cliente"
    modelo = (vehicle_model or "veículo").strip()
    placa = (vehicle_plate or "--").strip().upper()
    return (
        f"Olá, {first_name}! Seu {modelo} (placa {placa}) está pronto para retirada. "
        f"OS nº {int(os_id):05d}. Qualquer dúvida estamos à disposição!"
    )


def send_vehicle_ready_whatsapp(
    telefone: str,
    customer_name: str,
    vehicle_model: str,
    vehicle_plate: str,
    os_id: int,
):
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    msg = build_vehicle_ready_message(customer_name, vehicle_model, vehicle_plate, os_id)
    _dispatch_whatsapp_message(phone_digits, msg)

    from . import notification_service
    notification_service.mark_sent_by_ref(
        "os_ready",
        int(os_id),
        telefone=phone_digits,
        mensagem=msg,
        cliente_nome=customer_name,
    )


def send_maintenance_alert_whatsapp(
    telefone: str,
    customer_name: str,
    vehicle_plate: str,
    vehicle_model: str,
    alert_type: str = "revisão periódica",
):
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    msg = build_maintenance_message(customer_name, vehicle_plate, vehicle_model, alert_type)
    _dispatch_whatsapp_message(phone_digits, msg)

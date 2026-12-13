import logging
import os
import urllib.parse
import webbrowser
from datetime import date, datetime
from typing import Optional, Union

logger = logging.getLogger(__name__)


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
    msg = f"Olá! Segue sua Ordem de Serviço Nº {os_id:05d}.\n\n"
    msg += "O documento completo pode ser consultado em nossa oficina.\nQualquer dúvida, estamos à disposição."
    return msg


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


def _dispatch_whatsapp_message(phone_digits: str, msg: str):
    """Abre o WhatsApp desktop (protocolo whatsapp://) ou web (wa.me) com texto preenchido."""
    text = urllib.parse.quote(msg, safe="")
    try:
        os.startfile(f"whatsapp://send?phone={phone_digits}&text={text}")
    except Exception:
        logger.debug("Protocolo whatsapp:// indisponível, abrindo wa.me no navegador.")
        webbrowser.open(f"https://wa.me/{phone_digits}?text={text}")


def send_os_whatsapp(telefone: str, os_id: int):
    phone_digits = normalize_phone(telefone)
    if not phone_digits:
        raise ValueError("Telefone inválido")
    msg = build_os_message(os_id)
    _dispatch_whatsapp_message(phone_digits, msg)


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

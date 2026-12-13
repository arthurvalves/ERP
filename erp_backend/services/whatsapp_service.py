import urllib.parse
import webbrowser
import requests
from datetime import datetime
from ..config import WHATSAPP_GATEWAY_URL, GATEWAY_TOKEN

def _dispatch_whatsapp_message(phone_digits: str, msg: str):
    """
    Tenta enviar via API local (Node.js/Baileys).
    Se a API estiver offline (ConnectionError), recai para o método manual (webbrowser.open).
    """
    try:
        response = requests.post(
            f"{WHATSAPP_GATEWAY_URL.rstrip('/')}/send",
            json={"number": phone_digits, "text": msg},
            headers={"x-api-token": GATEWAY_TOKEN},
            timeout=3
        )
        if response.status_code == 200:
            print(f"WhatsApp sent successfully via API to {phone_digits}")
            return
        else:
            print(f"WhatsApp API responded with {response.status_code}. Falling back to browser.")
    except requests.exceptions.RequestException:
        print("WhatsApp API is offline. Falling back to browser.")
    
    # Fallback to browser
    encoded_msg = urllib.parse.quote(msg)
    url = f"https://api.whatsapp.com/send?phone={phone_digits}&text={encoded_msg}"
    webbrowser.open(url)

def send_os_whatsapp(telefone: str, os_id: int):
    phone_digits = "".join(filter(str.isdigit, telefone))
    if len(phone_digits) in [10, 11]:
        phone_digits = "55" + phone_digits
        
    msg = f"Olá! Segue sua Ordem de Serviço Nº {os_id:05d}.\n\n"
    msg += "O documento completo pode ser consultado em nossa oficina.\nQualquer dúvida, estamos à disposição."
    
    _dispatch_whatsapp_message(phone_digits, msg)

def send_installment_due_date_whatsapp(telefone: str, customer_name: str, due_date: datetime, amount: float, installment_str: str):
    phone_digits = "".join(filter(str.isdigit, telefone))
    if len(phone_digits) in [10, 11]:
        phone_digits = "55" + phone_digits

    first_name = customer_name.split(" ")[0]
    due_date_formatted = due_date.strftime("%d/%m/%Y")

    msg = f"Olá, {first_name}! Passando para lembrar sobre sua parcela ({installment_str}) no valor de R$ {amount:.2f}, com vencimento em {due_date_formatted}.\n\n"
    msg += "Agradecemos a sua preferência!"

    _dispatch_whatsapp_message(phone_digits, msg)

def send_maintenance_alert_whatsapp(telefone: str, customer_name: str, vehicle_plate: str, vehicle_model: str, alert_type: str = "revisão periódica"):
    phone_digits = "".join(filter(str.isdigit, telefone))
    if len(phone_digits) in [10, 11]:
        phone_digits = "55" + phone_digits

    first_name = customer_name.split(" ")[0]

    msg = f"Olá, {first_name}! Tudo bem?\n\n"
    msg += f"Notamos que o serviço de {alert_type} do seu {vehicle_model} (placa {vehicle_plate}) está vencendo.\n\n"
    msg += "Gostaria de agendar um horário conosco para garantir que seu veículo continue rodando com segurança? Estamos à disposição!"

    _dispatch_whatsapp_message(phone_digits, msg)

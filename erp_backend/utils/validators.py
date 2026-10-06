import re
import urllib.request
import json
from threading import Thread

# --- MÁSCARAS E FORMATAÇÃO ---

def format_cpf_cnpj(text: str) -> str:
    digits = re.sub(r'\D', '', text)
    if len(digits) <= 11:
        # CPF
        if len(digits) > 9:
            return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:11]}"
        elif len(digits) > 6:
            return f"{digits[:3]}.{digits[3:6]}.{digits[6:]}"
        elif len(digits) > 3:
            return f"{digits[:3]}.{digits[3:]}"
        return digits
    else:
        # CNPJ
        digits = digits[:14]
        if len(digits) > 12:
            return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
        elif len(digits) > 8:
            return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:]}"
        elif len(digits) > 5:
            return f"{digits[:2]}.{digits[2:5]}.{digits[5:]}"
        elif len(digits) > 2:
            return f"{digits[:2]}.{digits[2:]}"
        return digits

def format_phone(text: str) -> str:
    digits = re.sub(r'\D', '', text)[:11]
    if len(digits) > 10:
        return f"({digits[:2]}) {digits[2:7]}-{digits[7:]}"
    elif len(digits) > 6:
        return f"({digits[:2]}) {digits[2:6]}-{digits[6:]}"
    elif len(digits) > 2:
        return f"({digits[:2]}) {digits[2:]}"
    elif len(digits) > 0:
        return f"({digits}"
    return digits

def format_cep(text: str) -> str:
    digits = re.sub(r'\D', '', text)[:8]
    if len(digits) > 5:
        return f"{digits[:5]}-{digits[5:]}"
    return digits

def is_mercosul(plate: str) -> bool:
    plate = re.sub(r'[^A-Z0-9]', '', plate.upper())
    return bool(re.match(r'^[A-Z]{3}[0-9][A-Z][0-9]{2}$', plate))

def format_plate(text: str) -> str:
    cleaned = re.sub(r'[^A-Z0-9]', '', text.upper())[:7]
    if len(cleaned) == 7 and not is_mercosul(cleaned):
        return f"{cleaned[:3]}-{cleaned[3:]}"
    return cleaned


# --- INTEGRAÇÃO COM APIs GRATUITAS (BrasilAPI e ViaCEP) ---

def fetch_cep(cep: str, callback):
    """Busca o CEP usando ViaCEP rodando em background para não travar a tela."""
    digits = re.sub(r'\D', '', cep)
    if len(digits) != 8:
        callback(None, "CEP inválido")
        return

    def _run():
        try:
            url = f"https://viacep.com.br/ws/{digits}/json/"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                if "erro" in data:
                    callback(None, "CEP não encontrado")
                else:
                    callback(data, None)
        except Exception as e:
            callback(None, str(e))
            
    Thread(target=_run, daemon=True).start()

def fetch_cnpj(cnpj: str, callback):
    """Busca CNPJ usando BrasilAPI rodando em background."""
    digits = re.sub(r'\D', '', cnpj)
    if len(digits) != 14:
        callback(None, "CNPJ inválido (precisa ter 14 dígitos)")
        return

    def _run():
        try:
            url = f"https://brasilapi.com.br/api/cnpj/v1/{digits}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                callback(data, None)
        except Exception as e:
            callback(None, "Erro ao buscar CNPJ ou serviço indisponível")
            
    Thread(target=_run, daemon=True).start()

def fetch_fipe_brands(callback):
    """Busca as marcas de carros na BrasilAPI."""
    def _run():
        try:
            url = "https://brasilapi.com.br/api/fipe/marcas/v1/carros"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                brands = [item['nome'] for item in data]
                callback(sorted(brands), None)
        except Exception as e:
            callback(None, str(e))
    Thread(target=_run, daemon=True).start()

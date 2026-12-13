import os

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DB_PATH = os.environ.get("ERP_DB_PATH") or os.path.join(BASE_DIR, "erp.db")

STORE_CNPJ = "52487021000187"

COMPANY = {
    "nome": "ODAIR AUTOCENTER",
    "razao_social": "52.487.021 ODAIR JOSE DA SILVA",
    "cnpj": "52.487.021/0001-87",
    "cnpj_digits": STORE_CNPJ,
    "endereco": "RODOVIA AL-430 S/N.º",
    "cidade_cep": "NOVA FLEXEIRAS - 57995-000",
    "telefone": "(82) 99970-5526",
    "garantia_padrao_dias": 90,
}

DEFAULTS = {
    "DB_PATH": DB_PATH,
}

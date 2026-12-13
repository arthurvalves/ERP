import os
import sys
import sqlite3
import requests
import time
import random
from datetime import datetime, timedelta

# Adds project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from erp_backend.utils.db import get_connection
from erp_backend.services.maintenance_service import get_maintenance_alerts

WHATSAPP_API_URL = "http://localhost:3333/send"
DIAS_ANTECEDENCIA_PARCELA = int(os.environ.get("DIAS_ANTECEDENCIA_PARCELA", 3))

def send_whatsapp_message(telefone: str, msg: str) -> bool:
    """Envia a mensagem chamando o Gateway Node.js."""
    phone_digits = "".join(filter(str.isdigit, telefone))
    if len(phone_digits) in [10, 11]:
        phone_digits = "55" + phone_digits

    try:
        resp = requests.post(WHATSAPP_API_URL, json={"number": phone_digits, "text": msg}, timeout=10)
        return resp.status_code == 200
    except requests.exceptions.RequestException as e:
        print(f"Erro ao contatar API do WhatsApp: {e}")
        return False

def check_and_mark_sent(conn, ref_type: str, ref_id: int) -> bool:
    """Retorna True se JÁ FOI ENVIADO, False se não foi (e então insere na tabela)."""
    cur = conn.cursor()
    cur.execute("SELECT id FROM whatsapp_notifications WHERE reference_type = ? AND reference_id = ?", (ref_type, ref_id))
    if cur.fetchone():
        return True # Já enviado
    
    # Marca como enviado
    cur.execute("INSERT INTO whatsapp_notifications (reference_type, reference_id) VALUES (?, ?)", (ref_type, ref_id))
    conn.commit()
    return False

def process_receivables(conn):
    print("Verificando parcelas a receber...")
    cur = conn.cursor()
    target_date = (datetime.now() + timedelta(days=DIAS_ANTECEDENCIA_PARCELA)).strftime('%Y-%m-%d')
    
    cur.execute('''
        SELECT ar.id, ar.amount, ar.installment_number, ar.total_installments, ar.due_date, c.nome_razao_social, c.telefone
        FROM accounts_receivable ar
        JOIN customers c ON ar.customer_id = c.id
        WHERE ar.status = 'pending' AND ar.due_date <= ? AND COALESCE(ar.reminded, 0) = 0
    ''', (target_date,))
    
    for row in cur.fetchall():
        ar_id = row['id']
        amount = row['amount']
        installment_str = f"{row['installment_number']}/{row['total_installments']}"
        customer_name = row['nome_razao_social'].split(" ")[0]
        telefone = row['telefone']
        due_date_formatted = datetime.strptime(row['due_date'], '%Y-%m-%d').strftime('%d/%m/%Y')
        
        if not telefone: continue
        
        if not check_and_mark_sent(conn, 'receivable', ar_id):
            msg = f"Olá, {customer_name}! Passando para lembrar sobre sua parcela ({installment_str}) no valor de R$ {amount:.2f}, com vencimento em {due_date_formatted}.\n\nAgradecemos a sua preferência!"
            success = send_whatsapp_message(telefone, msg)
            if success:
                cur.execute("UPDATE accounts_receivable SET reminded = 1 WHERE id = ?", (ar_id,))
                conn.commit()
                print(f"Lembrete de parcela enviado para {customer_name} ({telefone}).")
                delay = random.uniform(15, 45)
                print(f"Pausa de {delay:.1f}s para evitar ban...")
                time.sleep(delay)
            else:
                # Reverte marcação se falhou
                cur.execute("DELETE FROM whatsapp_notifications WHERE reference_type = ? AND reference_id = ?", ('receivable', ar_id))
                conn.commit()

def process_maintenance(conn):
    print("Verificando alertas de manutenção...")
    alerts = get_maintenance_alerts()
    cur = conn.cursor()
    
    mensagens_enviadas_hoje = 0
    MAX_MANUTENCOES_POR_DIA = 15
    
    for alert in alerts:
        if mensagens_enviadas_hoje >= MAX_MANUTENCOES_POR_DIA:
            print("Limite de manutenções diárias atingido para proteção do número.")
            break
        vehicle_id = alert['vehicle_id']
        telefone = alert['customer_phone']
        customer_name = alert['customer_name'].split(" ")[0]
        vehicle_plate = alert['plate']
        vehicle_model = alert['model']
        alert_type = alert.get('alert_type', 'revisão periódica')
        
        # Só notifica se passou do limite (km_diff >= interval_km)
        km_diff = (alert['current_km'] or 0) - (alert['km_at_last_change'] or 0)
        if km_diff < alert['interval_km']:
            continue
            
        if not telefone: continue
        
        # Precisamos garantir que não mande de novo até a próxima troca. 
        # Podemos usar a "km_at_last_change" como identificador pra saber se é a mesma ocorrência de manutenção.
        # Assim: reference_id pode ser uma hash ou string, mas a tabela é INTEGER. 
        # Vamos mudar a lógica: salvar vehicle_id e verificar se a data da última notificação é muito recente, OU
        # simplesmente limpar os alertas de maintenance velhos toda vez que reprocessamos. 
        # Para ser prático: reference_id = vehicle_id, mas quando o cliente fizer o serviço, a km_at_last_change muda. 
        # Na verdade, reference_type = 'maintenance_' + str(km_at_last_change).
        # Oops, tabela whatsapp_notifications tem reference_type (TEXT).
        
        ref_type = f"maintenance_{alert['km_at_last_change']}"
        
        cur.execute("SELECT id FROM whatsapp_notifications WHERE reference_type = ? AND reference_id = ?", (ref_type, vehicle_id))
        if not cur.fetchone():
            msg = f"Olá, {customer_name}! Tudo bem?\n\nNotamos que o serviço de {alert_type} do seu {vehicle_model} (placa {vehicle_plate}) está vencendo.\n\nGostaria de agendar um horário conosco para garantir que seu veículo continue rodando com segurança? Estamos à disposição!"
            success = send_whatsapp_message(telefone, msg)
            if success:
                print(f"Alerta de manutenção enviado para {customer_name} ({telefone}).")
                cur.execute("INSERT INTO whatsapp_notifications (reference_type, reference_id) VALUES (?, ?)", (ref_type, vehicle_id))
                conn.commit()
                mensagens_enviadas_hoje += 1
                delay = random.uniform(15, 45)
                print(f"Pausa de {delay:.1f}s para evitar ban...")
                time.sleep(delay)

def run_scheduler():
    print(f"Iniciando Notification Scheduler ({datetime.now()})...")
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    try:
        process_receivables(conn)
        process_maintenance(conn)
    finally:
        conn.close()
    print("Processamento concluído.")

if __name__ == "__main__":
    run_scheduler()

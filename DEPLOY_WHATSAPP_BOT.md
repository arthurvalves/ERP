# Guia de Deploy - Bot de WhatsApp (Fase 4)

Este guia explica como colocar a automação de WhatsApp para rodar em produção, utilizando uma arquitetura em 2 processos (Node.js + Python) que rodam silenciosamente 24/7.

## 🏗️ Arquitetura
1. **WhatsApp Gateway (Node.js + Baileys):** Ouve requisições HTTP locais na porta `3333` e envia as mensagens usando o protocolo WebSocket do WhatsApp Web. É extremamente leve (não abre Chrome).
2. **Notification Scheduler (Python):** Roda automaticamente 1x por dia (via Crontab ou Systemd Timer). Ele lê o `erp.db`, descobre o que está vencendo (parcelas e manutenções) e chama o Gateway para enviar as mensagens.

## ⚠️ Avisos Importantes
- **Risco de Banimento:** O Baileys não é a Cloud API oficial da Meta. Use um **número exclusivo para o ERP** (ex: compre um chip novo só pra isso). Não use o número pessoal.
- **Segurança:** **NUNCA** libere a porta `3333` no Security Group da AWS/VPS. Essa porta deve existir apenas para uso interno (localhost), garantindo que ninguém na internet possa mandar mensagens pelo seu número.

---

## 🚀 Passo a Passo (Linux/EC2 Ubuntu)

### 1. Instalar as dependências do Node.js
Na pasta raiz do projeto, acesse a nova pasta `whatsapp_gateway` e instale as bibliotecas:
```bash
cd whatsapp_gateway
npm install
```
*(Se não tiver o `npm` na EC2, instale com `sudo apt install nodejs npm` ou use o NVM).*

### 2. Ligar o Gateway (Primeira vez) e Escanear o QR Code
Para o bot logar no seu WhatsApp, precisamos gerar um QR Code no terminal e escanear com o celular (aparelhos conectados).
```bash
node index.js
```
Um QR Code vai aparecer no terminal (arte em ASCII). Abra o WhatsApp no celular do bot e escaneie.
Assim que ele disser `Opened connection to WhatsApp!`, você pode cancelar o comando (`Ctrl+C`). O token foi salvo na pasta `auth_info_baileys/`.

### 3. Rodar o Gateway permanentemente (PM2)
O processo Node não pode morrer quando você fecha o terminal SSH. Use o `pm2`:
```bash
sudo npm install -g pm2
pm2 start index.js --name "whatsapp-gateway"
pm2 save
pm2 startup
```
Pronto, o Baileys agora roda 24/7 e ressuscita se o servidor reiniciar.

### 4. Configurar o Crontab para o Script Python
Agora precisamos que o Linux rode o `notification_scheduler.py` todos os dias às 08:00 da manhã.

Abra o crontab:
```bash
crontab -e
```

Adicione a linha no final (ajuste os caminhos para o da sua máquina real):
```text
0 8 * * * cd /caminho/para/erp && python3 erp_backend/scripts/notification_scheduler.py >> /tmp/whatsapp_scheduler.log 2>&1
```
Salve e feche.

---

## 💡 Como testar agora mesmo?
Você não precisa esperar até as 8h da manhã. 
Com o gateway rodando (`pm2 status`), você pode testar o agendador executando manualmente:

```bash
cd /caminho/para/erp
python3 erp_backend/scripts/notification_scheduler.py
```

Ele imprimirá:
```text
Iniciando Notification Scheduler (2026-09-03)...
Verificando parcelas a receber...
Lembrete de parcela enviado para Carlos (5511999999999).
Verificando alertas de manutenção...
Alerta de manutenção enviado para Maria (5511888888888).
Processamento concluído.
```

**E pronto! Seu CRM inteligente de WhatsApp está no ar trabalhando sozinho!**

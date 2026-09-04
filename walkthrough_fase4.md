# Evolução - Fase 4 Concluída (Robô de WhatsApp Automático)

A fundação do bot de WhatsApp foi construída. O ERP acaba de ganhar braços fora do desktop e agora pode mandar mensagens sozinho de uma VPS/EC2.

### 1. O Gateway Node.js (`whatsapp_gateway`) 🟢
Criei a pasta `whatsapp_gateway` no projeto com um servidor minúsculo em Express + Baileys.
- **O que ele faz:** Fica logado na sua sessão do WhatsApp (sem abrir Chrome nem pesar a máquina) e escuta requisições na porta `3333`.
- **Como usar:** Rodando `node index.js`, ele vai cuspir o QR Code no terminal. Escaneie pelo celular da oficina e pronto. O `pm2` mantém ele vivo.

### 2. O Cérebro Python (`notification_scheduler.py`) 🧠
Dentro da pasta `erp_backend/scripts/`, criei o robô que pensa.
- **O que ele faz:** Todo dia de manhã, acionado pelo cron do Linux, ele abre seu `erp.db` e varre duas coisas:
  1. Contas a Receber que vencem nos próximos X dias.
  2. Carros cuja quilometragem indicam que já passou da hora da manutenção.
- **Evitando Spam:** Criei a tabela `whatsapp_notifications` lá nas migrations. Quando o bot manda a mensagem para o "João", ele anota nessa tabela. No dia seguinte, ele vê que já mandou pro João e não manda de novo. O cara só recebe outra mensagem quando a parcela mudar, ou quando ele voltar na oficina pra zerar a KM da revisão.

### 3. Integração com a Oficina (Fallback Seguro) 🔄
- Atualizei o seu `whatsapp_service.py` atual.
- Agora, se você ou sua recepcionista clicarem manualmente nos botões do sistema de desktop, o Python tenta falar com a API local (`localhost:3333/send`). Se o bot estiver rodando, a mensagem voa na mesma hora (em background).
- **Se o servidor estiver desligado:** O Python percebe a queda (`ConnectionError`) e recai automaticamente para o comportamento antigo: ele abre o navegador com o WhatsApp Web e pede pra você clicar em enviar. 100% de estabilidade.

### 4. Guia de Instalação (Deploy) 📋
Eu deixei um passo a passo completo, mastigado, de como instalar esse gateway e o crontab do Linux lá na EC2 no arquivo [DEPLOY_WHATSAPP_BOT.md](file:///C:/Users/arthu/.gemini/antigravity/brain/d0108a8f-e6d8-4fd8-945f-0d797e3775bf/DEPLOY_WHATSAPP_BOT.md).

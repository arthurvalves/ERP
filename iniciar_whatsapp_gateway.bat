@echo off
REM Inicia o servidor do WhatsApp Gateway na porta 3333
cd /d "%~dp0whatsapp_gateway"
echo Iniciando WhatsApp Gateway...
node index.js
pause

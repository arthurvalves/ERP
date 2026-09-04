@echo off
REM Script para agendar o robô de notificações do WhatsApp no Windows Task Scheduler
REM Este comando criará uma tarefa diária às 08:00.

set ERP_PATH=C:\Users\arthu\Desktop\erp
set PYTHON_EXE=C:\Users\arthu\AppData\Local\Programs\Python\Python310\python.exe

schtasks /create /tn "ERP_WhatsApp_Scheduler" /tr "\"%PYTHON_EXE%\" \"%ERP_PATH%\erp_backend\scripts\notification_scheduler.py\"" /sc daily /st 08:00 /ru SYSTEM

echo.
echo Tarefa agendada com sucesso! O robô rodará todos os dias às 08:00 da manhã.
pause

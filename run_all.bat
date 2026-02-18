@echo off
:: 1. Запуск Ngrok
start "NGROK" cmd /c "ngrok http --domain=clarice-girderless-leopoldo.ngrok-free.dev 8000"

timeout /t 5

:: 3. Запуск сервера FastAPI
call venv\Scripts\activate
python main.py
pause
import asyncio
import sqlite3
import time
import requests
import uvicorn
from fastapi import FastAPI, Request, Response, BackgroundTasks
from telethon import TelegramClient, connection # Додали сюди
from tg_client import get_data_from_bot
from xml_handler import build_lot_response
from lxml import etree

app = FastAPI()

# Твої дані прямо тут
API_ID = 31897583
API_HASH = 'b1b4f12b2d8245fd677b3c4ac3326c31'
BOT_USERNAME = '@Akorb_bot'

# Налаштування для пробиття мережі
client = TelegramClient(
    'anon_session', 
    API_ID, 
    API_HASH,
    connection=connection.ConnectionTcpFull,
    use_ipv6=False
)

@app.on_event("startup")
async def startup_event():
    init_db()
    # Тепер він точно знайде API_ID
    await client.start()
# --- ІНІЦІАЛІЗАЦІЯ ---
def init_db():
    conn = sqlite3.connect('requests.db')
    cursor = conn.cursor()
    # Зберігаємо історію ІПН для перевірки 24 години [cite: 10]
    cursor.execute('''CREATE TABLE IF NOT EXISTS history (okpo TEXT, timestamp REAL)''')
    conn.commit()
    conn.close()

@app.on_event("startup")
async def startup_event():
    init_db()
    # Стартуємо Telegram клієнт при запуску сервера
    await client.start()

def is_duplicate_24h(okpo):
    conn = sqlite3.connect('requests.db')
    cursor = conn.cursor()
    day_ago = time.time() - 86400
    # Шукаємо тільки ті, що були за останні 24 години
    cursor.execute("SELECT 1 FROM history WHERE okpo=? AND timestamp > ?", (okpo, day_ago))
    res = cursor.fetchone()
    conn.close()
    return True if res else False

def save_request_success(okpo):
    conn = sqlite3.connect('requests.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history VALUES (?, ?)", (okpo, time.time()))
    conn.commit()
    conn.close()

# --- ДОСТАВКА ТА RETRY (Важливо!) [cite: 92-93] ---
async def retry_delivery_job(okpo, xml_payload):
    # Тут буде реальний URL системи LOT
    url = "https://webhook.site/191fb783-7a2b-4dd3-a008-ed56eea4ad7c" 
    
    # Спроба №0: Одразу [cite: 94]
    try:
        r = requests.post(url, data=xml_payload.encode('utf-8'), 
                          headers={'Content-Type': 'application/xml'}, timeout=15)
        if r.status_code == 200 and "ok" in r.text.lower():
            return 
    except Exception:
        pass

    # Спроби №1, 2, 3 з інтервалом 3 хв [cite: 93]
    for attempt in range(1, 4):
        await asyncio.sleep(180) # 3 хвилини
        try:
            r = requests.post(url, data=xml_payload.encode('utf-8'), 
                              headers={'Content-Type': 'application/xml'}, timeout=15)
            if r.status_code == 200 and "ok" in r.text.lower():
                return
        except Exception:
            continue

# --- ЕНДПОІНТИ ---
# --- ЕНДПОІНТ SEARCH ---
@app.post("/search")
async def search_client(request: Request, background_tasks: BackgroundTasks):
    try:
        body = await request.body()
        root = etree.fromstring(body)
        okpo = root.find('OKPO').text 
        
        # 1. Перевірка на дублікат (тільки останні 24 год)
        if is_duplicate_24h(okpo):
            return Response(content='<RESP><rsp_status>error</rsp_status><err_code>1</err_code></RESP>', 
                            media_type="application/xml")

        # 2. Тільки якщо НЕ дублікат, запускаємо фонову задачу
        # Ми НЕ записуємо в базу зараз, запишемо коли бот відповість
        background_tasks.add_task(full_process_job, okpo)

        # 3. Миттєвий статус OK
        return Response(content='<RESP><rsp_status>ok</rsp_status></RESP>', 
                        media_type="application/xml")
    except Exception as e:
        return Response(content=f"<RESP><rsp_status>error</rsp_status><msg>System error</msg></RESP>", 
                        media_type="application/xml")

# --- НОВА ФОНОВА ЗАДАЧА ---
async def full_process_job(okpo):
    # А) Отримуємо дані
    bot_data = await get_data_from_bot(okpo, client, BOT_USERNAME)
    
    print(f"DEBUG: Отримано від бота для {okpo}: {bot_data}")

    if bot_data and "ERROR" not in str(bot_data):
        # Б) Формуємо XML
        final_xml = build_lot_response(bot_data, okpo)
        
        # В) Записуємо в базу ТІЛЬКИ ПІСЛЯ успіху
        save_request_success(okpo)
        
        # Г) Відправляємо в LOT (або на Webhook.site для тесту)
        await retry_delivery_job(okpo, final_xml)
# Тільки для тестів! Видалити перед деплоєм.
@app.post("/lot_callback")
async def lot_mock(request: Request):
    return Response(content="<RESP><rsp_status>ok</rsp_status></RESP>")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
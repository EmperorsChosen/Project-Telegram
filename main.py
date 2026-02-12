import asyncio
import sqlite3
import time
import requests
import uvicorn
from fastapi import FastAPI, Request, Response, BackgroundTasks
from tg_client import get_data_from_bot, client # Імпортуємо і клієнт
from xml_handler import build_lot_response
from lxml import etree

app = FastAPI()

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

def check_duplicate_24h(okpo):
    conn = sqlite3.connect('requests.db')
    cursor = conn.cursor()
    day_ago = time.time() - 86400
    cursor.execute("SELECT 1 FROM history WHERE okpo=? AND timestamp > ?", (okpo, day_ago))
    res = cursor.fetchone()
    if not res:
        cursor.execute("INSERT INTO history VALUES (?, ?)", (okpo, time.time()))
        conn.commit()
    conn.close()
    return True if res else False

# --- ДОСТАВКА ТА RETRY (Важливо!) [cite: 92-93] ---
async def retry_delivery_job(okpo, xml_payload):
    # Тут буде реальний URL системи LOT
    url = "http://127.0.0.1:8000/lot_callback" 
    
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
@app.post("/search")
async def search_client(request: Request, background_tasks: BackgroundTasks):
    try:
        body = await request.body()
        root = etree.fromstring(body)
        okpo = root.find('OKPO').text # [cite: 6]
        
        # 1. Перевірка на дублікат (err_code = 1) [cite: 10]
        if check_duplicate_24h(okpo):
            return Response(content='<RESP><rsp_status>error</rsp_status><err_code>1</err_code></RESP>', 
                            media_type="application/xml")

        # 2. Запит до бота (таймаут до 1 хв вже в tg_client) [cite: 94]
        bot_data = await get_data_from_bot(okpo)
        
        if not bot_data or "ERROR" in str(bot_data):
            # Помилка доступності бота (err_code = 2) [cite: 11]
            return Response(content='<RESP><rsp_status>error</rsp_status><err_code>2</err_code></RESP>', 
                            media_type="application/xml")

        # 3. Формування XML відповіді [cite: 55-83]
        final_xml = build_lot_response(bot_data, okpo)

        # 4. Фонова доставка результату [cite: 92-93]
        background_tasks.add_task(retry_delivery_job, okpo, final_xml)

        # 5. Миттєвий статус OK для LOT [cite: 14, 86]
        return Response(content='<RESP><rsp_status>ok</rsp_status></RESP>', 
                        media_type="application/xml")

    except Exception as e:
        return Response(content=f"<RESP><rsp_status>error</rsp_status><msg>System error</msg></RESP>", 
                        media_type="application/xml")

# Тільки для тестів! Видалити перед деплоєм.
@app.post("/lot_callback")
async def lot_mock(request: Request):
    return Response(content="<RESP><rsp_status>ok</rsp_status></RESP>")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
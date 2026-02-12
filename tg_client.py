import asyncio
from telethon import TelegramClient, events
import os

# Твої дані з my.telegram.org
API_ID = 31897583  # Заміни на свій
API_HASH = 'b1b4f12b2d8245fd677b3c4ac3326c31'
BOT_USERNAME = '@Akorb_bot' 

client = TelegramClient('anon_session', API_ID, API_HASH)

async def get_data_from_bot(okpo_code):
    await client.start()
    # Використовуємо простіший метод замість conversation для стабільності на Windows
    await client.send_message(BOT_USERNAME, str(okpo_code))
    
    # Чекаємо 5 секунд, щоб бот встиг відповісти
    await asyncio.sleep(5)
    
    # Беремо останнє повідомлення від бота
    history = await client.get_messages(BOT_USERNAME, limit=1)
    if history:
        msg = history[0]
        # Перевіряємо, чи є в повідомленні фото [cite: 40]
        has_photo = True if msg.photo else False
        return {"text": msg.text, "has_photo": has_photo}
    return None
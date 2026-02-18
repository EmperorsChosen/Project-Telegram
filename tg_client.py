import asyncio
from telethon import TelegramClient

async def get_data_from_bot(okpo_code, client, BOT_USERNAME):
    if not client.is_connected():
        await client.connect()
    
    # 1. Запам'ятовуємо ID останнього повідомлення ПЕРЕД відправкою
    last_msg = await client.get_messages(BOT_USERNAME, limit=1)
    last_id = last_msg[0].id if last_msg else 0

    # 2. Відправляємо запит
    await client.send_message(BOT_USERNAME, str(okpo_code))
    
    # 3. Чекаємо до 60 секунд, поки з'явиться НОВЕ повідомлення (не наш запит)
    for _ in range(60): 
        await asyncio.sleep(1)
        new_msgs = await client.get_messages(BOT_USERNAME, limit=1)
        if new_msgs and new_msgs[0].id > last_id and not new_msgs[0].out:
            # Якщо повідомлення нове і воно ВХІДНЕ (не наше)
            msg = new_msgs[0]
            return {"text": msg.text, "has_photo": True if msg.photo else False}
    
    return None # Якщо за 15 сек нічого не прийшло
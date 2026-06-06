import logging
import sqlite3
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from fastapi import FastAPI
import uvicorn

# --- НАСТРОЙКИ (УЖЕ ЗАПОЛНЕНЫ) ---
API_TOKEN = '8969637414:AAFWP3IYFZnrahzt5ShQVnjnHwWzoLYoSDU'
ADMIN_ID = 8431654755

bot = Bot(token=API_TOKEN)
dp = Dispatcher()
logging.basicConfig(level=logging.INFO)

# --- ВЕБ-СЕРВЕР ДЛЯ ОБМАНА ХОСТИНГА (ЧТОБЫ РАБОТАЛ 24/7 БЕСПЛАТНО) ---
app = FastAPI()

@app.get("/")
def read_root():
    return {"status": "Бот активен и работает 24/7"}

# --- РАБОТА С БАЗОЙ ДАННЫХ ---
def init_db():
    conn = sqlite3.connect("messages.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS msg_links (
            admin_msg_id INTEGER PRIMARY KEY,
            user_id INTEGER,
            user_msg_id INTEGER
        )
    """)
    conn.commit()
    conn.close()

def save_link(admin_msg_id, user_id, user_msg_id):
    conn = sqlite3.connect("messages.db")
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO msg_links VALUES (?, ?, ?)", (admin_msg_id, user_id, user_msg_id))
    conn.commit()
    conn.close()

def get_user_by_admin_msg(admin_msg_id):
    conn = sqlite3.connect("messages.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, user_msg_id FROM msg_links WHERE admin_msg_id = ?", (admin_msg_id,))
    result = cursor.fetchone()
    conn.close()
    return result

# --- ХЕНДЛЕРЫ БОТА ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer("Привет! Напиши своё сообщение, и администратор тебе ответит.")

# Обработка сообщений от пользователей (не админа)
@dp.message(F.chat.id != ADMIN_ID)
async def forward_to_admin(message: types.Message):
    username = f"@{message.from_user.username}" if message.from_user.username else "Нет юзернейма"
    info_text = f"<b>От:</b> {message.from_user.full_name} ({username})\n\n"
    
    try:
        if message.text:
            admin_msg = await bot.send_message(
                chat_id=ADMIN_ID, 
                text=f"{info_text}{message.text}", 
                parse_mode="HTML"
            )
            save_link(admin_msg.message_id, message.chat.id, message.message_id)
            await message.answer("Сообщение отправлено администратору.")
        else:
            await message.answer("Пока я умею передавать только текстовые сообщения!")
            
    except Exception as e:
        logging.error(f"Ошибка при пересылке админу: {e}")

# Обработка ответов админа (свайп сообщения)
@dp.message(F.chat.id == ADMIN_ID, F.reply_to_message)
async def reply_to_user(message: types.Message):
    link = get_user_by_admin_msg(message.reply_to_message.message_id)
    
    if link:
        user_id, user_msg_id = link
        try:
            await bot.send_message(
                chat_id=user_id, 
                text=message.text, 
                reply_to_message_id=user_msg_id
            )
            await message.answer("Ответ отправлен!")
        except Exception as e:
            await message.answer(f"Не удалось отправить: {e}")
    else:
        await message.answer("Не нашёл этого сообщения в базе данных.")

# --- ОДНОВРЕМЕННЫЙ ЗАПУСК БОТА И СЕРВЕРА ---
async def run_bot():
    init_db()
    await dp.start_polling(bot)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(run_bot())

if __name__ == "__main__":
    # Команда для локального тестирования на твоем ПК
    uvicorn.run(app, host="0.0.0.0", port=8000)
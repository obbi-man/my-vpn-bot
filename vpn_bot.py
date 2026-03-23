import asyncio
import json
import os
import platform
import sys
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BotCommand
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# === НАСТРОЙКИ ===
BOT_TOKEN = '8421969052:AAERFC3Foq2g15JE6lAP5Gez9n58cteOysA'
ADMIN_IDS = [5035997253, 706168019] 
DB_FILE = 'vpn_data.json'

class VpnStates(StatesGroup):
    waiting_for_key = State()

# Стандартные данные
DEFAULT_DATA = {
    "configs": {
        "tariff_1": "vless://ССЫЛКА_ДЛЯ_ТАРИФА_1",
        "tariff_2": "vless://ССЫЛКА_ДЛЯ_ТАРИФА_2"
    },
    "access_keys": {
        "test1": "tariff_1"
    },
    "users": [] # Список ID пользователей для рассылки
}

# --- ФУНКЦИИ БАЗЫ ДАННЫХ ---
def load_data():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if "users" not in data: data["users"] = [] # Защита от старых версий файла
                return data
        except: return DEFAULT_DATA
    return DEFAULT_DATA

def save_data(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

current_data = load_data()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- ЛОГИКА ПОЛЬЗОВАТЕЛЯ ---
@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext):
    await state.clear()
    
    # Регистрация пользователя в базе для рассылки
    if message.from_user.id not in current_data["users"]:
        current_data["users"].append(message.from_user.id)
        save_data(current_data)
        
    await message.answer(
        "👋 Привет!, это горизонт впн, только для своих. Выберите вариант в меню или введите команду:\n\n"
        "1️⃣ /no_max — У меня нет Макса\n"
        "2️⃣ /have_max — У меня есть Макс"
    )

@dp.message(Command("no_max"))
async def cmd_no_max(message: Message, state: FSMContext):
    await state.update_data(chosen_tariff="tariff_1")
    await state.set_state(VpnStates.waiting_for_key)
    await message.answer("🔑 Выбрано: **У меня нет Макса**.\nВведите ваш ключ доступа:")

@dp.message(Command("have_max"))
async def cmd_have_max(message: Message, state: FSMContext):
    await state.update_data(chosen_tariff="tariff_2")
    await state.set_state(VpnStates.waiting_for_key)
    await message.answer("🔑 Выбрано: **У меня есть Макс**.\nВведите ваш ключ доступа:")

@dp.message(VpnStates.waiting_for_key)
async def check_key_handler(message: Message, state: FSMContext):
    if message.text and message.text.startswith('/'): return 
    user_input = message.text.strip()
    user_data = await state.get_data()
    expected_tariff = user_data.get('chosen_tariff')
    keys_map = current_data["access_keys"]
    
    if user_input in keys_map and keys_map[user_input] == expected_tariff:
        config_url = current_data["configs"][expected_tariff]
        await message.answer(f"✅ Доступ разрешен!\n\n`{config_url}`", parse_mode="Markdown")
        await state.clear()
    else:
        await message.answer("❌ Ключ не подходит. Пожалуйста, обратитесь к @Obbiman")

# --- БЛОК АДМИНОВ ---

@dp.message(Command("news"), F.from_user.id.in_(ADMIN_IDS))
async def news_broadcast(message: Message):
    """Рассылка новостей: /news [текст]"""
    # Отрезаем саму команду /news из текста
    broadcast_text = message.text.replace("/news", "").strip()
    
    if not broadcast_text:
        return await message.answer("⚠️ Введите текст новости после команды. Пример:\n`/news Завтра техработы`", parse_mode="Markdown")

    count = 0
    users = current_data.get("users", [])
    
    await message.answer(f"📢 Начинаю рассылку для {len(users)} пользователей...")

    for user_id in users:
        try:
            await bot.send_message(user_id, f"🔔 **НОВОСТИ**\n\n{broadcast_text}", parse_mode="Markdown")
            count += 1
            await asyncio.sleep(0.05) # Небольшая пауза, чтобы Telegram не забанил за спам
        except Exception:
            pass # Если пользователь заблокировал бота, просто пропускаем

    await message.answer(f"✅ Рассылка завершена! Сообщение получили {count} чел.")

@dp.message(Command("addkey"), F.from_user.id.in_(ADMIN_IDS))
async def add_key_handler(message: Message):
    try:
        parts = message.text.split()
        new_key, t_num = parts[1], parts[2]
        current_data["access_keys"][new_key] = f'tariff_{t_num}'
        save_data(current_data)
        await message.answer(f"✅ Ключ `{new_key}` добавлен для Т{t_num}!")
    except: await message.answer("⚠️ `/addkey [ключ] [1 или 2]`")

@dp.message(Command("set"), F.from_user.id.in_(ADMIN_IDS))
async def set_config_handler(message: Message):
    try:
        parts = message.text.split(maxsplit=2)
        t_num, new_url = parts[1], parts[2]
        current_data["configs"][f"tariff_{t_num}"] = new_url
        save_data(current_data)
        await message.answer(f"✅ Конфиг {t_num} обновлен!")
    except: await message.answer("⚠️ `/set [1 или 2] [ссылка]`")

@dp.message(Command("keys"), F.from_user.id.in_(ADMIN_IDS))
async def list_keys_handler(message: Message):
    text = "📜 **Список ключей:**\n"
    for k, v in current_data["access_keys"].items():
        text += f"• `{k}` — Т{v[-1]}\n"
    await message.answer(text, parse_mode="Markdown")

# --- ЗАПУСК ---
async def main():
    await bot.set_my_commands([
        BotCommand(command='/start', description='Запустить'),
        BotCommand(command='/no_max', description='Нет Макса (Т1)'),
        BotCommand(command='/have_max', description='Есть Макс (Т2)')
    ])
    
    bot_info = await bot.get_me()
    print("\n" + "="*50)
    print(f"🤖 БОТ: @{bot_info.username} ВКЛЮЧЕН")
    print(f"📂 БАЗА: {os.path.abspath(DB_FILE)}")
    print(f"👥 ПОЛЬЗОВАТЕЛЕЙ В БАЗЕ: {len(current_data['users'])}")
    print("="*50 + "\n")

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[!] Бот выключен.")

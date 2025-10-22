import os
from typing import Dict, Optional

import telebot
from telebot import types
from dotenv import load_dotenv

from database import Database


# Load .env
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
if not TELEGRAM_TOKEN:
    raise RuntimeError("TELEGRAM_TOKEN must be set")

bot = telebot.TeleBot(TELEGRAM_TOKEN, parse_mode="HTML")
db = Database()


# In-memory state per user for add flow
user_state: Dict[int, Dict[str, str]] = {}


def build_type_keyboard() -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    buttons = [
        types.InlineKeyboardButton("Книга", callback_data="type:book"),
        types.InlineKeyboardButton("Фильм", callback_data="type:movie"),
        types.InlineKeyboardButton("Сериал", callback_data="type:series"),
        types.InlineKeyboardButton("Подкаст", callback_data="type:podcast"),
    ]
    kb.add(*buttons)
    return kb


@bot.message_handler(commands=["start"])  # /start
def handle_start(message: telebot.types.Message) -> None:
    text = (
        "Привет! Это бот рекомендаций.\n"
        "Выберите тип контента, чтобы добавить рекомендацию, или используйте команды:\n"
        "- /list — последние 5 рекомендаций\n"
        "- /random — случайная рекомендация"
    )
    bot.send_message(message.chat.id, text, reply_markup=build_type_keyboard())


@bot.message_handler(commands=["list"])  # /list
def handle_list(message: telebot.types.Message) -> None:
    telegram_user_id = str(message.from_user.id)
    items = db.list_user_recommendations(telegram_user_id, limit=5)
    if not items:
        bot.reply_to(message, "У вас пока нет рекомендаций. Нажмите кнопку, чтобы добавить.")
        return
    lines = []
    for it in items:
        lines.append(f"• <b>{it['title']}</b> — {it['type']}\n{it['description']}")
    bot.reply_to(message, "\n\n".join(lines))


@bot.message_handler(commands=["random"])  # /random
def handle_random(message: telebot.types.Message) -> None:
    it = db.get_random_recommendation()
    if not it:
        bot.reply_to(message, "Пока нет рекомендаций. Добавьте первую!")
        return
    bot.reply_to(
        message,
        f"Случайная рекомендация:\n<b>{it['title']}</b> — {it['type']}\n{it['description']}",
    )


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("type:"))
def handle_type_select(call: telebot.types.CallbackQuery) -> None:
    media_type = call.data.split(":", 1)[1]
    user_state[call.from_user.id] = {"stage": "awaiting_title", "type": media_type}
    bot.answer_callback_query(call.id)
    bot.send_message(call.message.chat.id, "Введите название:")


@bot.message_handler(func=lambda m: _is_waiting_title(m.from_user.id))
def handle_title(message: telebot.types.Message) -> None:
    st = user_state.get(message.from_user.id)
    if not st:
        return
    st["title"] = message.text.strip()
    st["stage"] = "awaiting_description"
    bot.reply_to(message, "Введите короткое описание:")


@bot.message_handler(func=lambda m: _is_waiting_description(m.from_user.id))
def handle_description(message: telebot.types.Message) -> None:
    st = user_state.get(message.from_user.id)
    if not st:
        return
    title = st.get("title", "").strip()
    description = message.text.strip()
    media_type = st.get("type", "")

    if not title or not description or media_type not in {"book", "movie", "series", "podcast"}:
        bot.reply_to(message, "Данные некорректны, попробуйте снова через /start.")
        user_state.pop(message.from_user.id, None)
        return

    db.add_recommendation(
        user_id=str(message.from_user.id),
        media_type=media_type,
        title=title,
        description=description,
    )
    bot.reply_to(message, "Готово! Рекомендация сохранена. Используйте /list или добавьте ещё.")
    user_state.pop(message.from_user.id, None)


def _is_waiting_title(user_id: int) -> bool:
    st = user_state.get(user_id)
    return bool(st and st.get("stage") == "awaiting_title")


def _is_waiting_description(user_id: int) -> bool:
    st = user_state.get(user_id)
    return bool(st and st.get("stage") == "awaiting_description")


if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling(skip_pending=True, allowed_updates=["message", "callback_query"])  # non-stop



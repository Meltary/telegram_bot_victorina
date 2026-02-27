import os
import asyncio
import logging
import json
import random
from contextlib import suppress
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters import CommandStart

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Переменная окружения BOT_TOKEN не задана. Установите её перед запуском.")

router = Router()

# Загрузка вопросов из внешнего файла
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUESTIONS_PATH = os.path.join(BASE_DIR, "questions.json")

def load_questions(path: str):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, list) or not data:
        raise ValueError("Файл вопросов должен содержать непустой список")
    # Быстрая валидация
    for i, q in enumerate(data):
        if not all(k in q for k in ("q", "options", "answer")):
            raise ValueError(f"Неверный формат вопроса #{i}")
        if not isinstance(q["options"], list) or len(q["options"]) < 2:
            raise ValueError(f"Вопрос #{i} должен содержать минимум 2 варианта")
        if not (0 <= q["answer"] < len(q["options"])):
            raise ValueError(f"Некорректный индекс правильного ответа в вопросе #{i}")
    return data

questions = load_questions(QUESTIONS_PATH)

# Состояние пользователей в памяти: {user_id: {"i": idx, "score": n}}
state = {}

def build_keyboard(q_id: int) -> InlineKeyboardBuilder:
    kb = InlineKeyboardBuilder()
    opts = questions[q_id]["options"]
    for i, text in enumerate(opts):
        kb.button(text=text, callback_data=f"ans:{q_id}:{i}")
    kb.adjust(1)
    return kb

async def send_question(message_or_cb, user_id: int):
    i = state[user_id]["i"]
    q_id = state[user_id]["quiz"][i]
    q = questions[q_id]
    kb = build_keyboard(q_id).as_markup()
    img = q.get("image")

    # Всегда отправляем новое сообщение (не редактируем старое)
    if isinstance(message_or_cb, Message):
        if img:
            await message_or_cb.answer_photo(photo=img, caption=q["q"], reply_markup=kb)
        else:
            await message_or_cb.answer(q["q"], reply_markup=kb)
    else:
        if img:
            await message_or_cb.message.answer_photo(photo=img, caption=q["q"], reply_markup=kb)
        else:
            await message_or_cb.message.answer(q["q"], reply_markup=kb)

@router.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    quiz_size = min(5, len(questions))
    state[user_id] = {"i": 0, "score": 0, "quiz": random.sample(range(len(questions)), k=quiz_size), "processing": False}
    await message.answer(f"Привет! Викторина по настольным играм. Вопросов: {quiz_size}.")
    await send_question(message, user_id)

@router.callback_query(F.data.startswith("ans:"))
async def on_answer(cb: CallbackQuery):
    # мгновенный ACK для каждого клика
    with suppress(Exception):
        await cb.answer(cache_time=0)

    user_id = cb.from_user.id
    if user_id not in state:
        await cb.message.answer("Сессия не найдена, отправьте /start")
        return

    # защита от двойных нажатий/гонок
    if state[user_id].get("processing"):
        with suppress(Exception):
            await cb.answer("Подождите...", show_alert=False)
        return
    state[user_id]["processing"] = True

    try:
        parts = cb.data.split(":")
        q_id = int(parts[1])
        choice = int(parts[2])

        # Текущий ожидаемый вопрос для пользователя
        i = state[user_id]["i"]
        expected_q = state[user_id]["quiz"][i]

        # Защита от несинхронных ответов
        if q_id != expected_q:
            await cb.answer("Вопрос уже неактуален", show_alert=False)
            return

        correct = questions[q_id]["answer"]
        if choice == correct:
            state[user_id]["score"] += 1
            feedback = "Верно! ✅"
        else:
            right_text = questions[q_id]["options"][correct]
            feedback = f"Неверно. Правильный ответ: {right_text}"

        # Показать явный фидбек сообщением
        fb_msg = await cb.message.answer(feedback)

        # Скрываем/чистим прошлое сообщение с вопросом
        with suppress(Exception):
            await cb.message.delete()
        with suppress(Exception):
            await cb.message.edit_reply_markup(reply_markup=None)

        # Удалим фидбек через 2 секунды (не критично, если не получится)
        async def _cleanup_feedback():
            await asyncio.sleep(2)
            with suppress(Exception):
                await fb_msg.delete()
        asyncio.create_task(_cleanup_feedback())

        # Следующий вопрос или итог
        state[user_id]["i"] += 1
        if state[user_id]["i"] < len(state[user_id]["quiz"]):
            await send_question(cb, user_id)
        else:
            score = state[user_id]["score"]
            total = len(state[user_id]["quiz"])
            kb = InlineKeyboardBuilder()
            kb.button(text="Сыграть ещё раз", callback_data="again")
            kb.adjust(1)
            await cb.message.answer(f"Готово! Ваш результат: {score}/{total}", reply_markup=kb.as_markup())
            del state[user_id]
    finally:
        if user_id in state:
            state[user_id]["processing"] = False

@router.callback_query(F.data == "again")
async def on_again(cb: CallbackQuery):
    await cmd_start(cb.message)

# Отладочный обработчик — логируем все текстовые апдейты
@router.message(F.text)
async def echo_log(message: Message):
    logging.info(f"Update from {message.from_user.id}: {message.text}")

async def main():
    logging.info("Бот запускается (long polling)...")
    bot = Bot(TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    logging.info("Начинаю получать апдейты...")
    await dp.start_polling(
        bot,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=True
    )

if __name__ == "__main__":
    asyncio.run(main())
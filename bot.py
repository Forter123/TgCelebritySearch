import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

import db
from ai_client import run_with_web_search
from export import build_excel, format_summary, parse_candidates_json
from prompts import build_prompt_1, build_prompt_2

load_dotenv()
logging.basicConfig(level=logging.INFO)

bot = Bot(token=os.environ["TELEGRAM_BOT_TOKEN"])
dp = Dispatcher(storage=MemoryStorage())

# chat_id -> {"geo": str, "vertical": str}  (context of the last search, used by feedback)
last_context: dict[int, dict] = {}

BTN_SEARCH = "🔍 Поиск селеб"
BTN_FEEDBACK = "📝 Feedback"
BTN_HELP = "❓ Помощь"
BTN_SKIP = "Пропустить"
BTN_CANCEL = "❌ Отмена"
BTN_BACK = "⬅️ Назад"

DEFAULT_VERTICAL = "крипта"

MAIN_MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=BTN_SEARCH), KeyboardButton(text=BTN_FEEDBACK)],
        [KeyboardButton(text=BTN_HELP)],
    ],
    resize_keyboard=True,
)

HELP_TEXT = (
    "<b>Как пользоваться ботом</b>\n\n"
    "🔍 <b>Поиск селеб</b>\n"
    "Запускает подбор кандидатов под связку. Бот по шагам спросит:\n"
    "1. GEO (например: Poland или Польша — можно на русском, бот сам поймёт). Если нужен "
    "конкретный языковой регион страны — добавь языковой суффикс, например CHfr "
    "(франкоязычная Швейцария), CHde, CHit; или BEfr / BEnl (франко- и нидерландоязычная "
    "Бельгия) — иначе бот возьмёт всю страну целиком.\n"
    "2. Референс — уже зашедшую селебрити, похожих на которую искать (можно пропустить)\n"
    "3. Сколько кандидатов найти — кнопкой (3/5/10) или своим числом\n\n"
    "Вертикаль сейчас по умолчанию — крипта, отдельно не спрашивается.\n\n"
    "После этого бот прогонит анализ GEO и подбор кандидатов через AI с поиском в интернете, "
    "пришлёт краткую сводку (ТОП-5, классификация, вывод) и Excel-файл со всеми деталями по "
    "каждому кандидату.\n\n"
    "⚠️ Важно: сверка с уже протестированными селебами по Кайтену бот пока не делает "
    "автоматически — сверяйте вручную из готового списка после поиска.\n\n"
    "📝 <b>Feedback</b>\n"
    "Оставить заметку по результату теста конкретной селебрити: имя → «Зашла» / «Не зашла». "
    "Привязывается к GEO/вертикали последнего поиска в этом чате. Это просто заметка — на "
    "подбор и дедуп не влияет.\n\n"
    "⬅️ Кнопки «Назад» и «Отмена» есть на каждом шаге — можно вернуться к предыдущему шагу "
    "или выйти в главное меню в любой момент."
)

CANCEL_MENU = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_CANCEL)]],
    resize_keyboard=True,
)

NAV_MENU = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BTN_BACK), KeyboardButton(text=BTN_CANCEL)]],
    resize_keyboard=True,
)

SKIP_KB = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=BTN_SKIP, callback_data="skip")]])

COUNT_KB = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="3", callback_data="count:3"),
            InlineKeyboardButton(text="5", callback_data="count:5"),
            InlineKeyboardButton(text="10", callback_data="count:10"),
        ],
        [InlineKeyboardButton(text="✏️ Своё число", callback_data="count:custom")],
    ]
)

FEEDBACK_RESULT_KB = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Зашла", callback_data="fb:зашла"),
            InlineKeyboardButton(text="❌ Не зашла", callback_data="fb:не зашла"),
        ]
    ]
)


class SearchFlow(StatesGroup):
    geo = State()
    reference = State()
    count = State()


class FeedbackFlow(StatesGroup):
    name = State()
    result = State()


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я ищу селеб под связку.\n\n"
        "Жми «🔍 Поиск селеб», чтобы начать, или «❓ Помощь» — там подробная инструкция.",
        reply_markup=MAIN_MENU,
    )


@dp.message(Command("help"))
@dp.message(F.text == BTN_HELP)
async def cmd_help(message: Message):
    await message.answer(HELP_TEXT, parse_mode="HTML", reply_markup=MAIN_MENU)


@dp.message(F.text == BTN_CANCEL)
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Отменено.", reply_markup=MAIN_MENU)


@dp.message(Command("search"))
@dp.message(F.text == BTN_SEARCH)
async def cmd_search(message: Message, state: FSMContext):
    await ask_geo(message, state)


async def ask_geo(message: Message, state: FSMContext):
    await state.set_state(SearchFlow.geo)
    await message.answer(
        "Укажи GEO (например: Poland или Польша — можно на русском).\n"
        "Для языкового региона добавь суффикс: CHfr/CHde/CHit (Швейцария), BEfr/BEnl (Бельгия):",
        reply_markup=NAV_MENU,
    )


@dp.message(SearchFlow.geo, F.text == BTN_BACK)
async def back_from_geo(message: Message, state: FSMContext):
    await cmd_cancel(message, state)


@dp.message(SearchFlow.geo)
async def process_geo(message: Message, state: FSMContext):
    await state.update_data(geo=message.text.strip(), vertical=DEFAULT_VERTICAL)
    await ask_reference(message, state)


async def ask_reference(message: Message, state: FSMContext):
    await state.set_state(SearchFlow.reference)
    await message.answer(
        "Есть референс — уже зашедшая селебрити, похожих на которую искать? "
        "Напиши имя или нажми «Пропустить».",
        reply_markup=SKIP_KB,
    )


@dp.callback_query(SearchFlow.reference, F.data == "skip")
async def process_reference_skip(callback, state: FSMContext):
    await state.update_data(reference=None)
    await callback.message.delete()
    await ask_count(callback.message, state)
    await callback.answer()


@dp.message(SearchFlow.reference, F.text == BTN_BACK)
async def back_from_reference(message: Message, state: FSMContext):
    await ask_geo(message, state)


@dp.message(SearchFlow.reference)
async def process_reference(message: Message, state: FSMContext):
    await state.update_data(reference=message.text.strip())
    await ask_count(message, state)


async def ask_count(message: Message, state: FSMContext):
    await state.set_state(SearchFlow.count)
    sent = await message.answer(
        "Сколько кандидатов найти? Выбери или напиши число.",
        reply_markup=COUNT_KB,
    )
    await state.update_data(count_prompt_id=sent.message_id)


@dp.callback_query(SearchFlow.count, F.data == "count:custom")
async def process_count_custom(callback, state: FSMContext):
    await callback.message.delete()
    sent = await callback.message.answer("Напиши число кандидатов (например: 7):")
    await state.update_data(count_prompt_id=sent.message_id)
    await callback.answer()


@dp.callback_query(SearchFlow.count, F.data.startswith("count:"))
async def process_count_button(callback, state: FSMContext):
    count = int(callback.data.split(":", 1)[1])
    await callback.answer()
    await callback.message.delete()
    await run_search(callback.message, state, count=count)


@dp.message(SearchFlow.count, F.text == BTN_BACK)
async def back_from_count(message: Message, state: FSMContext):
    await ask_reference(message, state)


@dp.message(SearchFlow.count)
async def process_count_text(message: Message, state: FSMContext):
    try:
        count = int(message.text.strip())
        if count <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Введи целое число больше 0, например 5.")
        return
    data = await state.get_data()
    prompt_id = data.get("count_prompt_id")
    if prompt_id:
        try:
            await bot.delete_message(message.chat.id, prompt_id)
        except Exception:
            pass
    await run_search(message, state, count=count)


async def run_search(message: Message, state: FSMContext, count: int):
    data = await state.get_data()
    geo = data["geo"]
    vertical = data["vertical"]
    reference = data.get("reference")
    exclusions = data.get("exclusions", [])
    chat_id = message.chat.id
    last_context[chat_id] = {"geo": geo, "vertical": vertical}
    await state.clear()

    await message.answer("Шаг 1/2: анализирую GEO...")
    prompt_1 = build_prompt_1(geo, vertical)
    try:
        geo_context = await run_with_web_search(prompt_1)
    except Exception as e:
        await message.answer(
            f"⚠️ Ошибка при обращении к AI на шаге анализа GEO: {e}\n\nПопробуй ещё раз чуть позже.",
            reply_markup=MAIN_MENU,
        )
        return
    await message.answer(f"<b>Анализ GEO готово:</b>\n\n{geo_context[:3500]}", parse_mode="HTML")

    await message.answer("Шаг 2/2: подбираю кандидатов...")
    prompt_2 = build_prompt_2(geo, vertical, geo_context, reference, exclusions, count)
    try:
        raw = await run_with_web_search(prompt_2)
    except Exception as e:
        await message.answer(
            f"⚠️ Ошибка при обращении к AI на шаге подбора кандидатов: {e}\n\nПопробуй ещё раз чуть позже.",
            reply_markup=MAIN_MENU,
        )
        return

    try:
        data = parse_candidates_json(raw)
    except Exception as e:
        await message.answer(f"Не удалось распарсить ответ модели как JSON: {e}\n\nСырой ответ:\n{raw[:3500]}")
        return

    await message.answer(format_summary(data), parse_mode="HTML")

    excel_buf = build_excel(data)
    await message.answer_document(
        BufferedInputFile(excel_buf.read(), filename=f"celebs_{geo}_{vertical}.xlsx"),
        caption="Полная таблица кандидатов",
        reply_markup=MAIN_MENU,
    )


@dp.message(Command("feedback"))
@dp.message(F.text == BTN_FEEDBACK)
async def cmd_feedback(message: Message, state: FSMContext):
    chat_id = message.chat.id
    if chat_id not in last_context:
        await message.answer("Сначала выполни поиск хотя бы раз в этом чате — нужен контекст GEO/вертикали.")
        return
    await ask_feedback_name(message, state)


async def ask_feedback_name(message: Message, state: FSMContext):
    await state.set_state(FeedbackFlow.name)
    await message.answer("Имя селебрити, по которому фидбек:", reply_markup=NAV_MENU)


@dp.message(FeedbackFlow.name, F.text == BTN_BACK)
async def back_from_feedback_name(message: Message, state: FSMContext):
    await cmd_cancel(message, state)


@dp.message(FeedbackFlow.name)
async def process_feedback_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(FeedbackFlow.result)
    await message.answer("Результат теста:", reply_markup=FEEDBACK_RESULT_KB)


@dp.message(FeedbackFlow.result, F.text == BTN_BACK)
async def back_from_feedback_result(message: Message, state: FSMContext):
    await ask_feedback_name(message, state)


@dp.callback_query(FeedbackFlow.result, F.data.startswith("fb:"))
async def process_feedback_result(callback, state: FSMContext):
    result = callback.data.split(":", 1)[1]
    data = await state.get_data()
    name = data["name"]
    chat_id = callback.message.chat.id
    ctx = last_context[chat_id]
    await state.clear()
    db.add_feedback(chat_id, name, ctx["geo"], ctx["vertical"], result)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"Записал: {name} — {result} ({ctx['geo']}/{ctx['vertical']}).",
        reply_markup=MAIN_MENU,
    )
    await callback.answer()


async def main():
    db.init_db()
    await bot.set_my_commands(
        [
            BotCommand(command="search", description="Начать поиск селеб"),
            BotCommand(command="feedback", description="Оставить фидбек по тесту"),
            BotCommand(command="help", description="Инструкция по использованию"),
        ]
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import hashlib
import json
import logging
import os
import random
import ssl
from html import escape
from pathlib import Path

import aiohttp
import certifi
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web
from deep_translator import GoogleTranslator
from dotenv import load_dotenv

load_dotenv()


def require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Переменная окружения {name} не задана")
    return value


BOT_TOKEN = require_env("BOT_TOKEN")
TMDB_KEY = require_env("TMDB_KEY")

TMDB = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w500"
DEFAULT_LANG = "uz"


DATA_DIR = Path(os.getenv("DATA_DIR") or Path(__file__).parent)
DATA_DIR.mkdir(parents=True, exist_ok=True)
USERS_FILE = DATA_DIR / "users.json"


BASE_URL = (os.getenv("WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")
WEBHOOK_PATH = "/webhook"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET") or hashlib.sha256(BOT_TOKEN.encode()).hexdigest()
PORT = int(os.getenv("PORT", "10000"))

TMDB_ORDER = {
    "uz": ("en-US", "ru-RU"),
    "ru": ("ru-RU", "en-US"),
    "en": ("en-US", "ru-RU"),
}

GENRES_UZ = {
    28: "Jangari", 12: "Sarguzasht", 16: "Multfilm", 35: "Komediya",
    80: "Jinoyat", 99: "Hujjatli", 18: "Drama", 10751: "Oilaviy",
    14: "Fentezi", 36: "Tarixiy", 27: "Qo'rqinchli", 10402: "Musiqiy",
    9648: "Detektiv", 10749: "Melodrama", 878: "Ilmiy fantastika",
    10770: "Teleko'rsatuv filmi", 53: "Triller", 10752: "Harbiy", 37: "Vestern",
}

T = {
    "uz": {
        "welcome": "🍿 <b>Kino va filmlar ma'lumotlari boti</b>ga xush kelibsiz!\n\n"
                   "Film nomini yozing — men reyting, janr, aktyorlar, tavsif va treylerni topib beraman.\n\n"
                   "Buyruqlar:\n/top — eng yaxshi filmlar\n/popular — hozir mashhur filmlar\n"
                   "/random — tasodifiy film\n/til — tilni o'zgartirish\n/help — yordam",
        "help": "Film nomini yozing (masalan: <i>Inception</i> yoki <i>Начало</i>).\n"
                "Natijalardan birini tanlang — to'liq ma'lumot chiqadi.",
        "top": "🏆 <b>Eng yaxshi filmlar:</b>",
        "popular": "🔥 <b>Hozir mashhur:</b>",
        "error": "Xatolik, keyinroq urinib ko'ring.",
        "nothing": "😕 Hech narsa topilmadi. Boshqa nom bilan urinib ko'ring.",
        "results": "🔎 «{q}» bo'yicha natijalar:",
        "not_found": "Film topilmadi 😕",
        "rating": "Reyting", "votes": "ovoz", "genre": "Janr",
        "runtime": "Davomiyligi", "min": "daqiqa", "director": "Rejissyor",
        "cast": "Aktyorlar", "no_desc": "Tavsif mavjud emas.",
        "trailer": "▶️ Treyler", "similar_btn": "🔎 O'xshash filmlar",
        "similar": "🎞 <b>O'xshash filmlar:</b>", "similar_none": "O'xshash filmlar topilmadi.",
        "choose_lang": "Tilni tanlang:", "lang_set": "✅ Til o'zgartirildi: O'zbekcha",
    },
    "ru": {
        "welcome": "🍿 Добро пожаловать в <b>бот с информацией о кино и фильмах</b>!\n\n"
                   "Напишите название фильма — я найду рейтинг, жанр, актёров, описание и трейлер.\n\n"
                   "Команды:\n/top — лучшие фильмы\n/popular — сейчас популярные\n"
                   "/random — случайный фильм\n/til — сменить язык\n/help — помощь",
        "help": "Напишите название фильма (например: <i>Inception</i> или <i>Начало</i>).\n"
                "Выберите один из результатов — появится полная информация.",
        "top": "🏆 <b>Лучшие фильмы:</b>",
        "popular": "🔥 <b>Сейчас популярны:</b>",
        "error": "Ошибка, попробуйте позже.",
        "nothing": "😕 Ничего не найдено. Попробуйте другое название.",
        "results": "🔎 Результаты по запросу «{q}»:",
        "not_found": "Фильм не найден 😕",
        "rating": "Рейтинг", "votes": "голосов", "genre": "Жанр",
        "runtime": "Длительность", "min": "мин", "director": "Режиссёр",
        "cast": "Актёры", "no_desc": "Описание отсутствует.",
        "trailer": "▶️ Трейлер", "similar_btn": "🔎 Похожие фильмы",
        "similar": "🎞 <b>Похожие фильмы:</b>", "similar_none": "Похожие фильмы не найдены.",
        "choose_lang": "Выберите язык:", "lang_set": "✅ Язык изменён: Русский",
    },
    "en": {
        "welcome": "🍿 Welcome to the <b>movie information bot</b>!\n\n"
                   "Send a movie title — I'll find its rating, genre, cast, plot and trailer.\n\n"
                   "Commands:\n/top — best movies\n/popular — trending now\n"
                   "/random — random movie\n/til — change language\n/help — help",
        "help": "Send a movie title (for example: <i>Inception</i> or <i>Начало</i>).\n"
                "Pick one of the results to see full details.",
        "top": "🏆 <b>Top rated movies:</b>",
        "popular": "🔥 <b>Popular right now:</b>",
        "error": "Something went wrong, please try again later.",
        "nothing": "😕 Nothing found. Try a different title.",
        "results": "🔎 Results for «{q}»:",
        "not_found": "Movie not found 😕",
        "rating": "Rating", "votes": "votes", "genre": "Genre",
        "runtime": "Runtime", "min": "min", "director": "Director",
        "cast": "Cast", "no_desc": "No description available.",
        "trailer": "▶️ Trailer", "similar_btn": "🔎 Similar movies",
        "similar": "🎞 <b>Similar movies:</b>", "similar_none": "No similar movies found.",
        "choose_lang": "Choose a language:", "lang_set": "✅ Language changed: English",
    },
}

dp = Dispatcher()
session: aiohttp.ClientSession | None = None
_tr_cache: dict[tuple[str, str], str] = {}
_users: dict[str, str] = {}


def load_users():
    global _users
    try:
        _users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        _users = {}


def save_users():
    try:
        USERS_FILE.write_text(json.dumps(_users), encoding="utf-8")
    except Exception:
        logging.exception("could not save users.json")


def get_lang(user_id: int) -> str:
    lang = _users.get(str(user_id), DEFAULT_LANG)
    return lang if lang in T else DEFAULT_LANG


def _translate_sync(text: str, lang: str) -> str:
    return GoogleTranslator(source="auto", target=lang).translate(text[:4500])


async def translate(text: str, lang: str) -> str:
    if not text:
        return text
    key = (lang, text)
    if key in _tr_cache:
        return _tr_cache[key]
    try:
        out = await asyncio.to_thread(_translate_sync, text, lang)
    except Exception:
        logging.exception("translate failed")
        return text
    _tr_cache[key] = out or text
    return _tr_cache[key]


async def tmdb(path: str, **params) -> dict:
    headers = {}
    if TMDB_KEY.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {TMDB_KEY}"
    else:
        params["api_key"] = TMDB_KEY
    try:
        async with session.get(f"{TMDB}{path}", params=params, headers=headers) as r:
            if r.status != 200:
                logging.error("TMDB %s -> HTTP %s: %s", path, r.status, (await r.text())[:300])
                return {}
            return await r.json()
    except Exception:
        logging.exception("TMDB request failed")
        return {}


async def get_movie(movie_id: int, lang: str) -> dict:
    data = {}
    src = TMDB_ORDER[lang][0]
    for tl_ in TMDB_ORDER[lang]:
        data = await tmdb(
            f"/movie/{movie_id}",
            language=tl_,
            append_to_response="videos,credits",
            include_video_language="en,ru,null",
        )
        src = tl_
        if data.get("overview"):
            break
    if data.get("overview") and src[:2] != lang:
        data["overview"] = await translate(data["overview"], lang)
    return data


def list_kb(movies: list[dict]):
    kb = InlineKeyboardBuilder()
    for m in movies[:10]:
        year = (m.get("release_date") or "")[:4]
        title = m.get("title") or m.get("original_title") or "?"
        kb.button(text=f"🎬 {title} ({year})" if year else f"🎬 {title}",
                  callback_data=f"m:{m['id']}")
    kb.adjust(1)
    return kb.as_markup()


def format_movie(m: dict, lang: str) -> str:
    t = T[lang]
    title = escape(m.get("title") or "?")
    orig = m.get("original_title")
    year = (m.get("release_date") or "")[:4]
    if lang == "uz":
        genres = ", ".join(GENRES_UZ.get(g["id"], g["name"]) for g in m.get("genres", []))
    else:
        genres = ", ".join(g["name"] for g in m.get("genres", []))
    genres = genres or "—"
    runtime = m.get("runtime")
    rating = m.get("vote_average") or 0
    cast = ", ".join(c["name"] for c in m.get("credits", {}).get("cast", [])[:5]) or "—"
    director = next((c["name"] for c in m.get("credits", {}).get("crew", [])
                     if c.get("job") == "Director"), "—")
    overview = m.get("overview") or t["no_desc"]
    if len(overview) > 450:
        overview = overview[:450].rsplit(" ", 1)[0] + "…"

    lines = [f"🎬 <b>{title}</b>" + (f" ({year})" if year else "")]
    if orig and orig != m.get("title"):
        lines.append(f"<i>{escape(orig)}</i>")
    lines += [
        "",
        f"⭐ {t['rating']}: <b>{rating:.1f}</b>/10 ({m.get('vote_count', 0)} {t['votes']})",
        f"🎭 {t['genre']}: {escape(genres)}",
        f"⏱ {t['runtime']}: {runtime} {t['min']}" if runtime else f"⏱ {t['runtime']}: —",
        f"🎥 {t['director']}: {escape(director)}",
        f"👥 {t['cast']}: {escape(cast)}",
        "",
        f"📝 {escape(overview)}",
    ]
    return "\n".join(lines)


def trailer_url(m: dict) -> str | None:
    for v in m.get("videos", {}).get("results", []):
        if v.get("site") == "YouTube" and v.get("type") == "Trailer":
            return f"https://www.youtube.com/watch?v={v['key']}"
    return None


async def send_movie(message: Message, movie_id: int, lang: str):
    t = T[lang]
    m = await get_movie(movie_id, lang)
    if not m:
        await message.answer(t["not_found"])
        return
    kb = InlineKeyboardBuilder()
    url = trailer_url(m)
    if url:
        kb.button(text=t["trailer"], url=url)
    kb.button(text=t["similar_btn"], callback_data=f"s:{movie_id}")
    kb.adjust(1)

    text = format_movie(m, lang)
    if m.get("poster_path"):
        await message.answer_photo(IMG + m["poster_path"], caption=text,
                                   reply_markup=kb.as_markup())
    else:
        await message.answer(text, reply_markup=kb.as_markup())


def lang_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🇺🇿 O'zbekcha", callback_data="l:uz")
    kb.button(text="🇷🇺 Русский", callback_data="l:ru")
    kb.button(text="🇬🇧 English", callback_data="l:en")
    kb.adjust(1)
    return kb.as_markup()


def tl(lang: str) -> str:
    return TMDB_ORDER[lang][0]


@dp.message(CommandStart())
async def start(message: Message):
    uid = str(message.from_user.id)
    if uid not in _users:
        await message.answer("Tilni tanlang / Выберите язык / Choose a language:",
                             reply_markup=lang_kb())
        return
    await message.answer(T[get_lang(message.from_user.id)]["welcome"])


@dp.message(Command("til", "lang", "language"))
async def choose_lang(message: Message):
    await message.answer(T[get_lang(message.from_user.id)]["choose_lang"],
                         reply_markup=lang_kb())


@dp.callback_query(F.data.startswith("l:"))
async def set_lang(call: CallbackQuery):
    lang = call.data[2:]
    if lang not in T:
        await call.answer()
        return
    _users[str(call.from_user.id)] = lang
    save_users()
    await call.answer()
    await call.message.edit_text(T[lang]["lang_set"])
    await call.message.answer(T[lang]["welcome"])


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(T[get_lang(message.from_user.id)]["help"])


@dp.message(Command("top"))
async def top(message: Message):
    lang = get_lang(message.from_user.id)
    data = await tmdb("/movie/top_rated", language=tl(lang), page=1)
    results = data.get("results", [])
    if not results:
        await message.answer(T[lang]["error"])
        return
    await message.answer(T[lang]["top"], reply_markup=list_kb(results))


@dp.message(Command("popular"))
async def popular(message: Message):
    lang = get_lang(message.from_user.id)
    data = await tmdb("/movie/popular", language=tl(lang), page=1)
    results = data.get("results", [])
    if not results:
        await message.answer(T[lang]["error"])
        return
    await message.answer(T[lang]["popular"], reply_markup=list_kb(results))


@dp.message(Command("random"))
async def random_movie(message: Message):
    lang = get_lang(message.from_user.id)
    data = await tmdb("/movie/top_rated", language=tl(lang), page=random.randint(1, 20))
    results = data.get("results", [])
    if not results:
        await message.answer(T[lang]["error"])
        return
    await send_movie(message, random.choice(results)["id"], lang)


@dp.message(F.text & ~F.text.startswith("/"))
async def search(message: Message):
    lang = get_lang(message.from_user.id)
    q = message.text.strip()
    data = {}
    for code in TMDB_ORDER[lang]:
        data = await tmdb("/search/movie", query=q, language=code, include_adult="false")
        if data.get("results"):
            break
    results = data.get("results", [])
    if not results:
        await message.answer(T[lang]["nothing"])
        return
    await message.answer(T[lang]["results"].format(q=escape(q)), reply_markup=list_kb(results))


@dp.callback_query(F.data.startswith("m:"))
async def movie_cb(call: CallbackQuery):
    await call.answer()
    await send_movie(call.message, int(call.data[2:]), get_lang(call.from_user.id))


@dp.callback_query(F.data.startswith("s:"))
async def similar_cb(call: CallbackQuery):
    await call.answer()
    lang = get_lang(call.from_user.id)
    data = await tmdb(f"/movie/{call.data[2:]}/similar", language=tl(lang))
    results = data.get("results", [])
    if not results:
        await call.message.answer(T[lang]["similar_none"])
        return
    await call.message.answer(T[lang]["similar"], reply_markup=list_kb(results))


async def health(_request: web.Request) -> web.Response:
    return web.Response(text="ok")


async def run_polling(bot: Bot):

    await bot.delete_webhook(drop_pending_updates=False)
    logging.info("Запуск в режиме polling")
    await dp.start_polling(bot)


async def run_webhook(bot: Bot):
    from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

    async def on_startup(bot: Bot):
        await bot.set_webhook(
            f"{BASE_URL}{WEBHOOK_PATH}",
            secret_token=WEBHOOK_SECRET,
            drop_pending_updates=False,
        )

    dp.startup.register(on_startup)

    app = web.Application()
    app.router.add_get("/", health)
    SimpleRequestHandler(dp, bot, secret_token=WEBHOOK_SECRET).register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)

    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    logging.info("Запуск в режиме webhook: %s%s (порт %s)", BASE_URL, WEBHOOK_PATH, PORT)
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main():
    global session
    logging.basicConfig(level=logging.INFO)
    load_users()
    if os.getenv("INSECURE_SSL") == "1":
        ssl_ctx = False
    else:
        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_ctx))
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        if BASE_URL:
            await run_webhook(bot)
        else:
            await run_polling(bot)
    finally:
        await session.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
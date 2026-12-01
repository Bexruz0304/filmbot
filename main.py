import json
import logging
import os
import random
import threading
import time
from html import escape
from pathlib import Path

import requests
import telebot
from deep_translator import GoogleTranslator
from flask import Flask
from telebot import types

TOKEN = os.environ.get("8541680939:AAEFThv395jeLJUn9DhQSLui4WCqF-TD-94", "8541680939:AAEFThv395jeLJUn9DhQSLui4WCqF-TD-94").strip()
TMDB_KEY = os.environ.get("169f70d45d9ada25f5a3f2904c47a42d", "169f70d45d9ada25f5a3f2904c47a42d").strip()
if not TOKEN or not TMDB_KEY:
    raise SystemExit("BOT_TOKEN va TMDB_KEY o'zgaruvchilari o'rnatilmagan")

TMDB = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p/w500"
DEFAULT_LANG = "uz"

DATA_DIR = Path(os.environ.get("DATA_DIR") or Path(__file__).parent)
DATA_DIR.mkdir(parents=True, exist_ok=True)
USERS_FILE = DATA_DIR / "users.json"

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

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")
http = requests.Session()
_tr_cache = {}
_users = {}
_users_lock = threading.Lock()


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
        logging.exception("users.json saqlanmadi")


def get_lang(user_id):
    lang = _users.get(str(user_id), DEFAULT_LANG)
    return lang if lang in T else DEFAULT_LANG


def translate(text, lang):
    if not text:
        return text
    key = (lang, text)
    if key in _tr_cache:
        return _tr_cache[key]
    try:
        out = GoogleTranslator(source="auto", target=lang).translate(text[:4500])
    except Exception:
        logging.exception("tarjima xatosi")
        return text
    _tr_cache[key] = out or text
    return _tr_cache[key]


def tmdb(path, **params):
    headers = {}
    if TMDB_KEY.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {TMDB_KEY}"
    else:
        params["api_key"] = TMDB_KEY
    try:
        r = http.get(f"{TMDB}{path}", params=params, headers=headers, timeout=15)
        if r.status_code != 200:
            logging.error("TMDB %s -> HTTP %s: %s", path, r.status_code, r.text[:300])
            return {}
        return r.json()
    except Exception:
        logging.exception("TMDB so'rovi xatosi")
        return {}


def tl(lang):
    return TMDB_ORDER[lang][0]


def get_movie(movie_id, lang):
    data = {}
    src = TMDB_ORDER[lang][0]
    for code in TMDB_ORDER[lang]:
        data = tmdb(
            f"/movie/{movie_id}",
            language=code,
            append_to_response="videos,credits",
            include_video_language="en,ru,null",
        )
        src = code
        if data.get("overview"):
            break
    if data.get("overview") and src[:2] != lang:
        data["overview"] = translate(data["overview"], lang)
    return data


def list_kb(movies):
    kb = types.InlineKeyboardMarkup()
    for m in movies[:10]:
        year = (m.get("release_date") or "")[:4]
        title = m.get("title") or m.get("original_title") or "?"
        text = f"🎬 {title} ({year})" if year else f"🎬 {title}"
        kb.add(types.InlineKeyboardButton(text, callback_data=f"m:{m['id']}"))
    return kb


def lang_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🇺🇿 O'zbekcha", callback_data="l:uz"))
    kb.add(types.InlineKeyboardButton("🇷🇺 Русский", callback_data="l:ru"))
    kb.add(types.InlineKeyboardButton("🇬🇧 English", callback_data="l:en"))
    return kb


def format_movie(m, lang):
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


def trailer_url(m):
    for v in m.get("videos", {}).get("results", []):
        if v.get("site") == "YouTube" and v.get("type") == "Trailer":
            return f"https://www.youtube.com/watch?v={v['key']}"
    return None


def send_movie(chat_id, movie_id, lang):
    t = T[lang]
    m = get_movie(movie_id, lang)
    if not m:
        bot.send_message(chat_id, t["not_found"])
        return
    kb = types.InlineKeyboardMarkup()
    url = trailer_url(m)
    if url:
        kb.add(types.InlineKeyboardButton(t["trailer"], url=url))
    kb.add(types.InlineKeyboardButton(t["similar_btn"], callback_data=f"s:{movie_id}"))

    text = format_movie(m, lang)
    if m.get("poster_path"):
        try:
            bot.send_photo(chat_id, IMG + m["poster_path"], caption=text, reply_markup=kb)
            return
        except Exception:
            logging.exception("poster yuborilmadi")
    bot.send_message(chat_id, text, reply_markup=kb)


@bot.message_handler(commands=["start"])
def start(message):
    uid = str(message.from_user.id)
    if uid not in _users:
        bot.send_message(message.chat.id, "Tilni tanlang / Выберите язык / Choose a language:",
                         reply_markup=lang_kb())
        return
    bot.send_message(message.chat.id, T[get_lang(message.from_user.id)]["welcome"])


@bot.message_handler(commands=["til", "lang", "language"])
def choose_lang(message):
    bot.send_message(message.chat.id, T[get_lang(message.from_user.id)]["choose_lang"],
                     reply_markup=lang_kb())


@bot.message_handler(commands=["help"])
def help_cmd(message):
    bot.send_message(message.chat.id, T[get_lang(message.from_user.id)]["help"])


@bot.message_handler(commands=["top"])
def top(message):
    lang = get_lang(message.from_user.id)
    results = tmdb("/movie/top_rated", language=tl(lang), page=1).get("results", [])
    if not results:
        bot.send_message(message.chat.id, T[lang]["error"])
        return
    bot.send_message(message.chat.id, T[lang]["top"], reply_markup=list_kb(results))


@bot.message_handler(commands=["popular"])
def popular(message):
    lang = get_lang(message.from_user.id)
    results = tmdb("/movie/popular", language=tl(lang), page=1).get("results", [])
    if not results:
        bot.send_message(message.chat.id, T[lang]["error"])
        return
    bot.send_message(message.chat.id, T[lang]["popular"], reply_markup=list_kb(results))


@bot.message_handler(commands=["random"])
def random_movie(message):
    lang = get_lang(message.from_user.id)
    results = tmdb("/movie/top_rated", language=tl(lang), page=random.randint(1, 20)).get("results", [])
    if not results:
        bot.send_message(message.chat.id, T[lang]["error"])
        return
    send_movie(message.chat.id, random.choice(results)["id"], lang)


@bot.message_handler(func=lambda m: bool(m.text) and not m.text.startswith("/"), content_types=["text"])
def search(message):
    lang = get_lang(message.from_user.id)
    q = message.text.strip()
    results = []
    for code in TMDB_ORDER[lang]:
        results = tmdb("/search/movie", query=q, language=code, include_adult="false").get("results", [])
        if results:
            break
    if not results:
        bot.send_message(message.chat.id, T[lang]["nothing"])
        return
    bot.send_message(message.chat.id, T[lang]["results"].format(q=escape(q)),
                     reply_markup=list_kb(results))


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("l:"))
def set_lang(call):
    lang = call.data[2:]
    if lang not in T:
        bot.answer_callback_query(call.id)
        return
    with _users_lock:
        _users[str(call.from_user.id)] = lang
        save_users()
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text(T[lang]["lang_set"], call.message.chat.id, call.message.message_id)
    except Exception:
        logging.exception("xabar tahrirlanmadi")
    bot.send_message(call.message.chat.id, T[lang]["welcome"])


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("m:"))
def movie_cb(call):
    bot.answer_callback_query(call.id)
    send_movie(call.message.chat.id, int(call.data[2:]), get_lang(call.from_user.id))


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("s:"))
def similar_cb(call):
    bot.answer_callback_query(call.id)
    lang = get_lang(call.from_user.id)
    results = tmdb(f"/movie/{call.data[2:]}/similar", language=tl(lang)).get("results", [])
    if not results:
        bot.send_message(call.message.chat.id, T[lang]["similar_none"])
        return
    bot.send_message(call.message.chat.id, T[lang]["similar"], reply_markup=list_kb(results))


app = Flask(__name__)


@app.route("/")
def health():
    return "Bot ishlayapti", 200


def run_bot():
    bot.remove_webhook()
    while True:
        try:
            bot.infinity_polling(timeout=30, long_polling_timeout=30)
        except Exception as e:
            print("Polling xatosi:", e, flush=True)
            time.sleep(5)



load_users()


if __name__ == "__main__":
    from waitress import serve

    # Запускаем Telegram-бота в отдельном потоке
    bot_thread = threading.Thread(
        target=run_bot,
        daemon=True
    )
    bot_thread.start()

    print("Telegram bot started!", flush=True)

    # Запускаем Flask / Waitress
    serve(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )

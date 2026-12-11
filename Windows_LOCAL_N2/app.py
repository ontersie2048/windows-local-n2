from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import json, os, sqlite3, urllib.parse, urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash

DB = Path(os.getenv("DATABASE_PATH", "./data/department.db"))
TIMETABLES = json.loads((Path(__file__).resolve().parent / "data" / "timetables.json").read_text(encoding="utf-8"))
NEWS_BODIES = json.loads((Path(__file__).resolve().parent / "data" / "news_bodies.json").read_text(encoding="utf-8"))
hashing = PasswordHash.recommended()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "5644641627")

def notify_telegram(title: str, fields: dict):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        raise HTTPException(503, "Telegram не настроен. Перезапустите сайт и укажите токен бота.")
    text = title + "\n" + "\n".join(f"{key}: {value}" for key, value in fields.items())
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": TELEGRAM_CHAT_ID, "text": text}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not result.get("ok"):
            raise HTTPException(502, "Telegram не принял сообщение. Проверьте токен и Chat ID.")
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(502, "Не удалось отправить заявку в Telegram. Проверьте интернет и настройки бота.") from error

NEWS = [
    ("DDoS и восстановление сайта и почты университета", "Горе-мститель хотел помочь студентам и оставил их без рабочей среды на два месяца. Загадочный телеграм-канал Ballsy Kittens, ссылаясь на просьбы студентов, решил атаковать систему университета, парализовав утилиты. Сейчас сайт, почта и Moodle восстановлены — проверяйте работу и проходите тесты!", "События", "2026-11-12"),
    ("В БГТУ «ВОЕНМЕХ» завершилась программа повышения квалификации по аддитивным технологиям", "С 19 по 28 октября прошло обучение по программе «Аддитивные технологии на основе применения порошковых металлических материалов». Слушатели изучили проектирование, 3D-сканирование, SLM-печать, порошковую металлургию и контроль качества изделий.", "Учеба", "2026-11-08"),
    ("Военмеховцы — победители конкурса «Студенческий стартап»", "Два студента вошли в число победителей конкурса и получили гранты по одному миллиону рублей. Их проекты — Dental Happiness Tracker и мобильное приложение для деятелей искусства. Ребята учатся на кафедре О7, а проектную деятельность курирует Елизавета Романовна Землянская.", "Достижения", "2026-11-03"),
    ("День открытых дверей Военмеха: приглашаем всех в гости", "Приглашаем школьников, абитуриентов и родителей 27 февраля 2027 года в 13:00. Это возможность узнать больше об университете, познакомиться с преподавателями и студентами и погрузиться в атмосферу науки и технологий.", "Абитуриентам", "2026-10-29"),
    ("Военмеховцы победили в конкурсе грантов «Код-ИИ»", "Фонд содействия инновациям поддержал проект открытой библиотеки для визуальной одометрии и навигации, разработанный сотрудниками лаборатории университета. Победители получат 8 млн рублей на реализацию разработки.", "События", "2026-10-24"),
    ("IV Всероссийская конференция «Информационные технологии в высокотехнологичных производствах»", "Кафедра О7 проводит конференцию 13–14 марта 2027 года. К участию приглашаются студенты, аспиранты, молодые учёные, преподаватели и представители предприятий. Секции посвящены трендам ИТ, цифровой трансформации, искусственному интеллекту и управлению качеством.", "Лекции", "2026-10-20"),
]
TEACHERS = [
    ("Алёшкин Никита Андреевич", "Доцент кафедр Н2, к.т.н.", "Кафедра Н2", "aleshkin@voenmeh.su", "кафедра Н2"),
    ("Ананченко Игорь Викторович", "Доцент кафедры Н2, к.т.н., доцент", "Кафедра Н2", "ananchenko@voenmeh.su", "кафедра Н2"),
    ("Баулин Данила Александрович", "Старший преподаватель кафедры Н2", "Кафедра Н2", "baulin@voenmeh.su", "кафедра Н2"),
    ("Белов Александр Владимирович", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "belov@voenmeh.su", "кафедра Н2"),
    ("Бескин Дмитрий Александрович", "Профессор кафедры Н2, д.т.н.", "Кафедра Н2", "beskin@voenmeh.su", "кафедра Н2"),
    ("Бухарин Владимир Владимирович", "Профессор кафедры Н2, д.т.н., доцент", "Кафедра Н2", "bukharin@voenmeh.su", "кафедра Н2"),
    ("Вальштейн Константин Владимирович", "Старший преподаватель кафедры Н2", "Интеллектуальные системы", "valshteyn@voenmeh.su", "кафедра Н2"),
    ("Васюков Василий Михайлович", "Старший преподаватель кафедры Н2", "Кафедра Н2", "vasyukov@voenmeh.su", "кафедра Н2"),
    ("Верхова Алиса Артуровна", "Ассистент кафедры Н2", "Программная инженерия", "verkhova@voenmeh.su", "кафедра Н2"),
    ("Верхолат Александр Михайлович", "Доцент кафедры Н2, к.т.н., с.н.с.", "Кафедра Н2", "verkholat@voenmeh.su", "кафедра Н2"),
    ("Гладевич Алёна Александровна", "Старший преподаватель кафедры Н2", "Интеллектуальные системы", "gladevich@voenmeh.su", "кафедра Н2"),
    ("Горелов Андрей Александрович", "Старший преподаватель кафедры Н2", "Кафедра Н2", "gorelov@voenmeh.su", "кафедра Н2"),
    ("Григорьева Татьяна Александровна", "Старший преподаватель кафедры Н2", "Кафедра Н2", "grigoryeva@voenmeh.su", "кафедра Н2"),
    ("Дементьев Илья Игоревич", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "dementyev@voenmeh.su", "кафедра Н2"),
    ("Дзюбаненко Анастасия Алексеевна", "Доцент кафедры Н2, к.т.н", "Кафедра Н2", "dzyubanenko@voenmeh.su", "кафедра Н2"),
    ("Добровольский Виктор Сергеевич", "Преподаватель кафедры Н2", "Программная инженерия", "dobrovolsky@voenmeh.su", "кафедра Н2"),
    ("Добросельский Михаил Анатольевич", "Доцент кафедры Н2, к.т.н., доцент", "Кафедра Н2", "dobroselskiy@voenmeh.su", "кафедра Н2"),
    ("Едигарева Юлия Олеговна", "Преподаватель кафедры Н2", "Кафедра Н2", "edigareva@voenmeh.su", "кафедра Н2"),
    ("Жарова Светлана Сергеевна", "Старший преподаватель кафедры Н2", "Программная инженерия", "zharova@voenmeh.su", "кафедра Н2"),
    ("Заборовский Игорь Станиславович", "Доцент кафедры Н2, к.т.н., доцент", "Кафедра Н2", "zaborovskiy@voenmeh.su", "кафедра Н2"),
    ("Землянская Елизавета Романовна", "Старший преподаватель кафедры Н2", "Интеллектуальные системы", "zemlyanskaya@voenmeh.su", "кафедра Н2"),
    ("Зимина Дина Викторовна", "Старший преподаватель кафедры Н2 и кафедры И3", "Кафедра Н2", "zimina@voenmeh.su", "кафедра Н2"),
    ("Ильина Ольга Николаевна", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "ilyina@voenmeh.su", "кафедра Н2"),
    ("Князьков Анатолий Викторович", "Профессор кафедры Н2, д.ф.-м.н.", "Кафедра Н2", "knyazkov@voenmeh.su", "кафедра Н2"),
    ("Коваль Анастасия Алексеевна", "Ассистент кафедры Н2, начальник отдела организации приема", "Кафедра Н2", "koval@voenmeh.su", "кафедра Н2"),
    ("Кузьмич Александр Александрович", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "kuzmich@voenmeh.su", "кафедра Н2"),
    ("Лестенко Никита Александрович", "Старший преподаватель кафедры Н2", "Кафедра Н2", "lestenko@voenmeh.su", "кафедра Н2"),
    ("Логунова Татьяна Викторовна", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "logunova@voenmeh.su", "кафедра Н2"),
    ("Макаренко Александр Александрович", "Доцент кафедры Н2, к.т.н., доцент", "Кафедра Н2", "makarenko@voenmeh.su", "кафедра Н2"),
    ("Мамаев Иван Дмитриевич", "Доцент кафедр Б5 и Н2, к. фил. н.", "Кафедра Н2", "mamaev@voenmeh.su", "кафедра Н2"),
    ("Михайлова Анна Сергеевна", "Старший преподаватель кафедры Н2", "Кафедра Н2", "mikhaylova@voenmeh.su", "кафедра Н2"),
    ("Насс Оксана Викторовна", "Профессор кафедры Н2, д.п.н.", "Кафедра Н2", "nass@voenmeh.su", "кафедра Н2"),
    ("Наурусова Гульнара Ахмановна", "Старший преподаватель кафедры Н2 и кафедры И3", "Интеллектуальные системы", "naurusova@voenmeh.su", "кафедры Н2 и И3"),
    ("Николаев Иван Вячеславович", "Ассистент кафедры Н2", "Кафедра Н2", "nikolaev@voenmeh.su", "кафедра Н2"),
    ("Першин Донат Владимирович", "Старший преподаватель кафедры Н2", "Кафедра Н2", "pershin@voenmeh.su", "кафедра Н2"),
    ("Полозов Данил Михайлович", "Ассистент кафедры Н2", "Кафедра Н2", "polozov@voenmeh.su", "кафедра Н2"),
    ("Ракова Ирина Константиновна", "Доцент кафедры Н2, к.т.н., доцент", "Программная инженерия", "rakova@voenmeh.su", "кафедра Н2"),
    ("Садырова Айганыш Кылычбековна", "Старший преподаватель кафедры Н2", "Кафедра Н2", "sadyrova@voenmeh.su", "кафедра Н2"),
    ("Семенова Елена Георгиевна", "Заведующий кафедрой Н2, заслуженный работник Высшей Школы РФ, д.т.н., профессор", "Кафедра Н2", "semenova@voenmeh.su", "кафедра Н2"),
    ("Скобеев Юрий Сергеевич", "Старший преподаватель кафедры Н2", "Кафедра Н2", "skobeev@voenmeh.su", "кафедра Н2"),
    ("Скорнякова Елизавета Алексеевна", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "skornyakova@voenmeh.su", "кафедра Н2"),
    ("Смирнова Мария Сергеевна", "Профессор кафедры Н2 и кафедры Е5, д.т.н., доцент", "Кафедра Н2", "smirnova@voenmeh.su", "кафедра Н2"),
    ("Снижко Елена Александровна", "Доцент кафедры Н2, к.п.н., доцент", "Кафедра Н2", "snizhko@voenmeh.su", "кафедра Н2"),
    ("Удовиченко Андрей Сергеевич", "Доцент кафедры Н2, к.ф.-м.н.", "Кафедра Н2", "udovichenko@voenmeh.su", "кафедра Н2"),
    ("Устиновский Георгий Сергеевич", "Старший преподаватель кафедры Н2", "Кафедра Н2", "ustinovskiy@voenmeh.su", "кафедра Н2"),
    ("Чаусовский Алексей Игоревич", "Преподаватель кафедры Н2", "Кафедра Н2", "chausovskiy@voenmeh.su", "кафедра Н2"),
    ("Шибаев Артем Алексеевич", "Преподаватель кафедры Н2", "Кафедра Н2", "shibaev@voenmeh.su", "кафедра Н2"),
    ("Щербакова Лидия Викторовна", "Доцент кафедры Н2, к.т.н.", "Кафедра Н2", "shcherbakova@voenmeh.su", "кафедра Н2"),
    ("Ярошевская Елена Юрьевна", "Старший преподаватель кафедры Н2", "Кафедра Н2", "yaroshevskaya@voenmeh.su", "кафедра Н2"),
]

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db

def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, name TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, title TEXT NOT NULL, summary TEXT NOT NULL, category TEXT NOT NULL, published_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS teachers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, specialty TEXT NOT NULL, email TEXT NOT NULL, office TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), applicant_name TEXT NOT NULL, email TEXT NOT NULL, program TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS schedule(id INTEGER PRIMARY KEY, day TEXT NOT NULL, time TEXT NOT NULL, course TEXT NOT NULL, teacher TEXT NOT NULL, room TEXT NOT NULL, audience TEXT NOT NULL);
        """)
        db.execute("DELETE FROM news")
        db.executemany("INSERT INTO news(title,summary,category,published_at) VALUES(?,?,?,?)", NEWS)
        db.execute("DELETE FROM teachers")
        db.executemany("INSERT INTO teachers(name,role,specialty,email,office) VALUES(?,?,?,?,?)", TEACHERS)

@asynccontextmanager
async def lifespan(_):
    initialize()
    yield

app = FastAPI(title="Кафедра цифровых систем", lifespan=lifespan)

class Registration(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
class Login(BaseModel):
    email: EmailStr
    password: str
class Application(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    program: str = Field(min_length=2, max_length=120)
    message: str = Field(min_length=10, max_length=2000)
class Contact(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    message: str = Field(min_length=5, max_length=2000)

@app.get("/api/news")
def list_news():
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM news ORDER BY published_at DESC")]
@app.get("/api/news/{item_id}")
def get_news(item_id: int):
    with connect() as db: row = db.execute("SELECT * FROM news WHERE id = ?", (item_id,)).fetchone()
    if not row: raise HTTPException(404, "Новость не найдена")
    item = dict(row)
    item["body"] = NEWS_BODIES.get(str(item_id), item["summary"])
    return item
@app.get("/api/teachers")
def teachers():
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM teachers ORDER BY name")]
@app.get("/api/schedule")
def schedule(group_id: str = "3208"):
    group = next((g for g in TIMETABLES["groups"] if g["id"] == group_id), None)
    if not group: raise HTTPException(404, "Группа не найдена")
    return group["lessons"]
@app.get("/api/groups")
def groups():
    return [{"id": g["id"], "name": g["name"], "lesson_count": len(g["lessons"])} for g in TIMETABLES["groups"]]
@app.post("/api/register", status_code=201)
def register(data: Registration):
    try:
        with connect() as db:
            cur = db.execute("INSERT INTO users(email,password_hash,name,created_at) VALUES(?,?,?,?)", (data.email.lower(), hashing.hash(data.password), data.name, datetime.now(timezone.utc).isoformat()))
            return {"id": cur.lastrowid, "email": data.email.lower(), "name": data.name}
    except sqlite3.IntegrityError: raise HTTPException(409, "Этот адрес уже зарегистрирован")
@app.post("/api/login")
def login(data: Login, response: Response):
    with connect() as db: row = db.execute("SELECT * FROM users WHERE email = ?", (data.email.lower(),)).fetchone()
    if not row or not hashing.verify(data.password, row["password_hash"]): raise HTTPException(401, "Неверный адрес или пароль")
    import secrets
    token = secrets.token_urlsafe(32)
    with connect() as db: db.execute("INSERT INTO sessions(token,user_id,created_at) VALUES(?,?,?)", (token,row["id"],datetime.now(timezone.utc).isoformat()))
    response.set_cookie("session", token, httponly=True, samesite="lax", max_age=86400)
    return {"id": row["id"], "email": row["email"], "name": row["name"]}
@app.get("/api/me")
def me(request: Request):
    token=request.cookies.get("session")
    if not token: raise HTTPException(401,"Войдите в аккаунт")
    with connect() as db: row=db.execute("SELECT u.id,u.email,u.name FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?",(token,)).fetchone()
    if not row: raise HTTPException(401,"Сессия истекла")
    return dict(row)
@app.post("/api/logout")
def logout(request: Request, response: Response):
    token=request.cookies.get("session")
    if token:
        with connect() as db: db.execute("DELETE FROM sessions WHERE token=?",(token,))
    response.delete_cookie("session")
    return {"message":"Вы вышли из аккаунта"}
@app.post("/api/applications", status_code=201)
def apply(data: Application):
    with connect() as db:
        cur = db.execute("INSERT INTO applications(applicant_name,email,program,message,created_at) VALUES(?,?,?,?,?)", (data.name,data.email,data.program,data.message,datetime.now(timezone.utc).isoformat()))
        notify_telegram("Новая заявка абитуриента", {"Имя": data.name, "Email": data.email, "Направление": data.program, "Вопрос": data.message})
        return {"id": cur.lastrowid, "message": "Заявка принята"}
@app.post("/api/contacts", status_code=201)
def contact(data: Contact):
    with connect() as db:
        cur = db.execute("INSERT INTO contacts(name,email,message,created_at) VALUES(?,?,?,?)", (data.name,data.email,data.message,datetime.now(timezone.utc).isoformat()))
        notify_telegram("Новое сообщение с сайта", {"Имя": data.name, "Email": data.email, "Сообщение": data.message})
        return {"id": cur.lastrowid, "message": "Сообщение отправлено"}

app.mount("/assets", StaticFiles(directory="site/assets"), name="assets")
@app.get("/{page:path}")
def pages(page: str):
    files = {"": "index.html", "news": "news.html", "teacher": "teacher.html", "apply": "apply.html", "contacts": "contacts.html", "profile": "profile.html", "login": "login.html", "register": "register.html", "news-detail": "news-detail.html"}
    if page not in files: return FileResponse(Path("site") / "404.html", status_code=404)
    return FileResponse(Path("site") / files[page])

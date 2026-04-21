from __future__ import annotations

import hashlib
import hmac
import html
import json
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server


APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "vvozik.db"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/script.js": ("script.js", "application/javascript; charset=utf-8"),
    "/portal.css": ("portal.css", "text/css; charset=utf-8"),
}


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    public_id TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    scenario TEXT NOT NULL,
    request_type TEXT NOT NULL DEFAULT 'physical',
    store TEXT,
    item_name TEXT,
    plan_name TEXT,
    link TEXT,
    currency TEXT,
    product_price REAL,
    amount_rub INTEGER,
    status TEXT NOT NULL,
    shipping_address TEXT,
    recipient_target TEXT,
    customer_note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    service_name TEXT NOT NULL,
    plan_name TEXT NOT NULL,
    price_rub INTEGER NOT NULL,
    renewal_date TEXT NOT NULL,
    status TEXT NOT NULL,
    canceled_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS loyalty_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    points INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    request_type TEXT NOT NULL DEFAULT 'physical',
    store TEXT NOT NULL,
    item_name TEXT,
    plan_name TEXT,
    link TEXT,
    currency TEXT NOT NULL,
    product_price REAL NOT NULL,
    quote_total TEXT,
    delivery_address TEXT,
    recipient_target TEXT,
    customer_note TEXT,
    phone TEXT NOT NULL,
    messenger_type TEXT NOT NULL,
    messenger_contact TEXT NOT NULL,
    receipt_email TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class RequestDataError(ValueError):
    pass


REQUEST_TYPES = {"physical", "subscription", "digital"}


def now_utc() -> datetime:
    return datetime.now(UTC)


def now_iso() -> str:
    return now_utc().isoformat(timespec="seconds")


def fmt_dt(value: str | None) -> str:
    if not value:
        return "-"
    try:
        return datetime.fromisoformat(value).astimezone(UTC).strftime("%d.%m.%Y")
    except ValueError:
        return value


def fmt_rub(value: int | float | None) -> str:
    if value is None:
        return "По согласованию"
    return f"{int(round(value)):,} ₽".replace(",", " ")


def escape(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 260000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split(":", 1)
    except ValueError:
        return False
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 260000)
    return hmac.compare_digest(actual, expected)


def parse_cookies(environ: dict[str, Any]) -> dict[str, str]:
    header = environ.get("HTTP_COOKIE", "")
    cookies: dict[str, str] = {}
    for chunk in header.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        cookies[key.strip()] = value.strip()
    return cookies


def parse_query(environ: dict[str, Any]) -> dict[str, str]:
    return {k: v[-1] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()}


def read_body(environ: dict[str, Any]) -> bytes:
    try:
        size = int(environ.get("CONTENT_LENGTH") or 0)
    except (TypeError, ValueError) as exc:
        raise RequestDataError("Некорректный размер тела запроса.") from exc
    if size < 0:
        raise RequestDataError("Некорректный размер тела запроса.")
    return environ["wsgi.input"].read(size)


def parse_request_data(environ: dict[str, Any]) -> dict[str, Any]:
    raw = read_body(environ)
    content_type = (environ.get("CONTENT_TYPE") or "").split(";")[0].strip().lower()

    if not raw:
        return {}
    if content_type == "application/json":
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RequestDataError("Не удалось прочитать JSON в теле запроса.") from exc
        if not isinstance(payload, dict):
            raise RequestDataError("Ожидался JSON-объект с данными формы.")
        return payload
    if content_type == "application/x-www-form-urlencoded":
        try:
            parsed = parse_qs(raw.decode("utf-8"))
        except UnicodeDecodeError as exc:
            raise RequestDataError("Не удалось прочитать данные формы.") from exc
        return {key: values[-1] for key, values in parsed.items()}
    return {}


def normalize_quote_total(currency: str, value: Any) -> tuple[str, int | None]:
    quote_total = (value or "").strip()
    is_manual = quote_total == "manual"

    if currency == "OTHER":
        if not is_manual:
            raise ValueError("Для валюты «Другое» заявка отправляется без автоматического расчета.")
        return quote_total, None

    if is_manual or not quote_total:
        raise ValueError("Сначала получите расчет стоимости, затем отправьте заявку.")

    try:
        amount_rub = float(quote_total)
    except (TypeError, ValueError) as exc:
        raise ValueError("Не удалось прочитать итоговую сумму. Получите расчет заново.") from exc

    if amount_rub <= 0:
        raise ValueError("Итоговая сумма должна быть больше нуля. Получите расчет заново.")

    return quote_total, int(round(amount_rub))


def ensure_column(conn: sqlite3.Connection, table: str, definition: str) -> None:
    column_name = definition.split()[0]
    columns = conn.execute(f"PRAGMA table_info({table})").fetchall()
    if any(column["name"] == column_name for column in columns):
        return
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")


def migrate_schema(conn: sqlite3.Connection) -> None:
    order_columns = [
        "request_type TEXT NOT NULL DEFAULT 'physical'",
        "item_name TEXT",
        "plan_name TEXT",
        "recipient_target TEXT",
        "customer_note TEXT",
    ]
    order_request_columns = [
        "request_type TEXT NOT NULL DEFAULT 'physical'",
        "item_name TEXT",
        "plan_name TEXT",
        "recipient_target TEXT",
        "customer_note TEXT",
    ]

    for definition in order_columns:
        ensure_column(conn, "orders", definition)
    for definition in order_request_columns:
        ensure_column(conn, "order_requests", definition)

    conn.execute(
        """
        UPDATE orders
        SET request_type = 'subscription'
        WHERE scenario = 'Подписка' AND request_type = 'physical'
        """
    )
    conn.execute(
        """
        UPDATE orders
        SET request_type = 'digital'
        WHERE scenario = 'Цифровой товар' AND request_type = 'physical'
        """
    )
    conn.commit()


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    session_id = secrets.token_hex(24)
    conn.execute(
        """
        INSERT INTO sessions (session_id, user_id, expires_at, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (session_id, user_id, (now_utc() + timedelta(days=30)).isoformat(timespec="seconds"), now_iso()),
    )
    conn.commit()
    return session_id


def get_current_user(conn: sqlite3.Connection, environ: dict[str, Any]) -> sqlite3.Row | None:
    session_id = parse_cookies(environ).get("vvozik_session")
    if not session_id:
        return None

    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now_iso(),))
    conn.commit()
    row = conn.execute(
        """
        SELECT users.*
        FROM sessions
        JOIN users ON users.id = sessions.user_id
        WHERE sessions.session_id = ?
        """,
        (session_id,),
    ).fetchone()
    return row


def clear_session(conn: sqlite3.Connection, environ: dict[str, Any]) -> None:
    session_id = parse_cookies(environ).get("vvozik_session")
    if not session_id:
        return
    conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
    conn.commit()


def redirect(start_response, location: str, headers: list[tuple[str, str]] | None = None):
    response_headers = [("Location", location)]
    if headers:
        response_headers.extend(headers)
    start_response("302 Found", response_headers)
    return [b""]


def response_html(start_response, body: str, status: str = "200 OK") -> list[bytes]:
    data = body.encode("utf-8")
    start_response(status, [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data)))])
    return [data]


def response_json(start_response, payload: dict[str, Any], status: str = "200 OK") -> list[bytes]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    start_response(status, [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(data)))])
    return [data]


def serve_static(start_response, path: str) -> list[bytes]:
    if path not in STATIC_FILES:
        return response_html(start_response, "<h1>404</h1>", "404 Not Found")
    filename, mime = STATIC_FILES[path]
    data = (APP_DIR / filename).read_bytes()
    start_response("200 OK", [("Content-Type", mime), ("Content-Length", str(len(data)))])
    return [data]


def render_portal_page(title: str, body: str, user: sqlite3.Row | None = None) -> str:
    account_link = "/account" if user else "/login"
    auth_links = (
        f"""
        <div class="portal-actions">
          <a class="portal-link" href="/account">Кабинет</a>
          <a class="portal-link" href="/logout">Выйти</a>
        </div>
        """
        if user
        else """
        <div class="portal-actions">
          <a class="portal-link" href="/login">Войти</a>
          <a class="portal-button portal-button-primary" href="/register">Регистрация</a>
        </div>
        """
    )

    return f"""<!doctype html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)} - Vvozik</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
    <link
      href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap"
      rel="stylesheet"
    />
    <link rel="stylesheet" href="/portal.css" />
  </head>
  <body>
    <div class="portal-shell">
      <header class="portal-header">
        <div class="portal-container portal-header-inner">
          <a class="portal-brand" href="/">Vvozik</a>
          <nav class="portal-nav">
            <a href="/">Лендинг</a>
            <a href="/account">Личный кабинет</a>
            <a href="/legal/subscriptions">Подписки</a>
          </nav>
          {auth_links}
        </div>
      </header>
      <main class="portal-main">
        <div class="portal-container">
          {body}
        </div>
      </main>
    </div>
  </body>
</html>"""


def auth_form_page(
    title: str,
    subtitle: str,
    action: str,
    submit_label: str,
    fields_html: str,
    helper_html: str,
    error: str = "",
) -> str:
    error_html = f'<div class="portal-alert">{escape(error)}</div>' if error else ""
    body = f"""
    <section class="auth-layout">
      <div class="auth-card">
        <span class="portal-eyebrow">Vvozik Account</span>
        <h1>{escape(title)}</h1>
        <p class="portal-copy">{escape(subtitle)}</p>
        {error_html}
        <form method="post" action="{escape(action)}" class="portal-form">
          {fields_html}
          <button class="portal-button portal-button-primary portal-button-wide" type="submit">{escape(submit_label)}</button>
        </form>
        <div class="portal-helper">{helper_html}</div>
      </div>
    </section>
    """
    return render_portal_page(title, body)


def make_public_order_id(conn: sqlite3.Connection) -> str:
    next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()[0]
    return f"VVZ-{next_id:05d}"


def seed_user_space(conn: sqlite3.Connection, user_id: int) -> None:
    existing = conn.execute("SELECT COUNT(*) FROM orders WHERE user_id = ?", (user_id,)).fetchone()[0]
    if existing:
        return

    created = now_utc()
    base_order_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0]
    orders = [
        (
            user_id,
            f"VVZ-{base_order_id + 1:05d}",
            "Sneaker marketplace order",
            "Авторасчет",
            "physical",
            "Sneaker marketplace",
            "Sneaker marketplace order",
            "",
            "https://example.com/item/auto",
            "CNY",
            1299,
            18469,
            "В пути",
            "Москва, ул. Примерная, 12",
            "",
            "",
            (created - timedelta(days=3)).isoformat(timespec="seconds"),
            now_iso(),
        ),
        (
            user_id,
            f"VVZ-{base_order_id + 2:05d}",
            "Подписка на цифровой сервис",
            "Подписка",
            "subscription",
            "Digital service",
            "Подписка на цифровой сервис",
            "Месячный доступ",
            "https://example.com/subscription",
            "USD",
            12.99,
            1490,
            "Активирован",
            "",
            "demo@vvozik.ru",
            "",
            (created - timedelta(days=8)).isoformat(timespec="seconds"),
            now_iso(),
        ),
    ]
    conn.executemany(
        """
        INSERT INTO orders (
            user_id, public_id, title, scenario, request_type, store, item_name, plan_name,
            link, currency, product_price, amount_rub, status, shipping_address,
            recipient_target, customer_note, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        orders,
    )

    subscriptions = [
        (
            user_id,
            "Streaming Plus",
            "Семейный план",
            890,
            (created + timedelta(days=12)).isoformat(timespec="seconds"),
            "active",
            None,
            now_iso(),
        ),
        (
            user_id,
            "Design Cloud",
            "Месячный доступ",
            1490,
            (created + timedelta(days=21)).isoformat(timespec="seconds"),
            "active",
            None,
            now_iso(),
        ),
    ]
    conn.executemany(
        """
        INSERT INTO subscriptions (
            user_id, service_name, plan_name, price_rub, renewal_date, status, canceled_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        subscriptions,
    )

    conn.commit()


def ensure_demo_user() -> None:
    with get_db() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", ("demo@vvozik.ru",)).fetchone()
        if user:
            seed_user_space(conn, user["id"])
            return

        conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Demo Client", "demo@vvozik.ru", "+7 (900) 000-00-00", hash_password("demo12345"), now_iso()),
        )
        user_id = conn.execute("SELECT id FROM users WHERE email = ?", ("demo@vvozik.ru",)).fetchone()["id"]
        seed_user_space(conn, user_id)


def build_order_title_and_scenario(
    request_type: str,
    store: str,
    item_name: str,
    plan_name: str,
) -> tuple[str, str]:
    if request_type == "subscription":
        title = item_name or store or "Подписка"
        if plan_name:
            title = f"{title} — {plan_name}"
        return title, "Подписка"
    if request_type == "digital":
        title = item_name or store or "Цифровой товар"
        return title, "Цифровой товар"
    return item_name or "Новый заказ с сайта", "Физический товар"


def render_order_meta(order: sqlite3.Row) -> str:
    items = [
        ("Стоимость", fmt_rub(order["amount_rub"])),
        ("Создан", fmt_dt(order["created_at"])),
    ]

    if order["request_type"] == "physical":
        items.append(("Адрес", escape(order["shipping_address"] or "Уточним после подтверждения")))
    else:
        items.append(("Аккаунт", escape(order["recipient_target"] or "Уточним после подтверждения")))

    if order["plan_name"]:
        items.append(("Тариф", escape(order["plan_name"])))
    if order["customer_note"]:
        items.append(("Комментарий", escape(order["customer_note"])))

    return "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in items)


def render_account_page(user: sqlite3.Row, conn: sqlite3.Connection) -> str:
    orders = conn.execute(
        """
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY datetime(created_at) DESC
        """,
        (user["id"],),
    ).fetchall()
    subscriptions = conn.execute(
        """
        SELECT * FROM subscriptions
        WHERE user_id = ?
        ORDER BY datetime(created_at) DESC
        """,
        (user["id"],),
    ).fetchall()
    active_orders = sum(1 for order in orders if order["status"] not in {"Выдан", "Отменен"})
    active_subscriptions = sum(1 for sub in subscriptions if sub["status"] == "active")

    summary_cards = f"""
    <section class="dashboard-hero">
      <div>
        <span class="portal-eyebrow">Личный кабинет</span>
        <h1>Здравствуйте, {escape(user["full_name"])}</h1>
        <p class="portal-copy">
          Здесь вы отслеживаете статусы заказов, управляете подписками и можете
          отменить авто-продление в пару кликов.
        </p>
      </div>
      <div class="summary-grid">
        <article class="summary-card"><span>Активные заказы</span><strong>{active_orders}</strong></article>
        <article class="summary-card"><span>Активные подписки</span><strong>{active_subscriptions}</strong></article>
        <article class="summary-card"><span>Email для чеков</span><strong>{escape(user["email"])}</strong></article>
      </div>
    </section>
    """

    orders_html = "".join(
        f"""
        <article class="portal-card order-card">
          <div class="card-topline">
            <span class="status-pill">{escape(order["status"])}</span>
            <strong>{escape(order["public_id"])}</strong>
          </div>
          <h3>{escape(order["title"])}</h3>
          <p class="portal-copy">{escape(order["scenario"])} · {escape(order["store"] or "По согласованию")}</p>
          <dl class="meta-list">{render_order_meta(order)}</dl>
        </article>
        """
        for order in orders
    )

    subscriptions_html = "".join(
        f"""
        <article class="portal-card subscription-card">
          <div class="card-topline">
            <span class="status-pill {'status-muted' if sub['status'] != 'active' else ''}">{escape(sub['status'])}</span>
            <strong>{fmt_rub(sub['price_rub'])}</strong>
          </div>
          <h3>{escape(sub['service_name'])}</h3>
          <p class="portal-copy">{escape(sub['plan_name'])}</p>
          <dl class="meta-list">
            <div><dt>Продление</dt><dd>{fmt_dt(sub['renewal_date'])}</dd></div>
            <div><dt>Отмена</dt><dd>{fmt_dt(sub['canceled_at']) if sub['canceled_at'] else 'Активна'}</dd></div>
          </dl>
          {
              f'''
              <form method="post" action="/subscriptions/cancel" class="inline-form">
                <input type="hidden" name="subscription_id" value="{sub["id"]}" />
                <button class="portal-button portal-button-secondary" type="submit">Отменить подписку</button>
              </form>
              '''
              if sub["status"] == "active"
              else '<p class="portal-helper">Автопродление уже отключено.</p>'
          }
        </article>
        """
        for sub in subscriptions
    )

    body = f"""
    {summary_cards}
    <section class="dashboard-grid">
      <div class="dashboard-column">
        <div class="section-title">
          <h2>Заказы</h2>
          <a class="portal-link" href="/#contacts">Оформить новый заказ</a>
        </div>
        <div class="stack-grid">{orders_html}</div>
      </div>
      <div class="dashboard-column">
        <div class="section-title">
          <h2>Подписки</h2>
          <a class="portal-link" href="/legal/subscriptions">Политика отмены</a>
        </div>
        <div class="stack-grid">{subscriptions_html}</div>
      </div>
    </section>
    """
    return render_portal_page("Личный кабинет", body, user)


def render_legal_page(title: str, content: str) -> str:
    body = f"""
    <section class="legal-layout">
      <span class="portal-eyebrow">Юридические документы</span>
      <h1>{escape(title)}</h1>
      <article class="portal-card legal-card">
        {content}
      </article>
    </section>
    """
    return render_portal_page(title, body)


def handle_register(environ, start_response, conn):
    fields = """
    <label>Имя<input type="text" name="full_name" required /></label>
    <label>Email<input type="email" name="email" required /></label>
    <label>Телефон<input type="tel" name="phone" /></label>
    <label>Пароль<input type="password" name="password" minlength="8" required /></label>
    """
    helper = 'Уже есть аккаунт? <a href="/login">Войти</a><br />Демо-доступ: demo@vvozik.ru / demo12345'

    if environ["REQUEST_METHOD"] == "GET":
        return response_html(
            start_response,
            auth_form_page(
                "Регистрация",
                "Создайте аккаунт, чтобы отслеживать заказы, подписки и историю оформлений.",
                "/register",
                "Создать аккаунт",
                fields,
                helper,
            ),
        )

    try:
        data = parse_request_data(environ)
    except RequestDataError as exc:
        return response_html(
            start_response,
            auth_form_page("Регистрация", "Проверьте данные формы.", "/register", "Создать аккаунт", fields, helper, str(exc)),
            "400 Bad Request",
        )

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""

    if not full_name or not email or len(password) < 8:
        return response_html(
            start_response,
            auth_form_page("Регистрация", "Проверьте поля формы.", "/register", "Создать аккаунт", fields, helper, "Заполните имя, email и пароль не короче 8 символов."),
            "422 Unprocessable Entity",
        )

    exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if exists:
        return response_html(
            start_response,
            auth_form_page("Регистрация", "Email уже используется.", "/register", "Создать аккаунт", fields, helper, "Пользователь с таким email уже зарегистрирован."),
            "409 Conflict",
        )

    conn.execute(
        "INSERT INTO users (full_name, email, phone, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
        (full_name, email, phone, hash_password(password), now_iso()),
    )
    user_id = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    seed_user_space(conn, user_id)
    session_id = create_session(conn, user_id)
    return redirect(
        start_response,
        "/account",
        headers=[("Set-Cookie", f"vvozik_session={session_id}; Path=/; HttpOnly; SameSite=Lax")],
    )


def handle_login(environ, start_response, conn):
    fields = """
    <label>Email<input type="email" name="email" required /></label>
    <label>Пароль<input type="password" name="password" required /></label>
    """
    helper = 'Еще нет аккаунта? <a href="/register">Регистрация</a><br />Демо-доступ: demo@vvozik.ru / demo12345'

    if environ["REQUEST_METHOD"] == "GET":
        return response_html(
            start_response,
            auth_form_page(
                "Вход",
                "Войдите, чтобы отслеживать статусы заказов, подписки и историю оформлений.",
                "/login",
                "Войти",
                fields,
                helper,
            ),
        )

    try:
        data = parse_request_data(environ)
    except RequestDataError as exc:
        return response_html(
            start_response,
            auth_form_page("Вход", "Проверьте данные формы.", "/login", "Войти", fields, helper, str(exc)),
            "400 Bad Request",
        )

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    if not user or not verify_password(password, user["password_hash"]):
        return response_html(
            start_response,
            auth_form_page("Вход", "Проверьте email и пароль.", "/login", "Войти", fields, helper, "Неверный email или пароль."),
            "401 Unauthorized",
        )

    session_id = create_session(conn, user["id"])
    return redirect(
        start_response,
        "/account",
        headers=[("Set-Cookie", f"vvozik_session={session_id}; Path=/; HttpOnly; SameSite=Lax")],
    )


def handle_order_request(environ, start_response, conn, user):
    if environ["REQUEST_METHOD"] != "POST":
        return response_json(start_response, {"ok": False, "error": "Method not allowed"}, "405 Method Not Allowed")

    try:
        data = parse_request_data(environ)
    except RequestDataError as exc:
        return response_json(start_response, {"ok": False, "error": str(exc)}, "400 Bad Request")

    request_type = (data.get("requestType") or "physical").strip().lower()
    store = (data.get("store") or "").strip()
    item_name = (data.get("itemName") or "").strip()
    plan_name = (data.get("planName") or "").strip()
    link = (data.get("productLink") or "").strip()
    currency = (data.get("currency") or "").strip().upper() or "OTHER"
    product_price = data.get("productPrice")
    delivery_address = (data.get("deliveryAddress") or "").strip()
    recipient_target = (data.get("recipientTarget") or "").strip()
    customer_note = (data.get("customerNote") or "").strip()
    phone = (data.get("phone") or "").strip()
    messenger_type = (data.get("messengerType") or "").strip().lower()
    messenger_contact = (data.get("messengerContact") or "").strip()
    receipt_email = (data.get("receiptEmail") or "").strip().lower()
    quote_total = (data.get("quoteTotal") or "").strip()

    try:
        product_price_value = float(product_price)
    except (TypeError, ValueError):
        product_price_value = 0.0

    if request_type not in REQUEST_TYPES:
        return response_json(
            start_response,
            {
                "ok": False,
                "error": "Не удалось определить сценарий заявки. Обновите страницу и выберите тип заказа заново.",
            },
            "422 Unprocessable Entity",
        )

    common_required = [store, item_name, product_price_value > 0, phone, messenger_type, messenger_contact, receipt_email]
    if request_type == "physical":
        is_valid = all([*common_required, link])
        validation_error = "Заполните магазин, что нужно купить, ссылку, цену, телефон, мессенджер, контакт и email для чеков."
    elif request_type == "subscription":
        is_valid = all([*common_required, plan_name, recipient_target])
        validation_error = "Для подписки укажите сервис, что оформить, тариф, цену, аккаунт для активации, контакты и email для чеков."
    else:
        is_valid = all([*common_required, recipient_target])
        validation_error = "Для цифрового товара укажите площадку, что купить, цену, куда передать доступ, контакты и email для чеков."

    if not is_valid:
        return response_json(
            start_response,
            {"ok": False, "error": validation_error},
            "422 Unprocessable Entity",
        )

    if request_type == "physical":
        try:
            quote_total, amount_rub = normalize_quote_total(currency, quote_total)
        except ValueError as exc:
            return response_json(start_response, {"ok": False, "error": str(exc)}, "422 Unprocessable Entity")
    else:
        quote_total = quote_total or "manual"
        amount_rub = None

    title, scenario = build_order_title_and_scenario(request_type, store, item_name, plan_name)
    created_at = now_iso()
    conn.execute(
        """
        INSERT INTO order_requests (
            user_id, request_type, store, item_name, plan_name, link, currency, product_price,
            quote_total, delivery_address, recipient_target, customer_note, phone, messenger_type,
            messenger_contact, receipt_email, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"] if user else None,
            request_type,
            store,
            item_name,
            plan_name,
            link,
            currency,
            product_price_value,
            quote_total,
            delivery_address,
            recipient_target,
            customer_note,
            phone,
            messenger_type,
            messenger_contact,
            receipt_email,
            "Новая заявка",
            created_at,
        ),
    )

    if user:
        conn.execute(
            """
            INSERT INTO orders (
                user_id, public_id, title, scenario, request_type, store, item_name, plan_name,
                link, currency, product_price, amount_rub, status, shipping_address,
                recipient_target, customer_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user["id"],
                make_public_order_id(conn),
                title,
                scenario,
                request_type,
                store,
                item_name,
                plan_name,
                link,
                currency,
                product_price_value,
                amount_rub,
                "На подтверждении",
                delivery_address,
                recipient_target,
                customer_note,
                created_at,
                created_at,
            ),
        )

    conn.commit()
    request_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    return response_json(
        start_response,
        {
            "ok": True,
            "message": f"Заявка №REQ-{request_id:05d} сохранена. Мы свяжемся с вами в выбранном мессенджере.",
            "accountUrl": "/account",
        },
    )


def handle_cancel_subscription(environ, start_response, conn, user):
    if not user:
        return redirect(start_response, "/login")
    if environ["REQUEST_METHOD"] != "POST":
        return redirect(start_response, "/account")

    try:
        data = parse_request_data(environ)
    except RequestDataError:
        return redirect(start_response, "/account")
    sub_id = data.get("subscription_id")
    if not sub_id:
        return redirect(start_response, "/account")

    conn.execute(
        """
        UPDATE subscriptions
        SET status = 'canceled', canceled_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (now_iso(), sub_id, user["id"]),
    )
    conn.commit()
    return redirect(start_response, "/account")


def legal_content_for(path: str) -> tuple[str, str]:
    if path == "/legal/privacy":
        return (
            "Политика обработки данных",
            """
            <p>Мы обрабатываем только те данные, которые нужны для оформления заказов, отправки чеков и доступа в личный кабинет.</p>
            <ul>
              <li>Контактные данные используются для связи по заказам и подпискам.</li>
              <li>Email используется для отправки чеков и служебных уведомлений.</li>
              <li>Данные по заказам и подпискам хранятся в защищенной базе данных проекта.</li>
            </ul>
            """,
        )
    if path == "/legal/subscriptions":
        return (
            "Политика отмены подписок",
            """
            <p>Для всех цифровых сервисов в личном кабинете предусмотрена отдельная кнопка отмены подписки.</p>
            <ul>
              <li>Отмена отключает автопродление и вступает в силу с конца уже оплаченного периода.</li>
              <li>После отмены доступ к сервису сохраняется до даты завершения текущего цикла.</li>
              <li>Возвраты по уже активированным периодам рассматриваются только в случаях, предусмотренных законом и правилами конкретного сервиса.</li>
              <li>Чеки по подпискам отправляются на email, указанный при оформлении.</li>
            </ul>
            """,
        )
    return (
        "Пользовательское соглашение",
        """
        <p>Vvozik помогает с выкупом физических товаров, цифровых сервисов и сопровождением международных заказов.</p>
        <ul>
          <li>Финальная стоимость подтверждается до оплаты заказа.</li>
          <li>Проверка товара подключается как отдельная опция для подходящих категорий.</li>
          <li>Статусы заказов и история подписок доступны в личном кабинете.</li>
        </ul>
        """,
    )


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(SCHEMA)
        migrate_schema(conn)
        conn.commit()
    ensure_demo_user()


def application(environ, start_response):
    path = environ.get("PATH_INFO", "/")

    if path in STATIC_FILES:
        return serve_static(start_response, path)

    with get_db() as conn:
        user = get_current_user(conn, environ)

        if path == "/register":
            return handle_register(environ, start_response, conn)
        if path == "/login":
            return handle_login(environ, start_response, conn)
        if path == "/logout":
            clear_session(conn, environ)
            return redirect(
                start_response,
                "/",
                headers=[("Set-Cookie", "vvozik_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")],
            )
        if path == "/account":
            if not user:
                return redirect(start_response, "/login")
            return response_html(start_response, render_account_page(user, conn))
        if path == "/api/order-requests":
            return handle_order_request(environ, start_response, conn, user)
        if path == "/subscriptions/cancel":
            return handle_cancel_subscription(environ, start_response, conn, user)
        if path in {"/legal/privacy", "/legal/terms", "/legal/subscriptions"}:
            title, content = legal_content_for(path)
            return response_html(start_response, render_legal_page(title, content))

    return response_html(start_response, render_portal_page("404", "<section class='legal-layout'><h1>Страница не найдена</h1></section>"), "404 Not Found")


if __name__ == "__main__":
    init_db()
    port = 8000
    print(f"Vvozik demo app: http://127.0.0.1:{port}")
    with make_server("127.0.0.1", port, application) as httpd:
        httpd.serve_forever()

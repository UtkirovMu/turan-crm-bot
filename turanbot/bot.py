"""Bot mantiqi: buyruqlar, menyu tugmalari va long polling sikli."""
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html import escape as e

from . import texts as T
from .admin import B_ADMIN, Admin
from .config import Config
from .crm import CRM, CRMError
from .http import HttpError
from .telegram import Telegram, cb_btn, inline, url_btn, webapp_btn

log = logging.getLogger("bot")

COMMANDS = [
    ("start", "Bosh menyu"), ("kabinet", "O'quvchi kabineti"), ("balans", "Joriy balans"),
    ("vazifalar", "Vazifa va testlar"), ("natijalar", "Test natijalari"), ("jadval", "Dars jadvali"),
    ("tolovlar", "To'lovlar tarixi"), ("aloqa", "Markaz bilan aloqa"), ("help", "Yordam"),
]


class Bot:
    def __init__(self, cfg: Config, tg: Telegram = None, crm: CRM = None):
        self.cfg = cfg
        self.tg = tg or Telegram(cfg.bot_token, cfg.telegram_api)
        self.crm = crm or CRM(cfg.crm_url, cfg.bot_api_key)
        self.pool = ThreadPoolExecutor(max_workers=cfg.workers, thread_name_prefix="upd")
        self._stop = threading.Event()
        self.admin = Admin(self)
        self.routes = {
            "/start": self.start, "/menu": self.start, "/kabinet": self.app, "/app": self.app,
            "/balans": self.balance, "/vazifalar": self.tasks, "/natijalar": self.results, "/jadval": self.schedule,
            "/tolovlar": self.payments, "/aloqa": self.contact, "/help": self.help, "/yordam": self.help, "/id": self.chat_id, "/admin": self.admin.open, B_ADMIN: self.admin.open,
            T.B_BAL: self.balance, T.B_TASKS: self.tasks, T.B_SCHED: self.schedule, T.B_PAY: self.payments, T.B_CONTACT: self.contact,
        }

    # ---------- tugmalar ----------
    def url(self, path: str = "") -> str:
        return self.cfg.app_url + path

    def main_kb(self, admin=False):
        rows = [[webapp_btn(T.B_APP, self.url())], [{"text": T.B_BAL}, {"text": T.B_TASKS}],
                [{"text": T.B_SCHED}, {"text": T.B_PAY}, {"text": T.B_CONTACT}]]
        if admin:
            rows.append([{"text": B_ADMIN}])
        return {"keyboard": rows,
                "resize_keyboard": True, "is_persistent": True, "input_field_placeholder": "Bo'limni tanlang"}

    def app_kb(self, text="📚 Kabinetni ochish", path=""):
        return inline([webapp_btn(text, self.url(path))])

    # ---------- ishga tushirish ----------
    def setup(self):
        me = self.tg.call("getMe")
        log.info("Bot: @%s", me.get("username"))
        self.username = me.get("username", "")
        try:
            r = self.crm.sync(self.cfg.bot_token, self.username)
            log.info("CRM ulandi (%s). Token %s. Bot adminlari: %s ta", self.cfg.crm_url, "yangilandi" if r.get("changed") else "mos", r.get("admins"))
            if not r.get("admins"):
                log.warning("CRM'da «Bot adminlari» bo'sh — botga /id yozib, ID'ni CRM Sozlamalariga qo'shing")
        except Exception as ex:  # noqa: BLE001
            log.error("CRM bilan bog'lanib bo'lmadi: %s — BOT_API_KEY (ikkala servisda bir xil) va CRM_URL ni tekshiring", ex)
        # webhook o'chiriladi — bot long polling bilan ishlaydi (CRM xabarlarni token orqali o'zi yuboradi)
        self.tg.call("deleteWebhook", drop_pending_updates=False)
        self.tg.call("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS])
        try:
            self.tg.call("setChatMenuButton", menu_button={"type": "web_app", "text": "Kabinet", "web_app": {"url": self.url()}})
        except HttpError as e:
            log.warning("Menyu tugmasi o'rnatilmadi (sayt https bo'lishi kerak): %s", e)
        return me

    def run(self):
        self.setup()
        offset, backoff = 0, 1
        log.info("Long polling boshlandi. CRM: %s", self.cfg.crm_url)
        while not self._stop.is_set():
            try:
                ups = self.tg.updates(offset)
                backoff = 1
            except (HttpError, OSError) as e:
                log.warning("getUpdates: %s (qayta urinish %ss)", e, backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)
                continue
            for u in ups:
                offset = max(offset, u["update_id"] + 1)
                self.pool.submit(self.safe_handle, u)

    def stop(self):
        self._stop.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    # ---------- yangilanishlarni qayta ishlash ----------
    def safe_handle(self, u: dict):
        try:
            self.handle(u)
        except Exception:  # bitta xabardagi xato botni to'xtatmasin
            log.exception("Yangilanishni qayta ishlashda xato: %s", u.get("update_id"))

    def handle(self, u: dict):
        if "callback_query" in u:
            return self.callback(u["callback_query"])
        m = u.get("message")
        if not m or "chat" not in m:
            return
        chat = m["chat"]
        text = (m.get("text") or "").strip()
        if chat.get("type") != "private":
            if re.match(r"^/id(@\w+)?$", text):
                self.chat_id(m)
            return
        if m.get("web_app_data"):
            return self.start(m)
        cmd = text.split()[0].split("@")[0].lower() if text.startswith("/") else text
        fn = self.routes.get(cmd)
        if fn:
            if fn not in (self.admin.open,):
                self.admin.pop_state(m["from"]["id"])
            return fn(m)
        if self.admin.text(m):
            return
        self.tg.send(chat["id"], "Quyidagi menyudan tanlang 👇", self.main_kb(self.admin.is_admin(m["from"]["id"])))

    def callback(self, q: dict):
        self.tg.answer_callback(q["id"])
        data = q.get("data") or ""
        if data.startswith("a:"):
            return self.admin.callback(q)
        msg = q.get("message") or {}
        fake = {"chat": msg.get("chat", {"id": q["from"]["id"]}), "from": q["from"]}
        fn = {"bal": self.balance, "tasks": self.tasks, "res": self.results, "pay": self.payments}.get(data)
        if fn:
            fn(fake)

    # ---------- foydalanuvchi holati ----------
    def summary(self, m: dict):
        """CRM'dan o'quvchi ma'lumotini oladi; ro'yxatdan o'tmagan bo'lsa tegishli javobni yuboradi va None qaytaradi."""
        chat = m["chat"]["id"]
        try:
            s = self.crm.summary(m["from"]["id"])
        except CRMError:
            self.tg.send(chat, T.CRM_DOWN)
            return None
        if not s.get("known") or s.get("status") in (None, "yangi"):
            self.tg.send(chat, T.NOT_REGISTERED, self.app_kb())
            return None
        if s["status"] == "kutilmoqda":
            self.tg.send(chat, T.PENDING, self.app_kb("📚 Kabinet"))
            return None
        if s["status"] == "bloklangan":
            why = "\n".join(f"• {e(x)}" for x in (s.get("block") or {}).get("reasons", []))
            self.tg.send(chat, "🔒 <b>Kabinetingiz vaqtincha yopilgan.</b>" + (f"\n{why}" if why else "") + "\n\nSavollar bo'yicha markaz bilan bog'laning: /aloqa")
            return None
        if s["status"] == "rad":
            self.tg.send(chat, T.REJECTED, self.app_kb("📚 Arizani yangilash"))
            return None
        return s

    # ---------- buyruqlar ----------
    def start(self, m: dict):
        u, chat = m["from"], m["chat"]["id"]
        center = ""
        try:
            r = self.crm.hello(u["id"], chat, u.get("username"))
            center = (r.get("center") or {}).get("name", "")
        except CRMError:
            center = self.crm.info().get("name", "")
        adm = self.admin.is_admin(u["id"], fresh=True)
        if adm:
            try:  # adminlarga /admin buyrug'i ham ko'rinadi
                self.tg.call("setMyCommands", commands=[{"command": c, "description": d} for c, d in COMMANDS + [("admin", "Admin panel")]],
                             scope={"type": "chat", "chat_id": chat})
            except HttpError:
                pass
        self.tg.send(chat, T.welcome(center, u.get("first_name") or "do'stim"), self.main_kb(adm))
        self.tg.send(chat, "Kabinetni shu tugma orqali oching 👇", self.app_kb())

    def app(self, m):
        self.tg.send(m["chat"]["id"], "📚 O'quvchi kabineti", self.app_kb())

    def balance(self, m):
        s = self.summary(m)
        if s:
            self.tg.send(m["chat"]["id"], T.balance(s), inline([cb_btn("🧾 To'lovlar", "pay"), webapp_btn("📚 Kabinet", self.url("#tolovlar"))]))

    def tasks(self, m):
        s = self.summary(m)
        if not s:
            return
        rows = [[webapp_btn(f"{T.KIND.get(x['kind'], ('▶',))[0]} {x['title'][:40]}", self.url(f"#vazifa/{x['id']}"))] for x in (s.get("open") or [])[:8]]
        rows.append([cb_btn("📊 Natijalar", "res"), webapp_btn("Hammasi", self.url("#vazifalar"))])
        self.tg.send(m["chat"]["id"], T.tasks(s), inline(*rows))

    def results(self, m):
        s = self.summary(m)
        if s:
            self.tg.send(m["chat"]["id"], T.results(s), inline([webapp_btn("📊 Batafsil", self.url("#vazifalar"))]))

    def schedule(self, m):
        s = self.summary(m)
        if s:
            self.tg.send(m["chat"]["id"], T.schedule(s), inline([webapp_btn("👥 Guruhlarim", self.url("#guruhlar"))]))

    def payments(self, m):
        if not self.summary(m):
            return
        try:
            p = self.crm.payments(m["from"]["id"])
        except CRMError:
            return self.tg.send(m["chat"]["id"], T.CRM_DOWN)
        self.tg.send(m["chat"]["id"], T.payments(p), inline([webapp_btn("🧾 Cheklar", self.url("#tolovlar"))]))

    def contact(self, m):
        c = self.crm.info()
        rows = []
        if c.get("map"):
            rows.append([url_btn("🗺 Xaritada ko'rish", c["map"])])
        tgname = (c.get("telegram") or "").lstrip("@")
        if re.fullmatch(r"[A-Za-z0-9_]{4,32}", tgname):
            rows.append([url_btn("✍️ Adminga yozish", f"https://t.me/{tgname}")])
        self.tg.send(m["chat"]["id"], T.contact(c), inline(*rows) if rows else None)

    def help(self, m):
        adm = self.admin.is_admin(m["from"]["id"])
        self.tg.send(m["chat"]["id"], T.HELP + ("\n\n🛠 /admin — admin panel" if adm else ""), self.main_kb(adm))

    def chat_id(self, m):
        cid = m["chat"]["id"]
        if m["chat"].get("type") == "private":
            uid = m["from"]["id"]
            try:
                self.crm.info()
                self.crm.summary(uid)
                crm = "✅ ulangan"
            except CRMError as ex:
                crm = f"❌ {e(str(ex))} — BOT_API_KEY va CRM_URL ni tekshiring"
            adm = self.crm.is_admin(uid)
            adm_t = "✅ ha" if adm else ("❌ yo'q — ID'ni «Bot adminlari»ga qo'shing" if adm is False else "❓ tekshirib bo'lmadi")
            if adm is not None:
                self.admin._cache[uid] = (time.time(), adm)
            txt = (f"🆔 Sizning Telegram ID: <code>{cid}</code>\n\n"
                   f"CRM aloqasi: {crm}\nAdmin: {adm_t}\n\n"
                   "• Admin panel uchun — CRM → Sozlamalar → <b>«Bot adminlari»</b> maydoniga shu raqamni yozib saqlang, so'ng /admin.\n"
                   "• Kunlik hisobot va lead xabarlari uchun — <b>«Chat ID»</b> maydoniga qo'shing.")
        else:
            txt = (f"🆔 Guruh chat ID: <code>{cid}</code>\n"
                   "CRM → Sozlamalar → «Chat ID» maydoniga qo'ysangiz, kunlik hisobot va lead xabarlari shu guruhga keladi.")
        self.tg.send(cid, txt)

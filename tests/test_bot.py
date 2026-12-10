"""Testlar: python -m unittest discover tests

Telegram va CRM soxta (fake) obyektlar bilan almashtiriladi — internet kerak emas.
"""
import unittest

from turanbot import texts as T
from turanbot.bot import Bot
from turanbot.config import Config
from turanbot.crm import CRMError


class FakeTG:
    def __init__(self):
        self.sent, self.calls = [], []

    def call(self, method, **kw):
        self.calls.append((method, kw))
        return {"username": "turan_test_bot"} if method == "getMe" else True

    def send(self, chat_id, text, markup=None, **kw):
        self.sent.append({"chat": chat_id, "text": text, "markup": markup})

    def answer_callback(self, *a, **k):
        pass

    def edit(self, chat_id, message_id, text, markup=None):
        self.sent.append({"chat": chat_id, "text": text, "markup": markup, "edit": message_id})


ACTIVE = {"known": True, "status": "faol", "name": "Valiyev Ali", "center": {"name": "Turan LC"},
          "balance": {"month": "2026-12", "debt": 214000, "advance": 0, "paid": 86000, "due": 300000},
          "groups": [{"id": 7, "name": "KAREYS TILI 14:30", "days": "2,4,6", "time": "14:30–16:00", "room": "3-xona", "teacher": "Pulatov Javlonbek"}],
          "open": [{"id": 11, "kind": "test", "title": "Salomlashish", "group": "KAREYS TILI", "end": "2026-12-20T23:59", "qcount": 4}],
          "results": [{"id": 9, "title": "Present Simple", "pct": 67, "grade": 3}], "lessons": [], "news": []}


class FakeCRM:
    def __init__(self, state=None, down=False, admins=()):
        self.state, self.down, self.hellos, self.admins, self.posts = state, down, [], set(admins), []

    def is_admin(self, tg_id):
        return None if self.down else tg_id in self.admins

    def sync(self, token, username):
        self._chk()
        return {"ok": True, "changed": False, "admins": len(self.admins)}

    def admin_get(self, path, tg_id, **q):
        self._chk()
        if tg_id not in self.admins:
            raise CRMError("admin emas")
        return {
            "check": {"admin": True, "center": "Turan LC", "pending": 1},
            "report": {"text": "📊 hisobot"},
            "stats": {"date": "2026-12-09", "students": 83, "groups": 10, "new_students": 5, "frozen": 1, "att": {"keldi": 40, "kechikdi": 2, "kelmadi": 3},
                      "pay_today": 900000, "pay_today_count": 3, "pay_month": 3400000, "expected_month": 20000000, "debtors": 78, "debt_total": 32370999,
                      "leads_today": 2, "leads_open": 9, "accounts": 12, "telegram": 11, "pending": 1},
            "debtors": {"month": "2026-12", "total": 600000, "count": 2, "list": [{"name": "Ali", "debt": 300000, "group": "G1", "phone": "+998"}, {"name": "Vali", "debt": 300000, "group": "G2", "phone": ""}]},
            "search": [{"id": 1, "name": "VALIYEV ALI", "status": "faol", "group": "G1", "teacher": "T", "phone": "+99890", "parent_phone": "", "fee": 300000, "debt": 214000, "came": 3, "lessons": 4, "avg_grade": 4.5, "last_pay": None, "telegram": True}],
            "groups": [{"id": 7, "name": "KAREYS TILI", "teacher": "T", "students": 16}],
            "pending": {"accounts": [{"id": 50, "name": "Karimova Madina", "tg_name": "Madina", "phone": "+998", "days": "Se, Pay, Sha", "time": "14:30", "teacher_name": "T", "matches": []}], "joins": [],
                        "groups": [{"id": 7, "name": "KAREYS TILI", "students": [{"id": 70, "name": "KARIMOVA MADINA", "linked": False}, {"id": 71, "name": "ALI", "linked": True}]}]},
        }[path]

    def admin_post(self, path, tg_id, payload):
        self._chk()
        self.posts.append((path, payload))
        return {"ok": True, "count": 11}

    def _chk(self):
        if self.down:
            raise CRMError("down")

    def info(self):
        return {"name": "Turan LC", "phone": "+998 90 000 00 00", "telegram": "@turan_admin", "address": "Toshkent", "map": "https://maps.example/x"}

    def hello(self, tg_id, chat_id, username=None):
        self._chk()
        self.hellos.append((tg_id, chat_id))
        return {"known": bool(self.state), "center": {"name": "Turan LC"}}

    def summary(self, tg_id):
        self._chk()
        return self.state or {"known": False}

    def payments(self, tg_id):
        self._chk()
        return {"payments": [{"id": 1, "amount": 300000, "month": "2026-11", "date": "2026-11-05", "method": "Naqd"}],
                "months": [{"month": "2026-12", "due": 300000, "paid": 86000, "debt": 214000, "frozen": False}]}


def msg(text, uid=777001, chat_type="private"):
    return {"update_id": 1, "message": {"message_id": 5, "text": text, "chat": {"id": uid, "type": chat_type}, "from": {"id": uid, "first_name": "Ali", "username": "alivali"}}}


CFG = Config(bot_token="1:x", crm_url="https://crm.turan.com.uz", bot_api_key="k" * 32)


class BotTests(unittest.TestCase):
    def make(self, state=ACTIVE, down=False, admins=()):
        self.tg, self.crm = FakeTG(), FakeCRM(state, down, admins)
        return Bot(CFG, self.tg, self.crm)

    def test_setup_registers_commands_and_menu_button(self):
        b = self.make()
        b.setup()
        names = [c[0] for c in self.tg.calls]
        self.assertIn("deleteWebhook", names)
        self.assertIn("setMyCommands", names)
        menu = dict(self.tg.calls)["setChatMenuButton"]["menu_button"]
        self.assertEqual(menu["web_app"]["url"], "https://crm.turan.com.uz/talaba")

    def test_start_sends_welcome_and_webapp_button(self):
        b = self.make()
        b.handle(msg("/start"))
        self.assertEqual(self.crm.hellos, [(777001, 777001)])
        self.assertIn("Turan LC", self.tg.sent[0]["text"])
        kb = self.tg.sent[0]["markup"]["keyboard"]
        self.assertEqual(kb[0][0]["web_app"]["url"], "https://crm.turan.com.uz/talaba")
        self.assertEqual(self.tg.sent[1]["markup"]["inline_keyboard"][0][0]["web_app"]["url"], "https://crm.turan.com.uz/talaba")

    def test_balance_active(self):
        b = self.make()
        b.handle(msg(T.B_BAL))
        t = self.tg.sent[-1]["text"]
        self.assertIn("214 000", t)
        self.assertIn("dekabr 2026", t)

    def test_tasks_have_deeplinks(self):
        b = self.make()
        b.handle(msg("/vazifalar"))
        s = self.tg.sent[-1]
        self.assertIn("Salomlashish", s["text"])
        self.assertEqual(s["markup"]["inline_keyboard"][0][0]["web_app"]["url"], "https://crm.turan.com.uz/talaba#vazifa/11")

    def test_schedule_formats_days(self):
        b = self.make()
        b.handle(msg(T.B_SCHED))
        self.assertIn("Se, Pay, Sha", self.tg.sent[-1]["text"])

    def test_payments(self):
        b = self.make()
        b.handle(msg(T.B_PAY))
        self.assertIn("300 000", self.tg.sent[-1]["text"])

    def test_unregistered_gets_register_prompt(self):
        b = self.make(state=None)
        b.handle(msg("/balans"))
        self.assertIn("ro'yxatdan o'tmagansiz", self.tg.sent[-1]["text"])
        self.assertIn("web_app", str(self.tg.sent[-1]["markup"]))

    def test_pending(self):
        b = self.make(state={"known": True, "status": "kutilmoqda"})
        b.handle(msg("/vazifalar"))
        self.assertIn("ko'rib chiqilmoqda", self.tg.sent[-1]["text"])

    def test_crm_down_is_reported(self):
        b = self.make(down=True)
        b.handle(msg("/balans"))
        self.assertEqual(self.tg.sent[-1]["text"], T.CRM_DOWN)

    def test_contact_buttons(self):
        b = self.make()
        b.handle(msg(T.B_CONTACT))
        s = self.tg.sent[-1]
        self.assertIn("+998 90 000 00 00", s["text"])
        self.assertIn("https://t.me/turan_admin", str(s["markup"]))

    def test_group_only_answers_id(self):
        b = self.make()
        b.handle(msg("/balans", uid=-100123, chat_type="supergroup"))
        self.assertEqual(self.tg.sent, [])
        b.handle(msg("/id@turan_test_bot", uid=-100123, chat_type="supergroup"))
        self.assertIn("-100123", self.tg.sent[-1]["text"])

    def test_unknown_text_shows_menu(self):
        b = self.make()
        b.handle(msg("salom"))
        self.assertIn("keyboard", self.tg.sent[-1]["markup"])

    def test_callback(self):
        b = self.make()
        b.handle({"update_id": 2, "callback_query": {"id": "c1", "data": "res", "from": {"id": 777001}, "message": {"chat": {"id": 777001}}}})
        self.assertIn("Present Simple", self.tg.sent[-1]["text"])

    # ---------- admin paneli ----------
    def cb(self, b, data, uid=1):
        b.handle({"update_id": 3, "callback_query": {"id": "x", "data": data, "from": {"id": uid}, "message": {"message_id": 9, "text": "🆕 Karimova Madina\nGuruhni tanlang", "chat": {"id": uid}}}})

    def test_admin_denied_for_students(self):
        b = self.make()
        b.handle(msg("/admin"))
        self.assertIn("faqat administratorlar", self.tg.sent[-1]["text"])
        self.cb(b, "a:rep", uid=777001)
        self.assertIn("faqat administratorlar", self.tg.sent[-1]["text"])

    def test_admin_menu_and_keyboard(self):
        b = self.make(admins={1})
        b.handle(msg("/start", uid=1))
        self.assertIn("Admin panel", str(self.tg.sent[0]["markup"]))
        b.handle(msg("🛠 Admin panel", uid=1))
        self.assertIn("Arizalar (1)", str(self.tg.sent[-1]["markup"]))

    def test_admin_stats_report_debtors(self):
        b = self.make(admins={1})
        self.cb(b, "a:st")
        self.assertIn("93%", self.tg.sent[-1]["text"])
        self.cb(b, "a:rep")
        self.assertEqual(self.tg.sent[-1]["text"], "📊 hisobot")
        self.cb(b, "a:debt")
        self.assertIn("600 000", self.tg.sent[-1]["text"])

    def test_admin_search_flow(self):
        b = self.make(admins={1})
        self.cb(b, "a:find")
        b.handle(msg("valiyev", uid=1))
        self.assertIn("214 000", self.tg.sent[-2]["text"])

    def test_admin_approve(self):
        b = self.make(admins={1})
        self.cb(b, "a:pend")
        self.assertIn("a:pg:50:7", str(self.tg.sent[-1]["markup"]))
        self.cb(b, "a:pg:50:7")
        mk = str(self.tg.sent[-1]["markup"])
        self.assertIn("a:ln:50:70", mk)
        self.assertNotIn("a:ln:50:71", mk)  # allaqachon biriktirilgan
        self.cb(b, "a:ln:50:70")
        self.assertEqual(self.crm.posts[-1], ("approve", {"account_id": 50, "link": 70}))

    def test_admin_broadcast_flow(self):
        b = self.make(admins={1})
        self.cb(b, "a:bc")
        self.cb(b, "a:bcg:7")
        b.handle(msg("Ertaga dars yo'q", uid=1))
        self.assertIn("KAREYS TILI", self.tg.sent[-1]["text"])
        self.cb(b, "a:bcgo")
        self.assertEqual(self.crm.posts[-1][0], "broadcast")
        self.assertEqual(self.crm.posts[-1][1]["group_id"], 7)
        self.assertNotIn("dry", self.crm.posts[-1][1])

    def test_menu_button_cancels_admin_state(self):
        b = self.make(admins={1})
        self.cb(b, "a:find")
        b.handle(msg(T.B_BAL, uid=1))
        self.assertIsNone(b.admin.peek_state(1))

    def test_id_shows_diagnostics(self):
        b = self.make(admins={1})
        b.handle(msg("/id", uid=1))
        t = self.tg.sent[-1]["text"]
        self.assertIn("<code>1</code>", t)
        self.assertIn("CRM aloqasi: ✅", t)
        self.assertIn("Admin: ✅", t)

    def test_crm_down_admin_message(self):
        b = self.make(down=True, admins={1})
        b.handle(msg("/admin", uid=1))
        self.assertIn("BOT_API_KEY", self.tg.sent[-1]["text"])

    def test_blocked(self):
        b = self.make(state={"known": True, "status": "bloklangan", "block": {"reasons": ["muzlatilgan"]}})
        b.handle(msg("/balans"))
        self.assertIn("yopilgan", self.tg.sent[-1]["text"])
        self.assertIn("muzlatilgan", self.tg.sent[-1]["text"])

    def test_html_is_escaped(self):
        st = dict(ACTIVE, open=[{"id": 1, "kind": "test", "title": "<script>", "group": "a&b", "end": "", "qcount": 0}])
        self.assertIn("&lt;script&gt;", T.tasks(st))


if __name__ == "__main__":
    unittest.main()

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


ACTIVE = {"known": True, "status": "faol", "name": "Valiyev Ali", "center": {"name": "Turan LC"},
          "balance": {"month": "2026-12", "debt": 214000, "advance": 0, "paid": 86000, "due": 300000},
          "groups": [{"id": 7, "name": "KAREYS TILI 14:30", "days": "2,4,6", "time": "14:30–16:00", "room": "3-xona", "teacher": "Pulatov Javlonbek"}],
          "open": [{"id": 11, "kind": "test", "title": "Salomlashish", "group": "KAREYS TILI", "end": "2026-12-20T23:59", "qcount": 4}],
          "results": [{"id": 9, "title": "Present Simple", "pct": 67, "grade": 3}], "lessons": [], "news": []}


class FakeCRM:
    def __init__(self, state=None, down=False):
        self.state, self.down, self.hellos = state, down, []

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
    def make(self, state=ACTIVE, down=False):
        self.tg, self.crm = FakeTG(), FakeCRM(state, down)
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

    def test_html_is_escaped(self):
        st = dict(ACTIVE, open=[{"id": 1, "kind": "test", "title": "<script>", "group": "a&b", "end": "", "qcount": 0}])
        self.assertIn("&lt;script&gt;", T.tasks(st))


if __name__ == "__main__":
    unittest.main()

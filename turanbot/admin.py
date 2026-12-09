"""Botdagi admin paneli: /admin.

Kim admin — CRM → Sozlamalar → «Bot adminlari» maydonidagi Telegram ID'lar (botga /id yozib bilinadi).
Har bir amalda CRM adminlikni qayta tekshiradi.
"""
import logging
import threading
import time
from html import escape as e

from . import texts as T
from .crm import CRMError
from .telegram import cb_btn, inline, url_btn

log = logging.getLogger("admin")
B_ADMIN = "🛠 Admin panel"
STATE_TTL = 600


def menu_markup(crm_url: str, pending: int = 0):
    return inline(
        [cb_btn("📊 Kunlik hisobot", "a:rep"), cb_btn("📈 Statistika", "a:st")],
        [cb_btn("⚠️ Qarzdorlar", "a:debt"), cb_btn(f"🆕 Arizalar{f' ({pending})' if pending else ''}", "a:pend")],
        [cb_btn("🔍 O'quvchi qidirish", "a:find"), cb_btn("📢 Xabar yuborish", "a:bc")],
        [url_btn("🖥 CRM panelni ochish", crm_url)],
    )


class Admin:
    def __init__(self, bot):
        self.bot, self.tg, self.crm = bot, bot.tg, bot.crm
        self._cache, self._state, self._lock = {}, {}, threading.Lock()

    # ---------- holat va ruxsat ----------
    def is_admin(self, uid, fresh=False) -> bool:
        now = time.time()
        hit = self._cache.get(uid)
        if hit and not fresh and now - hit[0] < 120:
            return hit[1]
        ok = self.crm.is_admin(uid)
        if ok is None:  # CRM bilan aloqa yo'q — keshlamaymiz
            return False
        self._cache[uid] = (now, ok)
        return ok

    def set_state(self, uid, **st):
        with self._lock:
            self._state[uid] = {"ts": time.time(), **st}

    def pop_state(self, uid):
        with self._lock:
            st = self._state.pop(uid, None)
        return st if st and time.time() - st["ts"] < STATE_TTL else None

    def peek_state(self, uid):
        with self._lock:
            st = self._state.get(uid)
        return st if st and time.time() - st["ts"] < STATE_TTL else None

    def deny(self, chat):
        if self.crm.is_admin(chat) is None:
            return self.tg.send(chat, "⚠️ Bot CRM bilan bog'lana olmayapti, shuning uchun adminlikni tekshirib bo'lmadi.\n"
                                      "Railway'da ikkala servisdagi <b>BOT_API_KEY</b> bir xilligini va CRM_URL to'g'riligini tekshiring. Batafsil: /id")
        self.tg.send(chat, "⛔️ Bu bo'lim faqat administratorlar uchun.\n"
                           f"Telegram ID'ingiz: <code>{chat}</code> — uni CRM → Sozlamalar → «Bot adminlari» maydoniga yozib, <b>Saqlash</b> ni bosing.")

    def _get(self, chat, uid, path, **q):
        try:
            return self.crm.admin_get(path, uid, **q)
        except CRMError as ex:
            self.tg.send(chat, T.CRM_DOWN if "admin emas" not in str(ex) else "⛔️ Ruxsat yo'q")
            return None

    def _post(self, chat, uid, path, payload):
        try:
            return self.crm.admin_post(path, uid, payload)
        except CRMError as ex:
            self.tg.send(chat, f"❗️ {e(str(ex))}")
            return None

    # ---------- kirish nuqtalari ----------
    def open(self, m):
        chat, uid = m["chat"]["id"], m["from"]["id"]
        if not self.is_admin(uid, fresh=True):
            return self.deny(chat)
        self.pop_state(uid)
        info = self._get(chat, uid, "check")
        if info is None:
            return
        self.tg.send(chat, f"🛠 <b>Admin panel</b> · {e(info.get('center') or '')}\n\nKerakli bo'limni tanlang:",
                     menu_markup(self.bot.cfg.crm_url, info.get("pending", 0)))

    def text(self, m) -> bool:
        """Admin kutilayotgan matnni yuborgan bo'lsa (qidiruv / xabar matni) — qayta ishlaydi."""
        uid, chat, txt = m["from"]["id"], m["chat"]["id"], (m.get("text") or "").strip()
        st = self.peek_state(uid)
        if not st or not txt or txt.startswith("/"):
            return False
        if st["mode"] == "find":
            self.pop_state(uid)
            self.find(chat, uid, txt)
            return True
        if st["mode"] == "bc_text":
            r = self._post(chat, uid, "broadcast", {"text": txt, "group_id": st.get("gid"), "dry": True})
            if r is None:
                return True
            self.set_state(uid, mode="bc_confirm", gid=st.get("gid"), gname=st.get("gname"), text=txt)
            self.tg.send(chat, f"📢 <b>Ko'rib chiqing</b>\nKimga: <b>{e(st.get('gname') or 'barcha o‘quvchilar')}</b> — {r['count']} ta o'quvchi (Telegram ulangan)\n\n{e(txt)}",
                         inline([cb_btn("✅ Yuborish", "a:bcgo"), cb_btn("✖️ Bekor qilish", "a:bcx")]))
            return True
        return False

    def callback(self, q) -> None:
        uid, data = q["from"]["id"], q.get("data") or ""
        chat = (q.get("message") or {}).get("chat", {}).get("id", uid)
        if not self.is_admin(uid):
            return self.deny(chat)
        parts = data.split(":")
        act = parts[1] if len(parts) > 1 else ""
        fn = {"rep": self.report, "st": self.stats, "debt": self.debtors, "pend": self.pending, "find": self.ask_find,
              "bc": self.ask_bc, "bcgo": self.bc_go, "bcx": self.bc_cancel, "menu": lambda c, u, p: self.open({"chat": {"id": c}, "from": {"id": u}})}.get(act)
        if fn:
            return fn(chat, uid, parts)
        if act == "pg":
            return self.pick_student(chat, uid, int(parts[2]), int(parts[3]))
        if act in ("ap", "ln", "rj", "jy", "jn", "bcg"):
            return self.action(chat, uid, act, parts, q.get("message"))

    # ---------- bo'limlar ----------
    def report(self, chat, uid, _):
        r = self._get(chat, uid, "report")
        if r:
            self.tg.send(chat, r["text"], inline([cb_btn("⬅️ Menyu", "a:menu")]))

    def stats(self, chat, uid, _):
        s = self._get(chat, uid, "stats")
        if not s:
            return
        a = s["att"]
        mk = a["keldi"] + a["kechikdi"] + a["kelmadi"]
        pct = f"{round(100 * (a['keldi'] + a['kechikdi']) / mk)}%" if mk else "belgilanmagan"
        plan = f" / {T.money(s['expected_month'])}" if s.get("expected_month") else ""
        self.tg.send(chat, "\n".join([
            f"📈 <b>Statistika</b> · {T.dmy(s['date'])}", "",
            f"👥 Faol o'quvchilar: <b>{s['students']}</b> ({s['groups']} guruh)",
            f"🆕 Shu oy yangi: <b>{s['new_students']}</b> · ❄️ muzlatilgan: {s['frozen']}",
            f"✅ Bugungi davomat: <b>{pct}</b> (keldi {a['keldi']}, kechikdi {a['kechikdi']}, kelmadi {a['kelmadi']})",
            f"💰 Bugun: <b>{T.money(s['pay_today'])}</b> so'm ({s['pay_today_count']} ta to'lov)",
            f"💵 Shu oy: <b>{T.money(s['pay_month'])}</b>{plan} so'm",
            f"⚠️ Qarzdorlar: <b>{s['debtors']}</b> ta, jami {T.money(s['debt_total'])} so'm",
            f"📥 Leadlar: bugun {s['leads_today']}, ochiq {s['leads_open']}",
            f"📱 Kabinetdagi o'quvchilar: <b>{s['accounts']}</b> (Telegram: {s['telegram']}) · kutilayotgan ariza: {s['pending']}",
        ]), inline([cb_btn("⚠️ Qarzdorlar", "a:debt"), cb_btn("⬅️ Menyu", "a:menu")]))

    def debtors(self, chat, uid, _):
        d = self._get(chat, uid, "debtors", limit=30)
        if not d:
            return
        if not d["list"]:
            return self.tg.send(chat, "✅ Qarzdor yo'q!")
        lines = [f"⚠️ <b>Qarzdorlar</b> · {e(T.month_name(d['month']))}", f"Jami: <b>{d['count']}</b> ta, <b>{T.money(d['total'])}</b> so'm", ""]
        for i, x in enumerate(d["list"], 1):
            lines.append(f"{i}. {e(x['name'])} — <b>{T.money(x['debt'])}</b>\n    {e(x['group'])}{' · ' + e(x['phone']) if x.get('phone') else ''}")
        if d["count"] > len(d["list"]):
            lines.append(f"\n… yana {d['count'] - len(d['list'])} ta (to'liq ro'yxat CRM'da)")
        self.tg.send(chat, "\n".join(lines), inline([cb_btn("⬅️ Menyu", "a:menu")]))

    def ask_find(self, chat, uid, _):
        self.set_state(uid, mode="find")
        self.tg.send(chat, "🔍 O'quvchining ismi yoki telefon raqamini yozing:")

    def find(self, chat, uid, q):
        L = self._get(chat, uid, "search", q=q)
        if L is None:
            return
        if not L:
            return self.tg.send(chat, "Hech narsa topilmadi.", inline([cb_btn("🔍 Qayta qidirish", "a:find")]))
        st_name = {"faol": "✅ faol", "muzlatilgan": "❄️ muzlatilgan", "to'xtatgan": "⛔️ to'xtatgan"}
        for s in L:
            lp = s.get("last_pay")
            self.tg.send(chat, "\n".join(filter(None, [
                f"👤 <b>{e(s['name'])}</b> · {st_name.get(s['status'], e(s['status']))}",
                f"📚 {e(s['group'] or 'guruhsiz')}" + (f" · {e(s['teacher'])}" if s.get("teacher") else ""),
                f"📞 {e(s['phone'])}" if s.get("phone") else None,
                f"👪 {e(s['parent_phone'])}" if s.get("parent_phone") else None,
                f"💰 Oylik: {T.money(s['fee'])} · qarz: <b>{T.money(s['debt'])}</b> so'm",
                f"🧾 Oxirgi to'lov: {T.dmy(lp['date'])} — {T.money(lp['amount'])}" if lp else "🧾 To'lov qilmagan",
                f"✅ Davomat: {s['came']}/{s['lessons']}" + (f" · o'rtacha baho {s['avg_grade']}" if s.get("avg_grade") else ""),
                "📱 Telegram kabinet ulangan" if s.get("telegram") else None,
            ])))
        self.tg.send(chat, f"🔎 Topildi: {len(L)} ta", inline([cb_btn("🔍 Yana qidirish", "a:find"), cb_btn("⬅️ Menyu", "a:menu")]))

    def pending(self, chat, uid, _):
        P = self._get(chat, uid, "pending")
        if P is None:
            return
        if not P["accounts"] and not P["joins"]:
            return self.tg.send(chat, "✨ Kutilayotgan ariza yo'q.", inline([cb_btn("⬅️ Menyu", "a:menu")]))
        groups = P["groups"]
        for a in P["accounts"][:10]:
            rows = [[cb_btn(f"✅ {s['name'][:30]} ({(s.get('group_name') or 'guruhsiz')[:14]})", f"a:ln:{a['id']}:{s['id']}")] for s in a.get("matches", [])[:3]]
            rows += [[cb_btn(f"👥 {g['name'][:34]} ({sum(1 for s in g.get('students', []) if not s.get('linked'))})", f"a:pg:{a['id']}:{g['id']}")] for g in groups[:15]]
            rows.append([cb_btn("✖️ Rad etish", f"a:rj:{a['id']}")])
            self.tg.send(chat, "\n".join(filter(None, [
                f"🆕 <b>{e(a.get('tg_name') or a['name'])}</b> (Telegram)" + (f" · @{e(a['username'])}" if a.get("username") else ""),
                f"📞 {e(a.get('phone') or '—')}" + (f" · {e(a['phone2'])}" if a.get("phone2") else ""),
                f"📅 {e(a.get('days') or '—')} · {e(a.get('time') or '—')}",
                f"👨‍🏫 {e(a['teacher_name'])}" if a.get("teacher_name") else None,
                "✅ Telefon raqami bazadagi o'quvchiga mos keldi — bir bosishda biriktiring" if a.get("matches") else None,
                "\nGuruhni tanlang va o'quvchini ro'yxatdan belgilang — akkaunt shu o'quvchiga biriktiriladi:",
            ])), inline(*rows))
        for j in P["joins"][:10]:
            self.tg.send(chat, f"↪️ <b>{e(j['name'])}</b> «{e(j['group_name'])}» guruhiga qo'shilmoqchi" + (f"\n📞 {e(j['phone'])}" if j.get("phone") else ""),
                         inline([cb_btn("✅ Qabul", f"a:jy:{j['id']}"), cb_btn("✖️ Rad", f"a:jn:{j['id']}")]))

    def pick_student(self, chat, uid, acc_id, gid):
        P = self._get(chat, uid, "pending")
        if P is None:
            return
        a = next((x for x in P["accounts"] if x["id"] == acc_id), None)
        g = next((x for x in P["groups"] if x["id"] == gid), None)
        if not a or not g:
            return self.tg.send(chat, "Ariza allaqachon ko'rib chiqilgan.")
        free = [s for s in g.get("students", []) if not s.get("linked")]
        rows = [[cb_btn(f"👤 {s['name'][:40]}", f"a:ln:{acc_id}:{s['id']}")] for s in free[:40]]
        rows.append([cb_btn("➕ Ro'yxatda yo'q — yangi o'quvchi qo'shish", f"a:ap:{acc_id}:{gid}")])
        rows.append([cb_btn("⬅️ Arizalar", "a:pend")])
        self.tg.send(chat, f"<b>{e(g['name'])}</b>\n«{e(a.get('tg_name') or a['name'])}» qaysi o'quvchi? Tanlang:" if free else
                     f"<b>{e(g['name'])}</b> guruhida biriktirilmagan o'quvchi yo'q.", inline(*rows))

    def action(self, chat, uid, act, p, msg):
        mid = (msg or {}).get("message_id")
        if act == "bcg":
            gid = int(p[2]) if p[2] != "all" else 0
            gname = ""
            if gid:
                G = self._get(chat, uid, "groups") or []
                gname = next((g["name"] for g in G if g["id"] == gid), "")
            self.set_state(uid, mode="bc_text", gid=gid, gname=gname)
            return self.tg.send(chat, f"✍️ <b>{e(gname or 'Barcha o‘quvchilar')}</b> uchun xabar matnini yozing:")
        if act in ("ap", "ln", "rj"):
            payload = {"account_id": int(p[2])}
            if act == "ap":
                payload["group_id"] = int(p[3])
            elif act == "ln":
                payload["link"] = int(p[3])
            else:
                payload["reject"] = True
            r = self._post(chat, uid, "approve", payload)
            done = {"rj": "✖️ Rad etildi", "ln": "✅ O'quvchiga biriktirildi — unga xabar yuborildi", "ap": "✅ Yangi o'quvchi sifatida qo'shildi"}[act]
        else:
            r = self._post(chat, uid, "join", {"id": int(p[2]), "reject": act == "jn"})
            done = "✖️ Rad etildi" if act == "jn" else "✅ Guruhga qo'shildi"
        if r is not None and mid:
            old = (msg.get("text") or "").split("\nGuruhni tanlang")[0].split("\nTanlang")[0]
            self.tg.edit(chat, mid, e(old) + f"\n\n<b>{done}</b>")

    def ask_bc(self, chat, uid, _):
        G = self._get(chat, uid, "groups")
        if G is None:
            return
        rows = [[cb_btn("👥 Barcha o'quvchilarga", "a:bcg:all")]]
        rows += [[cb_btn(f"{g['name'][:36]} ({g['students']})", f"a:bcg:{g['id']}")] for g in G[:20]]
        rows.append([cb_btn("⬅️ Menyu", "a:menu")])
        self.tg.send(chat, "📢 Xabarni kimga yuboramiz?", inline(*rows))

    def bc_go(self, chat, uid, _):
        st = self.pop_state(uid)
        if not st or st.get("mode") != "bc_confirm":
            return self.tg.send(chat, "Vaqt o'tib ketdi — qaytadan boshlang.", inline([cb_btn("📢 Xabar yuborish", "a:bc")]))
        r = self._post(chat, uid, "broadcast", {"text": st["text"], "group_id": st.get("gid"), "report_to": chat})
        if r is not None:
            self.tg.send(chat, f"⏳ {r['count']} ta o'quvchiga yuborilmoqda… Tugagach xabar beraman.")

    def bc_cancel(self, chat, uid, _):
        self.pop_state(uid)
        self.tg.send(chat, "Bekor qilindi.", inline([cb_btn("⬅️ Menyu", "a:menu")]))

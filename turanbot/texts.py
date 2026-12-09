"""Matnlar va formatlash."""
from html import escape as e

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
WD = {"1": "Du", "2": "Se", "3": "Chor", "4": "Pay", "5": "Ju", "6": "Sha", "7": "Yak"}
KIND = {"test": ("📝", "Test"), "vazifa": ("🏠", "Uyga vazifa"), "dars": ("📖", "Darslik")}

# pastki menyu tugmalari
B_APP = "📚 Kabinet"
B_BAL = "💰 Balans"
B_TASKS = "📝 Vazifalar"
B_SCHED = "📅 Jadval"
B_PAY = "🧾 To'lovlar"
B_CONTACT = "📞 Aloqa"


def money(n) -> str:
    return f"{round(float(n or 0)):,}".replace(",", " ")


def month_name(m: str) -> str:
    try:
        y, mo = m.split("-")[:2]
        return f"{MONTHS[int(mo) - 1]} {y}"
    except (ValueError, IndexError):
        return m or ""


def days(d: str) -> str:
    return ", ".join(WD.get(x.strip(), x.strip()) for x in str(d or "").split(",") if x.strip())


def dt(s: str) -> str:
    """'2026-12-12T23:59' → '12.12 23:59'"""
    if not s or len(s) < 16:
        return s or ""
    return f"{s[8:10]}.{s[5:7]} {s[11:16]}"


def dmy(s: str) -> str:
    return f"{s[8:10]}.{s[5:7]}.{s[0:4]}" if s and len(s) >= 10 else (s or "")


def welcome(center: str, name: str) -> str:
    return (f"👋 Assalomu alaykum, <b>{e(name)}</b>!\n\n"
            f"<b>{e(center or 'Turan')}</b> o'quvchilar botiga xush kelibsiz.\n\n"
            "📚 <b>Kabinet</b> — darslar, uyga vazifalar, interaktiv testlar, natijalar va profilingiz.\n"
            "💰 Balans, 🧾 to'lovlar, 📅 dars jadvali va 📝 vazifalarni shu yerning o'zida ham ko'rasiz.\n\n"
            "Yangi vazifa yoki test kelsa, natijangiz chiqsa — shu botga xabar keladi.")


NOT_REGISTERED = ("Siz hali ro'yxatdan o'tmagansiz.\n\n"
                  "Pastdagi <b>📚 Kabinetni ochish</b> tugmasini bosing, ma'lumotlaringizni yuboring — "
                  "ustozingiz tasdiqlagach, hammasi ochiladi.")
PENDING = ("⏳ Arizangiz ustozingizga yuborilgan va ko'rib chiqilmoqda.\n"
           "Tasdiqlangach, shu yerga xabar keladi.")
REJECTED = ("❗️ Oldingi arizangiz qabul qilinmadi. Kabinetni ochib, ma'lumotlarni tekshirib qayta yuboring "
            "yoki markaz bilan bog'laning.")
CRM_DOWN = "⚠️ Hozir tizim bilan aloqa yo'q. Birozdan so'ng qayta urinib ko'ring."

HELP = ("<b>Buyruqlar</b>\n"
        "/start — bosh menyu\n"
        "/kabinet — o'quvchi kabinetini ochish\n"
        "/balans — joriy oy balansi\n"
        "/vazifalar — bajarilishi kerak bo'lgan vazifa va testlar\n"
        "/natijalar — so'nggi test natijalari\n"
        "/jadval — dars jadvalingiz\n"
        "/tolovlar — to'lovlar tarixi\n"
        "/aloqa — markaz bilan bog'lanish\n"
        "/id — Telegram ID raqamingiz (adminlikka qo'shish uchun)")


def balance(s: dict) -> str:
    b = s.get("balance") or {}
    head = f"💰 <b>Balans</b> · {e(month_name(b.get('month', '')))}\n\n"
    if b.get("debt", 0) > 0:
        body = f"To'lanishi kerak: <b>{money(b['debt'])} so'm</b>"
        if b.get("paid"):
            body += f"\nShu oy to'langan: {money(b['paid'])} so'm"
    elif b.get("advance", 0) > 0:
        body = f"✅ Oldindan to'langan: <b>{money(b['advance'])} so'm</b>"
    else:
        body = "✅ Shu oy uchun qarzingiz yo'q. Rahmat!"
    groups = s.get("groups") or []
    if groups:
        body += "\n\n" + "\n".join(f"• {e(g['name'])}" for g in groups)
    return head + body


def tasks(s: dict) -> str:
    items = s.get("open") or []
    if not items:
        return "🎉 Barcha vazifalar bajarilgan! Yangi vazifa kelsa, xabar beramiz."
    lines = ["📝 <b>Bajarilishi kerak</b>\n"]
    for x in items[:10]:
        ic, name = KIND.get(x.get("kind"), ("📌", ""))
        extra = f" · {x['qcount']} savol" if x.get("qcount") else ""
        due = f"\n   ⏰ {dt(x['end'])} gacha" if x.get("end") else ""
        lines.append(f"{ic} <b>{e(x['title'])}</b>\n   {e(x.get('group', ''))}{extra}{due}")
    return "\n".join(lines)


def results(s: dict) -> str:
    items = s.get("results") or []
    if not items:
        return "Hali test natijalari yo'q."
    medal = {5: "🏆", 4: "👍", 3: "🙂", 2: "📚"}
    return "📊 <b>So'nggi natijalar</b>\n\n" + "\n".join(
        f"{medal.get(x['grade'], '•')} {e(x['title'])} — <b>{x['pct']}%</b> · baho {x['grade']}" for x in items)


def schedule(s: dict) -> str:
    groups = s.get("groups") or []
    if not groups:
        return "Siz hali guruhga qo'shilmagansiz."
    out = []
    for g in groups:
        parts = [p for p in (days(g.get("days")), g.get("time"), g.get("room")) if p]
        out.append(f"<b>{e(g['name'])}</b>\n   {e(' · '.join(parts)) or 'jadval belgilanmagan'}"
                   + (f"\n   👨‍🏫 {e(g['teacher'])}" if g.get("teacher") else ""))
    return "📅 <b>Dars jadvali</b>\n\n" + "\n\n".join(out)


def payments(p: dict) -> str:
    pays = p.get("payments") or []
    months = p.get("months") or []
    out = ["🧾 <b>To'lovlar</b>"]
    if months:
        out.append("")
        for m in months[:4]:
            if m.get("frozen"):
                st = "❄️ muzlatilgan"
            elif m.get("debt", 0) > 0:
                st = f"⏳ qoldi {money(m['debt'])}" if m.get("paid") else f"❗️ {money(m['due'])} so'm"
            else:
                st = "✅ to'langan"
            out.append(f"{e(month_name(m['month']))}: {st}")
    out.append("")
    if pays:
        out.append("<b>So'nggi to'lovlar</b>")
        for x in pays[:8]:
            out.append(f"• {dmy(x['date'])} — <b>{money(x['amount'])}</b> so'm ({e(month_name(x['month']))}, {e(x.get('method') or '')})")
        out.append("\nCheklarni kabinetdagi «To'lov» bo'limidan PDF qilib yuklab olasiz.")
    else:
        out.append("Hali to'lov qilinmagan.")
    return "\n".join(out)


def contact(c: dict) -> str:
    out = [f"📞 <b>{e(c.get('name') or 'Markaz')}</b>\n"]
    if c.get("phone"):
        out.append(f"Telefon: {e(c['phone'])}")
    if c.get("telegram"):
        out.append(f"Telegram: {e(c['telegram'])}")
    if c.get("address"):
        out.append(f"Manzil: {e(c['address'])}")
    if len(out) == 1:
        out.append("Aloqa ma'lumotlari hali kiritilmagan.")
    return "\n".join(out)

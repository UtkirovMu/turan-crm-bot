# Turan CRM — Telegram bot (Python)

O'quvchilar uchun Telegram bot. U [turan-crm](https://github.com/UtkirovMu/turan-crm) tizimi (`https://crm.turan.com.uz`) bilan ishlaydi.

## Bot nima qiladi

- `/start` — salomlashadi, pastki menyuni va **📚 Kabinet** tugmasini chiqaradi. Kabinet (`https://crm.turan.com.uz/talaba`) Telegram ichida ochiladi.
- **💰 Balans** — joriy oy uchun qarz yoki oldindan to'langan summa.
- **📝 Vazifalar** — bajarilishi kerak bo'lgan test va vazifalar. Har biri tugma: bosilsa, shu vazifa kabinetda ochiladi.
- **📅 Jadval** — guruhlar, dars kunlari, vaqti, xona va ustoz.
- **🧾 To'lovlar** — oylar holati va so'nggi to'lovlar.
- **📞 Aloqa** — markaz telefoni, manzil, xarita va admin. Bularni CRM → Sozlamalar'da kiritasiz.
- `/natijalar` — so'nggi test natijalari va baholar.
- `/id` — chat ID raqami. Guruhda ham ishlaydi: kunlik hisobot boradigan guruh ID'sini olish uchun.
- Ro'yxatdan o'tmagan o'quvchiga kabinetda ro'yxatdan o'tishni taklif qiladi. Arizasi kutilayotgan bo'lsa, shuni aytadi.

Bir qism xabarlarni CRM botning token orqali o'zi yuboradi: yangi vazifa, test natijasi, ariza tasdiqlandi, galochka, yangiliklar. Bu bot esa o'quvchining savollariga javob beradi.

## Qanday ishlaydi

```
O'quvchi ──Telegram──> turan-crm-bot (Python, long polling)
                              │  x-bot-key: BOT_API_KEY
                              ▼
                     crm.turan.com.uz/api/bot/*  (info, hello, summary, payments)
```

- Faqat Python standart kutubxonasi ishlatilgan, `pip install` kerak emas. Python 3.10+.
- Bot ishga tushganda webhook'ni o'chiradi va **long polling** bilan ishlaydi. Shuning uchun bitta token bilan bir vaqtda faqat **bitta** bot nusxasi ishlasin.
- Buyruqlar ro'yxatini va «Kabinet» menyu tugmasini o'zi o'rnatadi.

## Railway'ga joylash

1. Railway'da shu loyihada **New → GitHub Repo → turan-crm-bot**. Railway `Dockerfile` bo'yicha yig'adi.
2. **Variables** bo'limiga:
   | O'zgaruvchi | Qiymat |
   |---|---|
   | `BOT_TOKEN` | BotFather bergan token. CRM Sozlamalaridagi token bilan bir xil bo'lsin |
   | `CRM_URL` | `https://crm.turan.com.uz` |
   | `BOT_API_KEY` | uzun tasodifiy kalit, kamida 16 belgi |
3. **CRM servisi**ning Variables bo'limiga ham xuddi o'sha `BOT_API_KEY` ni va `PUBLIC_URL=https://crm.turan.com.uz` ni qo'shing.
4. Deploy. Logda `Bot: @...` va `Long polling boshlandi` chiqsa, bot ishlayapti.

Tasodifiy kalit yaratish: `python -c "import secrets; print(secrets.token_urlsafe(32))"`

## Kompyuterda ishga tushirish

```bash
cp .env.example .env   # qiymatlarni to'ldiring
export $(grep -v '^#' .env | xargs)
python main.py
```

## Testlar

```bash
python -m unittest discover tests
```

## Tuzilishi

```
main.py               — ishga tushirish
turanbot/config.py    — muhit o'zgaruvchilari
turanbot/telegram.py  — Telegram Bot API mijozi (long polling, tugmalar)
turanbot/crm.py       — CRM API mijozi
turanbot/bot.py       — buyruqlar va menyu
turanbot/texts.py     — matnlar va formatlash
tests/                — testlar (soxta Telegram va CRM bilan)
```

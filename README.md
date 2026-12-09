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

## Admin panel (`/admin`)

Adminlar botda **🛠 Admin panel** tugmasini ko'radi:

- 📊 **Kunlik hisobot** — CRM'dagi umumiy hisobot.
- 📈 **Statistika** — o'quvchilar, bugungi davomat, bugungi va oylik to'lovlar, qarzdorlar, leadlar, kabinetga ulanganlar.
- ⚠️ **Qarzdorlar** — eng katta qarzlar ro'yxati (telefon va guruh bilan).
- 🆕 **Arizalar** — Telegram orqali ro'yxatdan o'tganlar. Bitta tugma bilan guruhga qo'shiladi yoki mavjud o'quvchiga bog'lanadi, rad etiladi. Boshqa guruhga qo'shilish so'rovlari ham shu yerda.
- 🔍 **O'quvchi qidirish** — ism yoki telefon bo'yicha: guruh, ustoz, qarz, oxirgi to'lov, davomat.
- 📢 **Xabar yuborish** — barcha o'quvchilarga yoki bitta guruhga. Yuborishdan oldin matn va necha kishiga borishi ko'rsatiladi.

**Admin qanday qo'shiladi:**
1. Admin botga `/id` yozadi — bot uning Telegram ID raqamini beradi.
2. CRM → Sozlamalar → **«Bot adminlari»** maydoniga shu raqamni yozing (bir nechta bo'lsa vergul bilan) va saqlang.
3. Admin botga `/start` yoki `/admin` yozadi.

Adminlik har bir amalda CRM'da qayta tekshiriladi. Ro'yxatdan o'chirilgan odam panelga kira olmaydi.

Kunlik hisobot va yangi lead xabarlari CRM → Sozlamalar → **«Chat ID»** maydonidagi chatlarga keladi. U yerga shaxsiy ID yoki guruh ID'sini qo'yish mumkin: botni guruhga qo'shib, guruhda `/id` yozing.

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
- Ishga tushganda o'z tokenini CRM'ga yuboradi (`/api/bot/sync`). Shu sababli kabinetdagi Telegram tekshiruvi va CRM yuboradigan xabarlar doim aynan shu bot bilan ishlaydi — CRM Sozlamalarida tokenni qo'lda kiritish shart emas.

## Muammo bo'lsa

Botga `/id` yozing. Javobda Telegram ID'ingiz, CRM bilan aloqa holati va adminligingiz ko'rinadi.
- **CRM aloqasi ❌** — Railway'da ikkala servisdagi `BOT_API_KEY` bir xil emas yoki `CRM_URL` noto'g'ri. CRM servisi yangi versiyaga deploy qilinganini ham tekshiring.
- **Admin ❌** — ID'ni CRM → Sozlamalar → «Bot adminlari» maydoniga yozib, **Saqlash** ni bosing.
- **Kabinetda «Kirib bo'lmadi»** — xatoning sababi ekranda yoziladi. Bot qayta ishga tushganda token CRM'ga avtomatik yuboriladi.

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

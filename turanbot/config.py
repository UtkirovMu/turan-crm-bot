"""Sozlamalar muhit o'zgaruvchilaridan (Railway → Variables) o'qiladi."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    bot_token: str
    crm_url: str
    bot_api_key: str
    telegram_api: str = "https://api.telegram.org"
    workers: int = 8

    @property
    def app_url(self) -> str:
        return self.crm_url + "/talaba"


def load() -> Config:
    token = os.environ.get("BOT_TOKEN", "").strip()
    key = os.environ.get("BOT_API_KEY", "").strip().strip("'\"").strip()
    if not token:
        raise SystemExit("BOT_TOKEN o'rnatilmagan (BotFather bergan token).")
    if len(key) < 16:
        raise SystemExit("BOT_API_KEY o'rnatilmagan yoki 16 belgidan qisqa (CRM'dagi BOT_API_KEY bilan bir xil bo'lishi kerak).")
    return Config(
        bot_token=token,
        crm_url=os.environ.get("CRM_URL", "https://crm.turan.com.uz").strip().rstrip("/"),
        bot_api_key=key,
        telegram_api=os.environ.get("TELEGRAM_API", "https://api.telegram.org").strip().rstrip("/"),
        workers=int(os.environ.get("WORKERS", "8")),
    )

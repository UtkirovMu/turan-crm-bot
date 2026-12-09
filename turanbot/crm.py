"""CRM (crm.turan.com.uz) bilan aloqa: /api/bot/* — BOT_API_KEY bilan himoyalangan."""
import logging
import time
import urllib.parse

from .http import HttpError, request_json

log = logging.getLogger("crm")


class CRMError(Exception):
    pass


class CRM:
    def __init__(self, base: str, key: str):
        self.base = base.rstrip("/") + "/api/bot/"
        self.headers = {"x-bot-key": key}
        self._info = (0.0, None)

    def _req(self, method, path, payload=None, **query):
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        try:
            return request_json(method, url, payload, headers=self.headers, timeout=15)
        except HttpError as e:
            log.warning("CRM %s %s → %s", method, path, e)
            raise CRMError(e.message) from None
        except OSError as e:
            log.warning("CRM ulanmadi: %s", e)
            raise CRMError("CRM bilan aloqa yo'q") from None

    def info(self) -> dict:
        """Markaz ma'lumotlari (5 daqiqa keshlanadi)."""
        ts, data = self._info
        if data is None or time.time() - ts > 300:
            try:
                data = self._req("GET", "info")
                self._info = (time.time(), data)
            except CRMError:
                data = data or {}
        return data

    def hello(self, tg_id, chat_id, username=None) -> dict:
        return self._req("POST", "hello", {"tg_id": str(tg_id), "chat_id": str(chat_id), "username": username or ""})

    def summary(self, tg_id) -> dict:
        return self._req("GET", "summary", tg_id=str(tg_id))

    # ---- admin paneli (Telegram ID CRM Sozlamalaridagi "Bot adminlari" ro'yxatida bo'lishi kerak) ----
    def is_admin(self, tg_id):
        """True / False; CRM bilan aloqa bo'lmasa None."""
        try:
            return bool(self._req("GET", "admin/check", tg_id=str(tg_id)).get("admin"))
        except CRMError:
            return None

    def sync(self, token: str, username: str) -> dict:
        """Bot tokenini CRM'ga yuboradi: kabinet tekshiruvi va CRM xabarlari aynan shu bot bilan ishlaydi."""
        return self._req("POST", "sync", {"token": token, "username": username or ""})

    def admin_get(self, path, tg_id, **query):
        return self._req("GET", "admin/" + path, tg_id=str(tg_id), **query)

    def admin_post(self, path, tg_id, payload: dict):
        return self._req("POST", "admin/" + path, {"tg_id": str(tg_id), **payload})

    def payments(self, tg_id) -> dict:
        return self._req("GET", "payments", tg_id=str(tg_id))

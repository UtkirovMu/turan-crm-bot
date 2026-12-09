"""Telegram Bot API mijozi: long polling, xabar yuborish, tugmalar."""
import logging
import time

from .http import HttpError, request_json

log = logging.getLogger("telegram")


class Telegram:
    def __init__(self, token: str, base: str = "https://api.telegram.org"):
        self._url = f"{base}/bot{token}/"

    def call(self, method: str, http_timeout: float = 15, **params):
        params = {k: v for k, v in params.items() if v is not None}
        for attempt in range(3):
            try:
                j = request_json("POST", self._url + method, params, timeout=http_timeout)
            except HttpError as e:
                if e.status == 429 and attempt < 2:
                    time.sleep(3)
                    continue
                raise
            if not j.get("ok"):
                raise HttpError(400, j.get("description", "Telegram xatosi"))
            return j.get("result")

    def updates(self, offset: int, timeout: int = 50):
        return self.call("getUpdates", http_timeout=timeout + 10, offset=offset, timeout=timeout,
                         allowed_updates=["message", "callback_query"]) or []

    def send(self, chat_id, text: str, markup=None, **kw):
        return self.call("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML",
                         disable_web_page_preview=True, reply_markup=markup, **kw)

    def edit(self, chat_id, message_id, text: str, markup=None):
        try:
            return self.call("editMessageText", chat_id=chat_id, message_id=message_id, text=text,
                             parse_mode="HTML", disable_web_page_preview=True, reply_markup=markup)
        except HttpError as e:
            if "not modified" in e.message:
                return None
            raise

    def answer_callback(self, callback_id: str, text: str = None):
        try:
            self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)
        except HttpError as e:
            log.debug("answerCallbackQuery: %s", e)


# ---- tugma yasovchilar ----
def webapp_btn(text: str, url: str):
    return {"text": text, "web_app": {"url": url}}


def cb_btn(text: str, data: str):
    return {"text": text, "callback_data": data}


def url_btn(text: str, url: str):
    return {"text": text, "url": url}


def inline(*rows):
    return {"inline_keyboard": [list(r) for r in rows if r]}

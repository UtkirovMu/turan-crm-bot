"""Turan CRM Telegram boti — ishga tushirish: python main.py"""
import logging
import os
import signal
import sys

from turanbot.bot import Bot
from turanbot.config import load


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    bot = Bot(load())
    signal.signal(signal.SIGTERM, lambda *_: (bot.stop(), sys.exit(0)))
    try:
        bot.run()
    except KeyboardInterrupt:
        bot.stop()


if __name__ == "__main__":
    main()

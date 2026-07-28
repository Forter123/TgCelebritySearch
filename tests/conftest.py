import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11")
os.environ.setdefault("OPENAI_API_KEY", "sk-test-dummy")
os.environ.setdefault("OPENAI_MODEL", "gpt-5.5")

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage


class FakeMessage:
    def __init__(self, text="", chat_id=1, message_id=1):
        self.text = text
        self.chat = SimpleNamespace(id=chat_id)
        self.message_id = message_id
        self._next_id = message_id + 1
        self.answer = AsyncMock(side_effect=self._answer)
        self.answer_document = AsyncMock()
        self.delete = AsyncMock()
        self.edit_reply_markup = AsyncMock()

    async def _answer(self, *args, **kwargs):
        sent = FakeMessage(chat_id=self.chat.id, message_id=self._next_id)
        self._next_id += 1
        return sent


class FakeCallbackQuery:
    def __init__(self, data, message):
        self.data = data
        self.message = message
        self.answer = AsyncMock()


@pytest.fixture
def new_state():
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


@pytest.fixture
def fake_message():
    return FakeMessage()


@pytest.fixture
def make_callback():
    def _make(data, message=None):
        return FakeCallbackQuery(data, message or FakeMessage())

    return _make

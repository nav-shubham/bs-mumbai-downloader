"""Tests for Telethon message filtering and edition discovery."""

import asyncio
import datetime
from unittest.mock import AsyncMock, MagicMock

from bs_downloader.telegram_client import find_edition


class FakeDocument:
    def __init__(self, size=1024 * 1024, file_name="file.pdf"):
        self.size = size
        attr = MagicMock()
        attr.file_name = file_name
        self.attributes = [attr]


class FakeMessage:
    def __init__(self, msg_id, file_name=None, message="", has_document=True, date=None):
        self.id = msg_id
        self.message = message
        self.date = date or datetime.datetime(2026, 8, 24, 6, 0, 0)
        if has_document:
            self.document = FakeDocument(file_name=file_name or "file.pdf")
            self.file = MagicMock()
            self.file.name = file_name
        else:
            self.document = None
            self.file = None


class FakeAsyncIterator:
    def __init__(self, items):
        self.items = items
        self.index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.index >= len(self.items):
            raise StopAsyncIteration
        item = self.items[self.index]
        self.index += 1
        return item


def test_find_edition_finds_latest():
    async def _test():
        messages = [
            FakeMessage(1, file_name="Other_Paper_Delhi_24-08-2026.pdf"),
            FakeMessage(2, file_name="BS_Delhi_24-08-2026.pdf"),
            FakeMessage(3, file_name="BS_Mumbai_24-08-2026_ext.pdf"),  # Target
            FakeMessage(4, file_name="BS_Mumbai_23-08-2026.pdf"),
        ]

        client = MagicMock()
        client.get_entity = AsyncMock(return_value="fake_channel")
        client.iter_messages = MagicMock(return_value=FakeAsyncIterator(messages))

        match = await find_edition(
            client=client,
            channel_name="fake_channel",
            edition_keyword="mumbai",
            publisher_keyword="bs",
            limit=10,
        )

        assert match is not None
        assert match.normalized_date == "24-08-2026"
        assert match.filename == "BS_Mumbai_24-08-2026_ext.pdf"
        assert match.has_publisher_keyword is True

    asyncio.run(_test())


def test_find_edition_target_date():
    async def _test():
        messages = [
            FakeMessage(1, file_name="BS_Mumbai_24-08-2026.pdf"),
            FakeMessage(2, file_name="BS_Mumbai_23-08-2026.pdf"),
            FakeMessage(3, file_name="BS_Mumbai_22-08-2026.pdf"),  # Target
        ]

        client = MagicMock()
        client.get_entity = AsyncMock(return_value="fake_channel")
        client.iter_messages = MagicMock(return_value=FakeAsyncIterator(messages))

        match = await find_edition(
            client=client,
            channel_name="fake_channel",
            edition_keyword="mumbai",
            publisher_keyword="bs",
            limit=10,
            target_date="22-08-2026",
        )

        assert match is not None
        assert match.normalized_date == "22-08-2026"
        assert match.message.id == 3

    asyncio.run(_test())


def test_find_edition_in_caption():
    async def _test():
        messages = [
            FakeMessage(1, file_name="document.pdf", message="Business Standard Mumbai 24.08.2026 edition"),
        ]

        client = MagicMock()
        client.get_entity = AsyncMock(return_value="fake_channel")
        client.iter_messages = MagicMock(return_value=FakeAsyncIterator(messages))

        match = await find_edition(
            client=client,
            channel_name="fake_channel",
            edition_keyword="mumbai",
            publisher_keyword="bs",
            limit=10,
        )

        assert match is not None
        assert match.normalized_date == "24-08-2026"

    asyncio.run(_test())


def test_find_edition_none_found():
    async def _test():
        messages = [
            FakeMessage(1, file_name="Economic_Times_24-08-2026.pdf"),
            FakeMessage(2, has_document=False, message="Text message"),
        ]

        client = MagicMock()
        client.get_entity = AsyncMock(return_value="fake_channel")
        client.iter_messages = MagicMock(return_value=FakeAsyncIterator(messages))

        match = await find_edition(
            client=client,
            channel_name="fake_channel",
            edition_keyword="mumbai",
            limit=10,
        )

        assert match is None

    asyncio.run(_test())

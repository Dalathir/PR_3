"""Ограничитель одновременных обращений к складу (переборка)."""

import asyncio


class ConcurrencyLimit:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._slots = asyncio.Semaphore(limit)

    async def __aenter__(self) -> "ConcurrencyLimit":
        await self._slots.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        self._slots.release()
        return False

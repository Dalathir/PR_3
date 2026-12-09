"""Автоматический выключатель: временно отключает обращения к складу."""

import asyncio
import time


class BreakerOpen(Exception):
    """Выключатель разомкнут — обращение к складу не выполняется."""


class Breaker:
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(self, error_threshold: int = 3, cooldown_seconds: float = 15.0) -> None:
        self.error_threshold = error_threshold
        self.cooldown_seconds = cooldown_seconds
        self.state = self.CLOSED
        self.error_count = 0
        self.opened_ts = 0.0
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "Breaker":
        async with self._lock:
            now = time.monotonic()
            if self.state == self.OPEN:
                if now - self.opened_ts >= self.cooldown_seconds:
                    # После паузы разрешаем одно пробное обращение.
                    self.state = self.HALF_OPEN
                else:
                    raise BreakerOpen("склад временно отключён (выключатель разомкнут)")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False  # не подавляем исключения

    def mark_success(self) -> None:
        self.state = self.CLOSED
        self.error_count = 0

    def mark_failure(self) -> None:
        if self.state == self.HALF_OPEN:
            # Пробное обращение не удалось — снова размыкаем.
            self.state = self.OPEN
            self.opened_ts = time.monotonic()
            return
        self.error_count += 1
        if self.error_count >= self.error_threshold:
            self.state = self.OPEN
            self.opened_ts = time.monotonic()

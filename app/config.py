"""Конфигурация сервиса заявок. Значения берутся из переменных окружения."""

import os


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw is not None else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw is not None else default


class Config:
    def __init__(self) -> None:
        # Адрес внешнего склада (выносится в настройки клиента).
        self.warehouse_url = os.getenv("WAREHOUSE_URL", "http://localhost:9000")

        # Сколько времени готовы ждать ответа склада.
        self.connect_timeout = _env_float("WAREHOUSE_CONNECT_TIMEOUT", 0.5)
        self.read_timeout = _env_float("WAREHOUSE_READ_TIMEOUT", 4.0)

        # Порог ошибок и пауза автоматического выключателя.
        self.breaker_error_threshold = _env_int("BREAKER_ERROR_THRESHOLD", 3)
        self.breaker_cooldown_seconds = _env_float("BREAKER_COOLDOWN_SECONDS", 15.0)

        # Максимум одновременных обращений к складу.
        self.warehouse_concurrency = _env_int("WAREHOUSE_CONCURRENCY", 5)


config = Config()

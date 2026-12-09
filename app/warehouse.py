"""Клиент внешнего склада и сервис с защитой от сбоев."""

import httpx

from .bulkhead import ConcurrencyLimit
from .circuit_breaker import Breaker


class WarehouseOutage(Exception):
    """Склад не ответил: 503, таймаут или сетевая ошибка."""


class InvalidWarehouseRequest(Exception):
    """Склад вернул 400 — некорректный запрос."""


class StockInfo:
    """Сведения о наличии запчастей."""

    def __init__(self, sku: str, quantity: int, in_stock: bool, known: bool) -> None:
        self.sku = sku
        self.quantity = quantity
        self.in_stock = in_stock  # хватает ли запчастей (если known=True)
        self.known = known        # известен ли артикул складу


class StockClient:
    """HTTP-клиент по контракту внешнего склада (warehouse.openapi.json)."""

    def __init__(self, base_url: str, connect_timeout: float, read_timeout: float) -> None:
        self._http = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=connect_timeout,
                pool=connect_timeout,
            ),
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def check_stock(self, sku: str, quantity: int) -> StockInfo:
        try:
            resp = await self._http.get(
                f"/v1/parts/{sku}/availability", params={"quantity": quantity}
            )
        except httpx.TimeoutException:
            raise WarehouseOutage("склад не ответил вовремя (таймаут)")
        except httpx.RequestError as exc:
            raise WarehouseOutage(f"сетевая ошибка: {exc}")

        if resp.status_code == 200:
            data = resp.json()
            return StockInfo(sku, quantity, in_stock=bool(data.get("available")), known=True)
        if resp.status_code == 404:
            return StockInfo(sku, quantity, in_stock=False, known=False)
        if resp.status_code == 400:
            raise InvalidWarehouseRequest("склад считает запрос некорректным")
        if resp.status_code == 503:
            raise WarehouseOutage("склад временно недоступен")
        raise WarehouseOutage(f"неожиданный ответ склада: {resp.status_code}")


class StockService:
    """Обращение к складу с ограничителем и выключателем."""

    def __init__(self, client: StockClient, limiter: ConcurrencyLimit, breaker: Breaker) -> None:
        self._client = client
        self._limiter = limiter
        self._breaker = breaker

    async def check_stock(self, sku: str, quantity: int) -> StockInfo:
        async with self._limiter:      # 1. Ограничитель: занимаем слот
            async with self._breaker:  # 2. Выключатель: пропускаем обращение?
                try:
                    info = await self._client.check_stock(sku, quantity)
                except WarehouseOutage:
                    self._breaker.mark_failure()
                    raise
                self._breaker.mark_success()
                return info

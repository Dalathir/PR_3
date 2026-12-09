"""Сервис заявок: проверка наличия запчастей и просмотр всех заявок."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .bulkhead import ConcurrencyLimit
from .circuit_breaker import Breaker, BreakerOpen
from .config import config
from .store import allocate_number, order_store
from .warehouse import (
    InvalidWarehouseRequest,
    StockClient,
    StockService,
    WarehouseOutage,
)

app = FastAPI(title="Сервис заявок")

client = StockClient(config.warehouse_url, config.connect_timeout, config.read_timeout)
breaker = Breaker(config.breaker_error_threshold, config.breaker_cooldown_seconds)
limiter = ConcurrencyLimit(config.warehouse_concurrency)
service = StockService(client, limiter, breaker)


class OrderDraft(BaseModel):
    sku: str
    quantity: int


def _compose_order(number: str, sku: str, quantity: int, availability: str, message: str) -> dict:
    return {
        "order_number": number,
        "sku": sku,
        "quantity": quantity,
        "availability": availability,
        "message": message,
    }


@app.post("/v1/orders")
async def place_order(draft: OrderDraft) -> dict:
    """Проверка наличия: создаём заявку и обращаемся к складу."""
    if draft.quantity <= 0:
        raise HTTPException(status_code=400, detail="количество должно быть больше нуля")

    try:
        info = await service.check_stock(draft.sku, draft.quantity)
    except BreakerOpen:
        raise HTTPException(
            status_code=503,
            detail="склад временно отключён (выключатель разомкнут), наличие неизвестно",
        )
    except WarehouseOutage as exc:
        raise HTTPException(status_code=503, detail=f"наличие неизвестно: {exc}")
    except InvalidWarehouseRequest:
        raise HTTPException(status_code=400, detail="склад считает запрос некорректным")

    if not info.known:
        raise HTTPException(status_code=404, detail=f"артикул {draft.sku} не найден")

    availability = "available" if info.in_stock else "unavailable"
    message = "запчастей достаточно" if info.in_stock else "запчастей не хватает"
    order = _compose_order(allocate_number(), draft.sku, draft.quantity, availability, message)
    order_store[order["order_number"]] = order
    return order


@app.get("/v1/orders")
async def list_orders() -> list[dict]:
    """Возвращает список всех заявок."""
    return list(order_store.values())

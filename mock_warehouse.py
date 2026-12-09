"""Заглушка внешнего склада для локальной отладки (в задание не входит).

Режим работы меняется на лету через PUT /mock/state:
  {"delay": 5.0}          — задержка ответа (имитация медленного склада)
  {"unavailable": true}   — склад всегда отвечает 503

Начальное состояние задаётся переменными MOCK_DELAY и MOCK_UNAVAILABLE.
"""

import asyncio
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Mock Склад")

STOCK = {"P-42": 10}

# Текущий режим работы заглушки.
mock_state = {
    "delay": float(os.getenv("MOCK_DELAY", "0")),
    "unavailable": os.getenv("MOCK_UNAVAILABLE") == "1",
}


class StatePatch(BaseModel):
    delay: float | None = None        # задержка ответа в секундах (0 — без задержки)
    unavailable: bool | None = None   # True — склад всегда отвечает 503


@app.get("/mock/state")
async def read_state():
    return dict(mock_state)


@app.put("/mock/state")
async def update_state(patch: StatePatch):
    data = patch.model_dump(exclude_unset=True)
    if "delay" in data and data["delay"] is not None:
        if data["delay"] < 0:
            raise HTTPException(status_code=400, detail="задержка не может быть отрицательной")
        mock_state["delay"] = float(data["delay"])
    if "unavailable" in data and data["unavailable"] is not None:
        mock_state["unavailable"] = bool(data["unavailable"])
    return dict(mock_state)


@app.get("/v1/parts/{sku}/availability")
async def check_availability(sku: str, quantity: int = 0):
    if mock_state["delay"]:
        await asyncio.sleep(mock_state["delay"])

    if mock_state["unavailable"]:
        raise HTTPException(status_code=503, detail="склад временно недоступен")

    if quantity <= 0:
        raise HTTPException(status_code=400, detail="некорректное количество")

    if sku not in STOCK:
        raise HTTPException(status_code=404, detail="артикул не найден")

    return {"sku": sku, "quantity": quantity, "available": quantity <= STOCK[sku]}

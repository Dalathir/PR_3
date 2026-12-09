# Сервис заявок

Сервис заявок защищён от медленного и нестабильного внешнего склада. Реализованы две операции:

- **Проверка наличия запчастей** — `POST /v1/orders` создаёт заявку по артикулу и количеству и обращается к складу.
- **Список заявок** — `GET /v1/orders` возвращает все заявки из памяти.

## Применённые паттерны

| Паттерн | Где в коде | Что делает |
|---|---|---|
| **Timeout** | `app/warehouse.py` (`httpx.Timeout`), настройки в `app/config.py` | Обрывает ожидание ответа склада |
| **Circuit Breaker** | `app/circuit_breaker.py` | После серии сбоев временно отключает склад, затем пробное обращение |
| **Bulkhead** | `app/bulkhead.py` | Ограничивает число одновременных обращений к складу |
| **Fallback** | `app/main.py` | При 503/таймауте возвращает `503` с пояснением «наличие неизвестно» |

## Запуск (Docker)

```bash
docker compose up --build
```

Сервис доступен на http://localhost:8000, заглушка склада — на http://localhost:9000.

## Примеры запросов

```bash
# есть в наличии (P-42, остаток 10)
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"P-42\",\"quantity\":3}"

# не хватает
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"P-42\",\"quantity\":50}"

# неизвестный артикул -> 404
curl -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -d "{\"sku\":\"X-1\",\"quantity\":1}"

# список всех заявок
curl http://localhost:8000/v1/orders
```

## Коды ответа

| Ответ склада | Код сервиса | Результат |
|---|---|---|
| `200` available=true | `200` | `availability="available"` |
| `200` available=false | `200` | `availability="unavailable"` |
| `400` | `400` | некорректный запрос |
| `404` | `404` | неизвестный артикул |
| `503` / таймаут | `503` | наличие неизвестно |

## Проверка сценариев сбоя

Режим заглушки склада меняется на лету через `PUT /mock/state`:

```bash
# склад отвечает медленно (таймаут)
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"delay\": 5}"

# склад недоступен (503)
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"unavailable\": true}"

# вернуть в норму
curl -X PUT http://localhost:9000/mock/state -H "Content-Type: application/json" -d "{\"delay\": 0, \"unavailable\": false}"

# текущее состояние
curl http://localhost:9000/mock/state
```

При `unavailable=true` после трёх ошибок срабатывает Circuit Breaker — сервис сразу возвращает `503`, не ожидая склад.


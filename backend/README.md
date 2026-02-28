# Backend (Mobile API)

Python-сервер для мобильного/Flutter-клиента. Реализует REST-эндпоинты:

- `GET /api/menu` — список продуктов (`id`, `name`, `price`)
- `POST /api/orders` — создать заказ для стола
- `GET /api/orders/recent` — заказы текущей сессии (in-memory)
- `GET /api/orders/{id}` — детали заказа
- `GET /api/orders/{id}/total` — сумма
- `POST /api/orders/{id}/items` — дозаказ
- `POST /api/orders/{id}/pay` — добавить оплату
- `POST /api/orders/{id}/close` — закрыть заказ

## Запуск
- Требуется Python 3.8+
- Перед запуском задайте переменную окружения `IIKO_API_LOGIN`
- Команда запуска: `python3 backend/main.py --serve --port 8000`

## Утилиты CLI
- `backend/add_order.py` — добавить позиции в существующий заказ
- `backend/pay_order.py` — добавить оплаты
- `backend/close_order.py` — закрыть заказ

## Примечания
- Состояние `recent` хранится в памяти процесса и очищается при рестарте
- CORS включен

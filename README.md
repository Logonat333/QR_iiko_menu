# iiko QR / Table Order Demo

Демо-проект для сценария заказа в зале через iiko API: просмотр меню, создание заказа по столу, дозаказ, оплата и закрытие.

Проект состоит из:
- backend API на Python (`backend/`)
- оберток над iiko API (`PO/iiko/`)
- Flutter-клиента (`frontend/designs/design-1/`)
- двух админ-панелей (`admin-main/`, `admin-client/`)

## Для чего этот проект
- Проверить end-to-end поток заказа для dine-in сценария.
- Использовать как базу для собственной интеграции с iiko.
- Быстро поднять локальный стенд для тестов UI и API.

## Архитектура
- `backend/main.py` — мобильный API (`/api/menu`, `/api/orders/*`, `/api/commands/*`)
- `PO/iiko/*` — работа с внешним iiko API (авторизация, меню, заказы, оплаты)
- `frontend/designs/design-1/` — Flutter UI (вкладки: Главная, Меню, Корзина, Профиль)
- `admin-main/backend/main.py` — Admin API + статика админок
- `admin-client/` — редактирование контента (новости/баннеры)

## Быстрый старт
1. Установите Python 3.8+.
2. Создайте локальный `.env` на основе `.env.example`.
3. Задайте минимум переменную `IIKO_API_LOGIN`.
4. Запустите backend:
   - `python3 backend/main.py --serve --port 8000`
5. (Опционально) запустите backend админки:
   - `python3 admin-main/backend/main.py --port 8100`
6. Flutter-клиент:
   - перейдите в `frontend/designs/design-1/`
   - `flutter pub get`
   - `flutter run --dart-define=API_BASE=http://localhost:8000 --dart-define=TABLE=1`

## Основные эндпоинты backend
- `GET /api/menu`
- `POST /api/orders`
- `GET /api/orders/recent`
- `GET /api/orders/{id}`
- `GET /api/orders/{id}/total`
- `POST /api/orders/{id}/items`
- `POST /api/orders/{id}/pay`
- `POST /api/orders/{id}/close`
- `GET /api/commands/{correlationId}/status`

## Переменные окружения
Ключевые переменные:
- `IIKO_API_LOGIN` — обязательная для доступа к iiko API
- `IIKO_API_BASE` — URL API (по умолчанию `https://api-ru.iiko.services`)
- `ADMIN_TOKEN` — токен доступа к админским эндпоинтам
- `ORG_DELETE_SECRET` — секрет для удаления организации
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DB`

Пример смотрите в `.env.example`.

## Подготовка к публичному GitHub
Перед публикацией проверьте:
1. В репозитории нет реальных токенов, ключей, паролей и `.env` файлов.
2. В `.env.example` только плейсхолдеры, без рабочих значений.
3. Не закоммичены служебные артефакты (`.dart_tool`, `node_modules`, дампы БД, логи).
4. Все секреты задаются только через переменные окружения/секреты CI.
5. При необходимости выполнена ротация ключей, которые могли использоваться ранее.

## Структура репозитория
- `backend/` — API для клиентского приложения
- `PO/iiko/` — интеграция с iiko API
- `frontend/` — Flutter фронтенд
- `admin-main/` — главная админка и ее backend
- `admin-client/` — клиентская админка
- `Organization/` — SQL/служебные материалы по организациям

## Ограничения демо
- Список recent-заказов хранится в памяти процесса.
- Есть dev fallback для SSL в HTTP-клиенте (для production лучше отключить).
- Проект ориентирован на локальную/тестовую среду и требует доработок перед production.

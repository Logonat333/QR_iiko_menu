# Главная админ-панель

Веб-интерфейс (HTML/JS) и Python-сервер для управления организациями и контентом.

## Файлы
- `index.html` — UI с левой навигацией
- `main.js` — логика (создание/список/удаление организаций)
- `styles.css` — стили
- `backend/main.py` — сервер Admin API + раздача статики `/admin-main`, `/admin-client`

## Запуск сервера
- Требуется Python 3.8+, MySQL и `pymysql`
- Переменные окружения:
  - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DB`
  - `ORG_DELETE_SECRET` (задайте сложное значение)
  - `ADMIN_TOKEN` (задайте сложное значение)
- Команда: `python3 admin-main/backend/main.py --port 8100`

После запуска:
- Главная админка: `http://localhost:8100/admin-main`
- Админка клиента: ссылка формируется из списка организаций

## Эндпоинты
- `GET  /api/admin/organizations` — список организаций
- `POST /api/admin/organizations` — создать организацию `{ name }`
- `DELETE /api/admin/organizations/{id}` — удалить (body `{ secret }`)
- `GET  /api/content/{org}/main` — получить контент
- `POST /api/content/{org}/main` — сохранить (`X-Admin-Token`)

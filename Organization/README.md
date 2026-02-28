# Organization

В этой папке логически группируются материалы по организациям (справка, SQL‑схемы, миграции и т.п.).

Основные объекты хранятся в MySQL в таблице `organizations` (создаётся автоматически при старте админ‑сервера):

Поле | Описание
--- | ---
`id` BIGINT PK | Идентификатор
`name` VARCHAR UNIQUE | Название
`slug` VARCHAR UNIQUE | Веб‑слаг
`created_at` TIMESTAMP | Дата создания
`deleted_at` TIMESTAMP NULL | Признак удаления

SQL‑схема: `Organization/schema.sql`.

Контент главной страницы по организациям хранится в файловой системе:
- `admin-main/backend/content/orgs/<slug>/main.json`

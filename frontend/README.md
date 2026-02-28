# Frontend

Варианты дизайна фронтенда хранятся в подпапке `designs/`.

- Текущий дизайн: `designs/design-1` (Flutter)

## Запуск дизайна 1 (Flutter)
- Требования: Flutter 3.22+
- Переход в проект: `cd frontend/designs/design-1`
- Зависимости: `flutter pub get`
- Если нет платформ (web/ios/android): `flutter create .`
- Запуск:
  - Web/Chrome: `flutter run -d chrome --dart-define=API_BASE=http://localhost:8000 --dart-define=TABLE=1`
  - iOS Simulator: `flutter run --dart-define=API_BASE=http://localhost:8000 --dart-define=TABLE=1`
  - Android Emulator: `flutter run -d emulator-5554 --dart-define=API_BASE=http://10.0.2.2:8000 --dart-define=TABLE=1`

Параметры:
- `API_BASE` — адрес Mobile API (по умолчанию http://localhost:8000)
- `TABLE` — номер столика (строкой)

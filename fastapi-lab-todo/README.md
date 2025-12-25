# лб №7: TODO List API

## Описание
FastAPI приложение для управления задачами с Docker-упаковкой и тестами.

## структура проекта
- `app/app_orm.py` — основное приложение FastAPI
- `app/database.py` — настройка базы данных
- `tests/` — автоматические тесты API
- `requirements.txt` — зависимости Python
- `Dockerfile` — конфигурация Docker-образа

## локальный запуск
```bash
# Установка зависимостей
pip install -r requirements.txt

# запуск приложения
python -m uvicorn app.app_orm:app --reload

# Открыть в браузере: http://127.0.0.1:8000/docs
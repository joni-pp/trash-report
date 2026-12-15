# Trash Report

Учебная информационная система для регистрации проблемных мест с мусорными контейнерами.

## Стек

- Python 3.11+
- FastAPI
- Uvicorn
- PostgreSQL
- SQLAlchemy
- HTML/CSS/JavaScript
- Leaflet + OpenStreetMap
- Pillow

## Запуск

1. Создать виртуальное окружение: python -m venv .venv
2. Активировать его.
3. Установить зависимости: pip install -r requirements.txt
4. Запустить сервер: uvicorn backend.main:app --reload

После запуска:

- http://127.0.0.1:8000/ — главная страница;
- http://127.0.0.1:8000/admin — административная страница;
- http://127.0.0.1:8000/docs — Swagger-документация FastAPI;
- http://127.0.0.1:8000/health — проверка работоспособности API.

## Статус

- Блок 1 — базовая архитектура проекта.
- Блок 2 — рабочий FastAPI-сервер, раздача frontend, административная страница и проверка API.
- Блок 3 — PostgreSQL и SQLAlchemy.

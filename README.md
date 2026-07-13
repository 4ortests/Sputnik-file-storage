# README

> С первого взгляда на исходный код backend задания видно, что он написан нейросетью. Подробности, исправления и принятые решения готов объяснить на собеседовании.

Для удобства проверки проекта тестовые `.env`-файлы намеренно оставлены в репозитории.

## Запуск проекта

Соберите и запустите проект командой:

```bash
docker compose -f docker-compose.dev.yml up --build
docker exec -it backend alembic upgrade head
```

После запуска и применения миграций будут доступны:

- **Frontend:** http://localhost:3000/test
- **Backend (Swagger/OpenAPI):** http://localhost:8000/docs

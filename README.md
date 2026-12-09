# Расписание Ивантеевского филиала Московского Политеха

```sh
docker compose up --build
```

Команда запускает оба сервиса.

- Vue — [http://localhost:8081](http://localhost:8081).
- FastAPI — [http://localhost:8000/docs](http://localhost:8000/docs).

Фронтенд отправляет запросы на свой адрес, а Nginx передаёт их в FastAPI через внутреннюю сеть Compose. Снимок расписания хранится в Docker-томе. Внешние порты можно задать при запуске, например `WEB_PORT=8082 API_PORT=8001 docker compose up --build`.

Для офлайн-демо запустите `SCHEDULE_OFFLINE=1 docker compose up --build`. Если том пуст, API импортирует локальные PDF при запуске. Для проверки введите группу `261-12` и дату `28.09.2026`.

Для разработки без Docker запустите [FastAPI из каталога api](api/README.md) и выполните `npm ci && npm run dev` в каталоге `web`. Vite проксирует запросы к локальному FastAPI.

## Render

Файл `render.yaml` описывает один веб-сервис. Docker собирает Vue, а FastAPI отдаёт интерфейс и API с одного адреса. Render проверяет `/api/health`. На бесплатном тарифе снимок расписания хранится до перезапуска экземпляра.

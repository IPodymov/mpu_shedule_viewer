# Расписание Ивантеевского филиала Московского Политеха

```sh
docker compose up --build
```

Фронтенд доступен по адресу [http://localhost:8080](http://localhost:8080). Запросы к `/api/` Nginx передаёт в FastAPI через внутреннюю сеть Compose. Снимок расписания хранится в Docker-томе.

Для офлайн-демо запустите `SCHEDULE_OFFLINE=1 docker compose up --build`. Если том пуст, API импортирует локальные PDF при запуске. Для проверки введите группу `261-12` и дату `28.09.2026`.

Для разработки без Docker запустите [FastAPI из каталога api](api/README.md) и выполните `npm ci && npm run dev` в каталоге `web`. Vite проксирует запросы к локальному FastAPI.

# Основа проекта

Прототип основан на [ckan/ckan-docker, ревизия 7dcd4c1f3da14c9701870980d483d1d3de93d98c](https://github.com/ckan/ckan-docker/tree/7dcd4c1f3da14c9701870980d483d1d3de93d98c). Использованы основной docker-compose.yml и скрипт postgresql/docker-entrypoint-initdb.d/10_create_ckandb.sh. Скрипт инициализации PostgreSQL включён в каталог db.

Исходный проект © 2006–2023 Open Knowledge Foundation and contributors. Лицензия GNU AGPL v3.0, текст в [LICENSE](LICENSE). Локальная адаптация от 13 декабря 2026 года распространяется на тех же условиях.

## Изменения

- В compose.yaml оставлены CKAN, PostgreSQL, Redis и Solr. Используются исходная схема сетей для сервисов и отдельные тома PostgreSQL, FileStore и Solr.
- Локальный HTTP доступен на 127.0.0.1:5000. Nginx и публичный HTTPS в локальный проект не включены. Контейнеры не настроены на автоматический запуск при старте ноутбука.
- Стандартные готовые образы заменяют шаги сборки. Первый сценарий инициализации БД смонтирован для чтения. Дополнительные базы для DataStore и модульных тестов не создаются.
- Включены envvars, image_view и text_view. Для небольшого учебного файла выбран предел 20 МБ. Проверка готовности CKAN использует curl, который включён в базовый образ 2.12.1.
- Начальные теги образов — ckan/ckan-base:2.12.1, ckan/ckan-solr:2.12-solr9, postgres:16-alpine, redis:7.4-alpine. При первом запуске start.py сохраняет конкретные digest для всех четырёх образов. До этого шага теги могут измениться. Включите compose.override.yaml в передаваемую версию.
- Скрипт seed.py инициализирует роль редактора и организацию. Повторный запуск после создания .bootstrapped только проверяет их. Метаданные вводятся в браузере.

## Проверка происхождения

Если каталог распакован в корень клона, следующие команды из ckan-local позволяют увидеть изменения. diff возвращает код 1 при наличии различий.

```bash
git -C .. show 7dcd4c1f3da14c9701870980d483d1d3de93d98c:docker-compose.yml | diff -u - compose.yaml
git -C .. show 7dcd4c1f3da14c9701870980d483d1d3de93d98c:postgresql/docker-entrypoint-initdb.d/10_create_ckandb.sh | diff -u - db/10_create_ckandb.sh
```

## Документация

- [Образы CKAN](https://github.com/ckan/ckan-docker-base)
- [Образы Solr](https://github.com/ckan/ckan-solr)
- [FileStore](https://docs.ckan.org/en/2.12/maintaining/filestore.html)
- [Работа с датасетами](https://docs.ckan.org/en/2.12/user-guide.html)
- [Дополнительный файл Docker Compose](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)

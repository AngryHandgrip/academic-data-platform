#!/usr/bin/env python3
"""Локальный запуск CKAN. Нужны Python 3.10+ и Docker Compose v2 или новее."""
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
PROJECT = "spbu-ckan-local"
URL = "http://127.0.0.1:5000"
SERVICES = {"db", "ckan", "solr", "redis"}
LOCK = Path("compose.override.yaml")
ENV = Path(".env")
STAMP = Path(".bootstrapped")


def call(args, *, capture=False, **kwargs):
    return sp.run(args, text=True, encoding="utf-8", check=True,
                  stdout=sp.PIPE if capture else None, **kwargs).stdout


def docker_cmd():
    if not shutil.which("docker"):
        sys.exit("Docker не найден. Установите docker и docker-compose.")
    if sp.run(["docker", "info"], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0:
        docker = ["docker"]
    else:
        if not shutil.which("sudo"):
            sys.exit("Нет доступа к Docker. Проверьте docker info.")
        print("Проверяю доступ через sudo docker. Пароль запрашивает sudo.", flush=True)
        docker = ["sudo", "docker"]
        call(docker + ["info"], capture=True)
    call(docker + ["compose", "version"])
    return docker


def write_once(path, text, mode):
    # Не оставляем наполовину заполненный файл при прерывании.
    tmp = path.with_name("." + path.name + "-" + secrets.token_hex(6))
    try:
        with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, mode),
                       "w", encoding="utf-8") as file:
            file.write(text)
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def setup_env(docker):
    keys = [line.split("=", 1)[0] for line in Path(".env.example").read_text(
        encoding="utf-8").splitlines() if line and not line.startswith("#")]
    if ENV.is_symlink():
        sys.exit("Ожидался обычный файл .env.")
    vols = call(docker + ["volume", "ls", "-q", "--filter",
                         "label=com.docker.compose.project=" + PROJECT], capture=True).split()
    if not ENV.exists():
        if vols or STAMP.exists():
            sys.exit("Обнаружен старый стенд без .env. Восстановите его исходный .env. Тома сохранены.")
        text = "".join(f"{key}=Az7{secrets.token_hex(24)}\n" for key in keys)
        write_once(ENV, text, 0o600)
        print("Создан приватный .env, пароли остаются на этом компьютере.")
    if STAMP.exists() and not {PROJECT + "_pg_data", PROJECT + "_ckan_storage"}.issubset(vols):
        sys.exit("Нет прежних томов PostgreSQL или FileStore. Проверьте контекст Docker.")
    ENV.chmod(0o600)
    env = dict(line.split("=", 1) for line in ENV.read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#"))
    for key in keys:
        if not re.fullmatch(r"[a-zA-Z0-9]{16,128}", env.get(key, "")):
            sys.exit(f"Проверьте {key} в .env. Нужны 16–128 латинских букв и цифр.")
        os.environ.pop(key, None)
    return env


def validate(compose):
    cfg = json.loads(call(compose + ["config", "--format", "json"], capture=True))
    services = cfg["services"]
    if set(services) != SERVICES or cfg["name"] != PROJECT:
        sys.exit("Неверный проект Compose. Проверьте compose.yaml.")
    ports = [(key, p["host_ip"], str(p["published"]), str(p["target"]))
             for key, s in services.items() for p in s.get("ports", [])]
    if ports != [("ckan", "127.0.0.1", "5000", "5000")]:
        sys.exit("План публикации портов изменён. Запуск остановлен.")
    return {k: v["image"] for k, v in services.items()}


def pin_images(docker, compose):
    base = compose + ["-f", "compose.yaml"]
    images = validate(base)
    if not LOCK.exists():
        if STAMP.exists():
            sys.exit("Восстановите compose.override.yaml с хешами исходных образов.")
        print("Загружаю четыре образа и фиксирую их SHA-256.", flush=True)
        call(base + ["pull"])
        lines = ["# Keep this file with compose.yaml. No credentials.", "services:"]
        for service, image in sorted(images.items()):
            repos = json.loads(call(docker + ["image", "inspect", "--format",
                                              "{{json .RepoDigests}}", image], capture=True))
            name = image.split(":")[0]
            digests = {d.split("@", 1)[1] for d in (repos or []) if "@" in d
                       and d.split("@", 1)[0].removeprefix("docker.io/").removeprefix("library/") == name}
            if len(digests) != 1 or not re.fullmatch(r"sha256:[0-9a-f]{64}", next(iter(digests))):
                sys.exit(f"Не удалось однозначно определить digest для {image}. Проверьте docker image inspect.")
            lines += [f"  {service}:", f"    image: {image}@{next(iter(digests))}"]
        write_once(LOCK, "\n".join(lines) + "\n", 0o644)
    locked = validate(compose)
    for service, image in images.items():
        ref = locked[service]
        if ref.split("@")[0] not in (image, image.split(":")[0]) or not re.search(r"@sha256:[a-f0-9]{64}$", ref):
            sys.exit(f"Для {service} не применился compose.override.yaml. Проверьте версии образов.")


def api_version():
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(10):
        try:
            with http.open(URL + "/api/3/action/status_show", timeout=4) as resp:
                data = json.load(resp)
            if data.get("success"):
                return data["result"]["ckan_version"]
        except (ValueError, KeyError, OSError):
            pass
        time.sleep(2)
    sys.exit("CKAN не ответил по адресу " + URL + ". Проверьте docker compose ps.")


def main():
    os.chdir(ROOT)
    if len(sys.argv) != 1:
        sys.exit("Запуск из каталога проекта: python3 start.py")
    for key in ("COMPOSE_FILE", "COMPOSE_PROFILES", "COMPOSE_ENV_FILES", "COMPOSE_PROJECT_NAME"):
        os.environ.pop(key, None)
    docker = docker_cmd()
    env = setup_env(docker)
    compose = docker + ["compose", "--env-file", ".env", "-p", PROJECT]
    pin_images(docker, compose)
    print("Запускаю CKAN. Инициализация базы может занять несколько минут.", flush=True)
    call(compose + ["up", "-d", "--wait", "--wait-timeout", "360"])
    call(compose + ["ps"])
    version = api_version()
    if version != "2.12.1":
        sys.exit(f"Получен ответ CKAN {version}, ожидалась версия 2.12.1.")
    initial = not STAMP.exists()
    # Только stdin. Пароль студента не попадает в аргументы, логи и env контейнера.
    call(compose + ["exec", "-T", "ckan", "python3", "-c",
                    Path("seed.py").read_text(encoding="utf-8")],
         input=env["STUDENT_PASSWORD"] if initial else "")
    if initial:
        write_once(STAMP, PROJECT + "\n", 0o600)
    print(f"Готово. CKAN {version} — {URL}/user/login")
    print("Логин student. Посмотреть пароль локально можно командой")
    print("grep '^STUDENT_PASSWORD=' .env")
    print("Пример для загрузки — test-data/rooms.csv. Описание — test-data/metadata.md.")


if __name__ == "__main__":
    try:
        main()
    except sp.CalledProcessError as e:
        sys.exit(f"Команда завершилась с кодом {e.returncode}. Проверьте предыдущие сообщения. "
                 "Диагностика — docker compose ps -a. Не публикуйте .env.")
    except (OSError, ValueError, KeyError) as e:
        sys.exit("Ошибка запуска: " + str(e))

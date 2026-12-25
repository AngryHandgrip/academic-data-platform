#!/usr/bin/env python3
"""Сравнить оригинал и файлы, сохранённые вручную из браузера."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / "test-data/rooms.csv"
EXPECTED = (ROOT / "test-data/original.sha256").read_text(encoding="utf-8").split()[0]
OUTPUT = ROOT / "docs/checksums.sha256"


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as resource:
        for chunk in iter(lambda: resource.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check(downloads):
    if len(downloads) not in (1, 2):
        sys.exit("python3 check.py ПУТЬ_ДО [ПУТЬ_ПОСЛЕ]")
    files = [ORIGINAL, *(Path(p).expanduser().resolve() for p in downloads)]
    labels = ["test-data/rooms.csv", "downloads/before/rooms.csv", "downloads/after/rooms.csv"]
    if any(not f.is_file() for f in files):
        sys.exit("Проверьте пути. Нужны существующие файлы CSV.")
    if any(f.samefile(prev) for i, f in enumerate(files) for prev in files[:i]):
        sys.exit("Нужны отдельные файлы. Скачайте каждую копию в свою папку.")
    values = [checksum(f) for f in files]
    # Не сохраняем абсолютные пути пользователя в отчёте.
    report = "".join(f"{h}  {tag}\n" for h, tag in zip(values, labels))
    print(report, end="")
    if values[0] != EXPECTED:
        sys.exit("Изменён исходный CSV. Сравнение остановлено.")
    if any(h != EXPECTED for h in values[1:]):
        sys.exit("SHA-256 не совпадает. Проверьте, скачан ли оригинальный ресурс.")
    if len(files) == 3:
        OUTPUT.write_text(report, encoding="utf-8")
        print("Обе копии совпадают с оригиналом. Отчёт — docs/checksums.sha256")
    else:
        print("Первая копия совпадает. После пересоздания скачайте ресурс ещё раз.")


if __name__ == "__main__":
    check(sys.argv[1:])

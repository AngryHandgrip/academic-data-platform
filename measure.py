#!/usr/bin/env python3
"""Локальный снимок выделенных ресурсов и потребления четырёх сервисов."""
from datetime import datetime
import os
from pathlib import Path
import platform
import subprocess as sp
from start import ROOT, PROJECT, docker_cmd, call


def collect():
    os.chdir(ROOT)
    docker = docker_cmd()
    compose = docker + ["compose", "-p", PROJECT]
    rows = [datetime.now().astimezone().isoformat(timespec="seconds"),
            platform.freedesktop_os_release().get("PRETTY_NAME", "Linux"),
            "Ядро " + platform.release() + " " + platform.machine()]

    def read(cmd):
        return call(cmd, capture=True).strip()

    for cmd in (["version", "--format", "Docker client={{.Client.Version}} server={{.Server.Version}}"],
                ["compose", "version"],
                ["info", "--format", "Docker CPUs={{.NCPU}} RAM_bytes={{.MemTotal}}"]):
        rows.append(read(docker + cmd))
    ids = []
    for svc, directory in (("ckan", "/var/lib/ckan"), ("db", "/var/lib/postgresql/data"),
                           ("solr", "/var/solr"), ("redis", None)):
        cid = read(compose + ["ps", "-q", svc])
        if not cid:
            raise SystemExit(f"Сервис {svc} не запущен. Сначала выполните python3 start.py.")
        ids.append(cid)
        rows.append("\n" + svc + " " + cid[:12])
        rows.append(read(docker + ["inspect", "--format", "RAM_limit_bytes={{.HostConfig.Memory}} "
                                   "NanoCPUs={{.HostConfig.NanoCpus}} CPUQuota={{.HostConfig.CpuQuota}} "
                                   "image={{.Config.Image}}", cid]))
        rows.append(read(docker + ["image", "inspect", "--format", "image_bytes={{.Size}}",
                                   read(docker + ["inspect", "--format", "{{.Image}}", cid])]))
        if directory:
            size = read(docker + ["exec", cid, "du", "-sk", directory]).split()[0]
            rows.append(f"{directory} = {size} KiB")
    rows.append("\n" + read(docker + ["stats", "--no-stream", "--format",
                                      "table {{.Name}}\\t{{.CPUPerc}}\\t{{.MemUsage}}", *ids]))
    rows.extend(["", "Нулевой лимит означает, что отдельный предел контейнера не задан.",
                 "У образов могут быть общие слои. Объёмы образов не суммировать.",
                 "Измерение в один момент времени, без имитации группы пользователей."])
    Path("docs/resources.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("Снимок сохранён в docs/resources.txt")


if __name__ == "__main__":
    try:
        collect()
    except sp.CalledProcessError as e:
        raise SystemExit(f"Замер не завершён, код {e.returncode}. Проверьте docker compose ps.")

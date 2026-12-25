"""Выполняется внутри ckan. Все изменения идут через штатные действия CKAN."""
import os
import sys
from pathlib import Path
from ckan.cli.cli import CtxObject
from ckan import model, logic
from ckan.common import config

admin = os.environ["CKAN_SYSADMIN_NAME"]
login, org_name = "student", "spbu-ml"
password = sys.stdin.read().strip()
bootstrap = bool(password)
app = CtxObject(os.environ["CKAN_INI"]).app._wsgi_app


def action(name, **params):
    return logic.get_action(name)({"user": admin}, params)


with app.test_request_context():
    owner = model.User.get(admin)
    if not owner or not owner.sysadmin or owner.state != "active":
        raise RuntimeError("CKAN не подготовил активного администратора ckan_admin")
    root = Path(config["ckan.storage_path"])
    if root != Path("/var/lib/ckan") or not os.access(root, os.W_OK):
        raise RuntimeError("Проверьте путь FileStore и доступ к тому ckan_storage")
    org = model.Group.get(org_name)
    if not org and bootstrap:
        action("organization_create", name=org_name, title="СПбГУ ML",
               description="Локальная учебная организация")
        org = model.Group.get(org_name)
    if not org or not org.is_organization or org.state != "active":
        raise RuntimeError("Не найдена активная организация spbu-ml")
    student = model.User.get(login)
    if not student and bootstrap:
        action("user_create", name=login, email="student@example.org",
               fullname="Тестовый студент", password=password)
        student = model.User.get(login)
    if not student or student.sysadmin or student.state != "active":
        raise RuntimeError("Ожидался активный пользователь student без прав администратора")

    def membership():
        return model.Session.query(model.Member).filter_by(
            group_id=org.id, table_name="user", table_id=student.id,
            state="active").first()

    role = membership()
    if not role and bootstrap:
        action("organization_member_create", id=org.id, username=login, role="editor")
        role = membership()
    if not role or role.capacity != "editor":
        raise RuntimeError("Для student в spbu-ml требуется роль editor")
    print("OK: ckan_admin, spbu-ml, student (editor), FileStore")

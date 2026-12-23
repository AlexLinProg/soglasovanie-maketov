import io
import re

import pytest

from app import create_app

PDF = b"%PDF-1.4\n%test\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def csrf_from(page):
    return re.search(r'name="csrf" value="([^"]+)"', page).group(1)


class Manager:
    """Тестовый клиент менеджера с короткими методами под частые действия."""

    def __init__(self, client):
        self.c = client

    def csrf(self):
        return csrf_from(self.c.get("/login").get_data(as_text=True))

    def login(self, password="secret", next_url=None):
        url = "/login" + (f"?next={next_url}" if next_url else "")
        return self.c.post(url, data={"password": password, "csrf": self.csrf()})

    def create_order(self, title="Визитки", client="Кафе"):
        r = self.c.post("/orders/new", data={"title": title, "client": client, "csrf": self.csrf()})
        return int(r.headers["Location"].rsplit("/", 1)[1])

    def upload(self, order_id, data=PDF, name="maket.pdf", note=""):
        return self.c.post(
            f"/orders/{order_id}/upload",
            data={"file": (io.BytesIO(data), name), "note": note, "csrf": self.csrf()},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    def page(self, order_id):
        return self.c.get(f"/orders/{order_id}").get_data(as_text=True)

    def token(self, order_id):
        return re.search(r"/m/([\w-]+)", self.page(order_id)).group(1)


class Customer:
    """Заказчик, который открыл ссылку."""

    def __init__(self, client, token):
        self.c = client
        self.token = token

    def page(self):
        return self.c.get(f"/m/{self.token}").get_data(as_text=True)

    def form(self):
        page = self.page()
        version_id = re.search(r'name="version_id" value="(\d+)"', page).group(1)
        return {"csrf": csrf_from(page), "version_id": version_id}

    def approve(self, name="Анна", form=None):
        data = dict(form or self.form(), name=name)
        return self.c.post(f"/m/{self.token}/approve", data=data, follow_redirects=True)

    def changes(self, comment="Телефон крупнее", name="", form=None):
        data = dict(form or self.form(), comment=comment, name=name)
        return self.c.post(f"/m/{self.token}/changes", data=data, follow_redirects=True)


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test",
        "MANAGER_PASSWORD": "secret",
        "DATA_DIR": str(tmp_path),
        "DATABASE": str(tmp_path / "test.db"),
    })


@pytest.fixture
def manager(app):
    m = Manager(app.test_client())
    m.login()
    return m


@pytest.fixture
def order(manager):
    """Заказ с одной загруженной версией: (id, token)."""
    order_id = manager.create_order()
    manager.upload(order_id)
    return order_id, manager.token(order_id)


@pytest.fixture
def customer(app, order):
    return Customer(app.test_client(), order[1])

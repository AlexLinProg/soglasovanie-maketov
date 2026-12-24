import pytest

from app import create_app

from conftest import Manager


def test_without_login_sends_to_login(app):
    r = app.test_client().get("/")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_wrong_password(app):
    m = Manager(app.test_client())
    r = m.login("nope")
    assert "Пароль не подошёл" in r.get_data(as_text=True)
    assert m.c.get("/").status_code == 302


def test_after_login_back_to_page(app):
    r = Manager(app.test_client()).login(next_url="/orders/new")
    assert r.headers["Location"].endswith("/orders/new")


@pytest.mark.parametrize("target", ["//evil.example", "https://evil.example", "/\\evil.example"])
def test_login_does_not_redirect_outside(app, target):
    r = Manager(app.test_client()).login(next_url=target)
    assert r.headers["Location"] == "/"


def test_empty_password_not_allowed(tmp_path):
    with pytest.raises(RuntimeError):
        create_app({"MANAGER_PASSWORD": "", "DATA_DIR": str(tmp_path),
                    "DATABASE": str(tmp_path / "x.db")})


def test_post_without_csrf(app):
    r = app.test_client().post("/login", data={"password": "secret"})
    assert r.status_code == 400


def test_create_order(manager):
    order_id = manager.create_order("Баннер 3x1", "Шиномонтаж")
    assert "Баннер 3x1" in manager.page(order_id)
    index = manager.c.get("/").get_data(as_text=True)
    assert "Шиномонтаж" in index and "нет макета" in index


def test_order_needs_title(manager):
    r = manager.c.post("/orders/new", data={"title": " ", "csrf": manager.csrf()})
    assert "Нужно название заказа" in r.get_data(as_text=True)


def test_unknown_order(manager):
    assert manager.c.get("/orders/999").status_code == 404


def test_versions_are_numbered(manager):
    order_id = manager.create_order()
    assert "Версия 1 загружена" in manager.upload(order_id).get_data(as_text=True)
    assert "Версия 2 загружена" in manager.upload(order_id, note="крупнее").get_data(as_text=True)
    page = manager.page(order_id)
    assert "крупнее" in page


def test_same_version_number_at_once(app, manager, monkeypatch):
    order_id = manager.create_order()
    manager.upload(order_id)
    # имитирую гонку: номер посчитан до того, как соседняя загрузка записалась
    import app.manager as views
    real_get_db = views.get_db

    class StaleMax:
        def __init__(self, db):
            self.db = db

        def execute(self, sql, *args):
            if "MAX(num)" in sql:
                return self.db.execute("SELECT 1")
            return self.db.execute(sql, *args)

        def __getattr__(self, name):
            return getattr(self.db, name)

    monkeypatch.setattr(views, "get_db", lambda: StaleMax(real_get_db()))
    r = manager.upload(order_id)
    assert "Одновременно загрузили" in r.get_data(as_text=True)


def test_upload_without_file(manager):
    order_id = manager.create_order()
    r = manager.c.post(f"/orders/{order_id}/upload", data={"csrf": manager.csrf()},
                       follow_redirects=True)
    assert "Выбери файл" in r.get_data(as_text=True)


def test_search_ignores_case(manager):
    manager.create_order("Вывеска АПТЕКА", "ООО Ромашка")
    manager.create_order("Визитки", "Кафе")
    page = manager.c.get("/?q=аптека").get_data(as_text=True)
    assert "Вывеска АПТЕКА" in page and "Кафе" not in page
    page = manager.c.get("/?q=РОМАШКА").get_data(as_text=True)
    assert "Вывеска АПТЕКА" in page
    assert "Ничего не нашлось" in manager.c.get("/?q=zzz").get_data(as_text=True)


def test_status_filter(manager, order, customer):
    manager.create_order("Без макета", "Кто-то")
    customer.approve()
    page = manager.c.get("/?status=approved").get_data(as_text=True)
    assert "Визитки" in page and "Без макета" not in page
    page = manager.c.get("/?status=none").get_data(as_text=True)
    assert "Без макета" in page and "Визитки" not in page


def test_download_approved_file(manager, order, customer):
    customer.approve("Анна")
    page = manager.page(order[0])
    assert "В печать: версия 1" in page and "Анна" in page
    r = manager.c.get("/versions/1/file?download=1")
    assert r.status_code == 200
    assert r.headers["Content-Disposition"].startswith("attachment")


def test_client_link_behind_proxy(tmp_path):
    app = create_app({"MANAGER_PASSWORD": "secret", "SECRET_KEY": "test", "BEHIND_PROXY": True,
                      "DATA_DIR": str(tmp_path), "DATABASE": str(tmp_path / "x.db")})
    m = Manager(app.test_client())
    m.login()
    order_id = m.create_order()
    page = m.c.get(f"/orders/{order_id}", headers={
        "X-Forwarded-Proto": "https", "X-Forwarded-Host": "maket.example.ru"}).get_data(as_text=True)
    assert 'value="https://maket.example.ru/m/' in page


def test_logout(manager):
    manager.c.get("/logout")
    assert manager.c.get("/").status_code == 302

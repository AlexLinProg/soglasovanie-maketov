from conftest import PDF, Customer


def test_unknown_link(app):
    r = app.test_client().get("/m/no-such-token")
    assert r.status_code == 404
    assert "Не нашли" in r.get_data(as_text=True)


def test_client_does_not_get_into_manager(customer):
    assert customer.c.get("/").status_code == 302


def test_order_without_layout(app, manager):
    order_id = manager.create_order()
    page = Customer(app.test_client(), manager.token(order_id)).page()
    assert "Макет ещё не загрузили" in page


def test_client_sees_layout(customer):
    page = customer.page()
    assert "Версия 1" in page and "В печать" in page
    r = customer.c.get(f"/m/{customer.token}/file/1")
    assert r.status_code == 200 and r.data == PDF
    assert customer.c.get(f"/m/{customer.token}/file/2").status_code == 404


def test_approve_needs_name(customer):
    r = customer.approve(name="  ")
    assert "Подпишитесь" in r.get_data(as_text=True)
    # форма осталась, макет не согласован
    assert "Отправить правки" in customer.page()


def test_approve(manager, order, customer):
    r = customer.approve("Анна")
    assert "Макет ушёл в печать" in r.get_data(as_text=True)
    assert "Вы согласовали этот макет" in customer.page()
    page = manager.page(order[0])
    assert "Согласовано" in page and "Анна" in page


def test_approve_twice_saves_once(manager, order, customer):
    form = customer.form()
    customer.approve("Анна", form=form)
    customer.approve("Борис", form=form)
    page = manager.page(order[0])
    assert "Анна" in page and "Борис" not in page


def test_changes_need_comment(customer):
    r = customer.changes(comment="")
    assert "Напишите, что поправить" in r.get_data(as_text=True)


def test_changes(manager, order, customer):
    r = customer.changes("Логотип крупнее")
    assert "Правки отправлены" in r.get_data(as_text=True)
    page = manager.page(order[0])
    assert "Нужны правки" in page and "Логотип крупнее" in page


def test_old_version_can_not_be_approved(manager, order, customer):
    # клиент открыл страницу, а менеджер тем временем загрузил новую версию
    old_form = customer.form()
    manager.upload(order[0], PDF + b"v2")
    r = customer.approve("Анна", form=old_form)
    assert "загрузили новую версию" in r.get_data(as_text=True)
    page = manager.page(order[0])
    assert "approved-box" not in page
    assert page.count("Ждёт ответа") == 2


def test_new_version_after_changes(manager, order, customer):
    customer.changes("Фон светлее")
    manager.upload(order[0], PDF + b"v2", note="Сделал фон светлее")
    page = customer.page()
    assert "Версия 2" in page and "Сделал фон светлее" in page
    assert "Прошлые версии" in page
    customer.approve("Анна")
    assert "В печать: версия 2" in manager.page(order[0])


def test_new_version_after_approve_is_marked(manager, order, customer):
    customer.approve("Анна")
    manager.upload(order[0], PDF + b"v2")
    page = manager.page(order[0])
    assert "В печать: версия 1" in page
    assert "её клиент ещё не согласовал" in page

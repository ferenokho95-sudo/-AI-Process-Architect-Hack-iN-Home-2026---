from streamlit.testing.v1 import AppTest


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_ui_control_context_reset_and_new_process():
    app = AppTest.from_file("app.py").run(timeout=60)
    assert not app.exception
    button(app, "Контрольный To-Be из пакета").click().run(timeout=60)
    assert not app.exception
    assert app.metric[0].value == "248.00"
    assert app.metric[3].value == "520,000.00"
    next(n for n in app.number_input if n.label == "Заявок в месяц").set_value(2000).run(timeout=60)
    assert app.metric[3].value == "1,040,000.00"
    button(app, "Сбросить сценарий").click().run(timeout=60)
    assert app.metric[0].value == "313.00"
    assert app.metric[3].value == "0.00"
    next(s for s in app.selectbox if s.label == "Учебный пример").select("P003").run(timeout=60)
    assert not app.exception
    assert app.metric[0].value == "6.30"
    assert any("Менять не нужно" in i.value for i in app.info)


def test_ui_accept_and_reject():
    app = AppTest.from_file("app.py").run(timeout=60)
    app.button(key="accept_s1").click().run(timeout=60)
    assert not app.exception
    assert float(app.metric[3].value.replace(",", "")) > 0
    app.button(key="reject_s1").click().run(timeout=60)
    assert app.metric[3].value == "0.00"

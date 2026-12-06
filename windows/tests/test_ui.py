import copy

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from app import create_app, MainWindow
from core import demo_process, new_scenario, metrics, save_scenario, load_scenario


def test_desktop_workflow(tmp_path, monkeypatch):
    app = create_app()
    window = MainWindow()
    window.show()
    app.processEvents()
    assert window.stack.currentIndex() == 0
    window.load_demo()
    app.processEvents()
    nodes = [item for item in window.graph.scene().items() if item.data(0)]
    assert len(nodes) == 6 and all(len(node.childItems()) == 4 for node in nodes)
    original = copy.deepcopy(window.scenario["as_is"])
    window.analyze()
    QTest.mouseClick(window.accept_btn, Qt.MouseButton.LeftButton)
    assert window.editor_dirty
    QTest.mouseClick(window.apply_btn, Qt.MouseButton.LeftButton)
    assert metrics(window.scenario["to_be"])["active"] < 68
    assert window.scenario["as_is"] == original
    assert window.mode == "To-Be"
    window.volume.setValue(2000)
    assert window.scenario["volume"] == 2000
    window.select_step("S4")
    assert not window.active.isEnabled()
    assert not window.technology.isEnabled()
    target = tmp_path / "scenario.json"
    save_scenario(target, window.scenario)
    assert load_scenario(target) == window.scenario
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.reset()
    assert window.scenario["to_be"] == original
    assert not window.scenario["edits"]
    assert window.scenario["volume"] == 2000
    window.dirty = False
    window.close()


def test_rejected_edit_does_not_change_metrics(monkeypatch):
    app = create_app()
    window = MainWindow()
    window.set_scenario(new_scenario(demo_process()))
    window.select_step("S2")
    window.technology.setCurrentText("API")
    window.active.setValue(2)
    window.reason.setPlainText("Гипотеза без ручного контроля")
    assert not window.apply_editor()
    assert window.field_errors["review"].text()
    assert window.review.property("invalid")
    assert metrics(window.scenario["to_be"])["active"] == 68
    window.editor_dirty = window.dirty = False
    window.close()


def test_branch_warning_and_keyboard_selection():
    app = create_app()
    window = MainWindow()
    process = demo_process()
    process["steps"][0]["next_steps"] = ["S2", "S3"]
    process["steps"][1]["next_steps"] = ["S4"]
    window.set_scenario(new_scenario(process))
    window.steps_combo.setCurrentIndex(2)
    assert window.current_id == "S3"
    assert "календарная" in window.branch_note.text()
    assert "Сумма" in window.kpi.item(2, 0).text()
    window.close()


def test_navigation_and_persistent_apply_button():
    app = create_app()
    window = MainWindow()
    window.set_scenario(new_scenario(demo_process()))
    window.resize(1120, 780)
    window.show()
    app.processEvents()
    QTest.mouseClick(window.compare_nav, Qt.MouseButton.LeftButton)
    assert window.content_pages.currentIndex() == 1
    assert window.kpi.isVisible()
    QTest.mouseClick(window.map_nav, Qt.MouseButton.LeftButton)
    assert window.content_pages.currentIndex() == 0
    assert window.apply_btn.isVisible()
    window.analyze()
    assert window.inspector_tabs.currentIndex() == 1
    window.accept_recommendation()
    assert window.inspector_tabs.currentIndex() == 0
    assert window.apply_btn.isVisible()
    window.editor_dirty = window.dirty = False
    window.close()


def test_readable_graph_and_inline_reason_error():
    app = create_app()
    window = MainWindow()
    window.set_scenario(new_scenario(demo_process()))
    window.resize(1120, 780)
    window.show()
    app.processEvents()
    window.graph.fit()
    window.graph.zoom(0.5)
    assert window.graph.transform().m11() >= 1
    assert not window.apply_editor()
    app.processEvents()
    assert window.field_errors["reason"].isVisible()
    assert window.reason.hasFocus()
    assert window.reason.property("invalid")
    assert metrics(window.scenario["to_be"])["active"] == 68
    window.reason.setPlainText("Сохранение исходного этапа")
    assert not window.field_errors["reason"].isVisible()
    assert window.apply_editor()
    window.editor_dirty = window.dirty = False
    window.close()


def test_mouse_selection_keeps_cards_alive_and_text_inside():
    app = create_app()
    window = MainWindow()
    window.set_scenario(new_scenario(demo_process()))
    window.show()
    QTest.qWait(50)
    cards = {item.data(0): item for item in window.graph.scene().items() if item.data(0)}
    for key in ("S6", "S1", "S5", "S2", "S6", "S3", "S4"):
        card = cards[key]
        window.graph.ensureVisible(card, 24, 24)
        app.processEvents()
        point = window.graph.mapFromScene(card.sceneBoundingRect().center())
        QTest.mouseClick(window.graph.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        app.processEvents()
        assert window.current_id == key
        assert card.scene() == window.graph.scene()
        for text_item in card.labels:
            assert card.rect().contains(text_item.mapRectToParent(text_item.boundingRect()))
    window.close()

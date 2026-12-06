"""Native Qt desktop application. No web server or browser is used."""
from __future__ import annotations

import copy
import html
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QPointF, QRectF, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QMessageBox, QSplitter, QComboBox, QDoubleSpinBox,
    QFormLayout, QTextEdit, QGroupBox, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsItem, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QStackedWidget, QButtonGroup, QScrollArea, QGraphicsTextItem,
)

from core import (
    TECHNOLOGIES, ValidationError, demo_process, new_scenario, load_scenario,
    save_scenario, edit_step, metrics, recommendations, topological_layers, is_linear,
)

from desktop_ui import BG, SURFACE, INK, MUTED, LINE, ACCENT, GREEN
BLUE = ACCENT


def fmt(value):
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def spin(maximum=1_000_000, decimals=2):
    from PySide6.QtWidgets import QAbstractSpinBox
    widget = QDoubleSpinBox()
    widget.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
    widget.setRange(0, maximum)
    widget.setDecimals(decimals)
    widget.setGroupSeparatorShown(True)
    widget.setKeyboardTracking(False)
    widget.setMinimumHeight(34)
    return widget


def button(label, callback, primary=False):
    result = QPushButton(label)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    result.setMinimumHeight(34)
    if primary:
        result.setObjectName("primary")
    result.clicked.connect(callback)
    return result


class Node(QGraphicsRectItem):
    def __init__(self, step, modified, selected, technology):
        super().__init__(0, 0, 304, 152)
        self.modified = modified
        self.labels = []
        self.setData(0, step["step_id"])
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setPen(QPen(QColor(ACCENT if selected or modified else "#66666b"), 2.5 if selected else 1))
        self.setBrush(QColor("#302218" if modified else "#27272b"))
        self.setSelected(selected)
        title = self._text(step["name"], 11.5, INK, True)
        font_metrics = QFontMetricsF(title.font())
        words = step["name"].split()
        first = []
        while words and font_metrics.horizontalAdvance(" ".join(first + [words[0]])) <= 272:
            first.append(words.pop(0))
        if first and words:
            title.setPlainText(" ".join(first) + "\n" + font_metrics.elidedText(" ".join(words), Qt.TextElideMode.ElideRight, 272))
        title.setPos(16, 16)
        title.setToolTip(step["name"])
        role = self._text(step["role"], 10, MUTED)
        role.setPos(16, 70)
        times = self._text(f"Работа {step['processing_min']:g} мин  ·  Ожидание {step['waiting_min']:g} мин", 10, INK)
        times.setPos(16, 94)
        policy = {"manual_only": "Ручной этап", "human_review": "Проверка человеком", "allow": technology}
        foot = self._text(("Изменён · " if modified else "") + policy[step["automation_policy"]], 10, GREEN if modified else MUTED)
        foot.setPos(16, 122)
        self.setToolTip(f"{step['step_id']} · {step['automation_policy']}\n{technology}\nНажмите, чтобы открыть параметры")

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self.pen())
        painter.setBrush(self.brush())
        painter.drawRoundedRect(self.rect(), 18, 18)

    def _text(self, value, size, color, bold=False):
        item = QGraphicsTextItem(value, self)
        font = QFont("Inter Variable")
        font.setPointSizeF(size)
        font.setBold(bold)
        item.setFont(font)
        item.document().setDocumentMargin(0)
        item.setPlainText(QFontMetricsF(font).elidedText(value, Qt.TextElideMode.ElideRight, 272))
        item.setDefaultTextColor(QColor(color))
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.labels.append(item)
        return item


class ProcessView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.process_state = None
        self.columns = 2
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setBackgroundBrush(QColor(BG))
        self.setMinimumSize(320, 150)
        self.setAccessibleName("Схема процесса. Выберите этап на схеме или в списке справа.")
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def draw_process(self, scenario, mode, selected):
        self.process_state = (scenario, mode, selected)
        self.scene().blockSignals(True)
        self.scene().clear()
        process = scenario["as_is" if mode == "As-Is" else "to_be"]
        layers = topological_layers(process)
        by_id = {s["step_id"]: s for s in process["steps"]}
        original = {s["step_id"]: s for s in scenario["as_is"]["steps"]}
        positions = {}
        self.columns = 2 if self.viewport().width() >= 680 else 1
        if is_linear(process):
            for index, layer in enumerate(layers):
                row, col = divmod(index, self.columns)
                positions[layer[0]] = QPointF((col if row % 2 == 0 else self.columns - 1 - col) * 344, row * 176)
        else:
            for row, layer in enumerate(layers):
                for col, key in enumerate(layer):
                    positions[key] = QPointF((col - (len(layer) - 1) / 2) * 344, row * 176)
        for step in process["steps"]:
            for target_id in step["next_steps"]:
                origin, destination = positions[step["step_id"]], positions[target_id]
                horizontal = origin.y() == destination.y()
                direction = 1 if destination.x() > origin.x() else -1
                source = origin + (QPointF(304 if direction == 1 else 0, 76) if horizontal else QPointF(152, 152))
                target = destination + (QPointF(0 if direction == 1 else 304, 76) if horizontal else QPointF(152, 0))
                path = QPainterPath(source)
                if horizontal:
                    path.lineTo(target)
                    arrow_points = [target, target + QPointF(-direction * 8, -4), target + QPointF(-direction * 8, 4)]
                else:
                    middle = (source.y() + target.y()) / 2
                    path.cubicTo(QPointF(source.x(), middle), QPointF(target.x(), middle), target)
                    arrow_points = [target, target + QPointF(-4, -8), target + QPointF(4, -8)]
                self.scene().addPath(path, QPen(QColor("#8b8b90"), 1.5))
                arrow = QPolygonF(arrow_points)
                self.scene().addPolygon(arrow, QPen(QColor("#8b8b90")), QColor("#8b8b90"))
        for key, position in positions.items():
            step = by_id[key]
            changed = mode == "To-Be" and (step != original[key] or key in scenario["edits"])
            tech = scenario["edits"].get(key, {}).get("technology", "Вручную") if mode == "To-Be" else "Исходный этап"
            node = Node(step, changed, key == selected, tech)
            node.setPos(position)
            self.scene().addItem(node)
        self.scene().setSceneRect(self.scene().itemsBoundingRect().adjusted(-20, -20, 20, 20))
        self.scene().blockSignals(False)

    def drawBackground(self, painter, rect):
        from desktop_ui import draw_bubbles
        painter.fillRect(rect, QColor(BG))
        draw_bubbles(painter, self.sceneRect())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        columns = 2 if self.viewport().width() >= 680 else 1
        if self.process_state and columns != self.columns:
            QTimer.singleShot(0, self.relayout)

    def relayout(self):
        columns = 2 if self.viewport().width() >= 680 else 1
        if self.process_state and columns != self.columns:
            self.draw_process(*self.process_state)
            self.fit()

    def fit(self):
        self.resetTransform()
        self.centerOn(self.sceneRect().center())
        if self.sceneRect().height() > self.viewport().height():
            selected = self.scene().selectedItems()
            if selected:
                self.ensureVisible(selected[0], 24, 24)
            else:
                self.verticalScrollBar().setValue(self.verticalScrollBar().minimum())

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
        else:
            super().wheelEvent(event)

    def zoom(self, factor):
        if 1 <= self.transform().m11() * factor <= 2.5:
            self.scale(factor, factor)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.scenario = None
        self.current_id = None
        self.path = None
        self.dirty = False
        self.editor_dirty = False
        self.loading = False
        self.rules = {}
        self.setWindowTitle("AI Process Architect")
        self.resize(1480, 980)
        self.setMinimumSize(1120, 780)
        self.build_ui()
        self.show_empty()

    def build_ui(self):
        from desktop_ui import build_window
        build_window(self, button, spin, ProcessView, TECHNOLOGIES)

    def navigate(self, page):
        self.content_pages.setCurrentIndex(page)
        (self.map_nav if page == 0 else self.compare_nav).setChecked(True)

    @property
    def mode(self):
        return "To-Be" if self.to_button.isChecked() else "As-Is"

    def show_empty(self):
        self.stack.setCurrentIndex(0)
        self.save_btn.setEnabled(False)

    def error(self, message):
        QMessageBox.warning(self, "Проверьте данные", str(message))

    def update_title(self):
        suffix = " *" if self.dirty or self.editor_dirty else ""
        name = self.scenario["as_is"]["name"] + " — " if self.scenario else ""
        self.setWindowTitle(f"{name}AI Process Architect{suffix}")

    def mark_editor(self, *_):
        if not self.loading:
            self.clear_field_errors()
            self.editor_dirty = True
            self.apply_btn.setText("Применить изменения к To-Be")
            self.update_title()

    def confirm_editor(self):
        if not self.editor_dirty:
            return True
        answer = QMessageBox.question(self, "Изменения этапа", "Применить изменения текущего этапа?",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        if answer == QMessageBox.StandardButton.Save:
            return self.apply_editor()
        self.editor_dirty = False
        return True

    def confirm_replace(self):
        if not self.confirm_editor():
            return False
        if not self.dirty:
            return True
        answer = QMessageBox.question(self, "Несохранённый сценарий", "Сохранить сценарий перед продолжением?",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        return self.save() if answer == QMessageBox.StandardButton.Save else True

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Открыть процесс или сценарий", "", "JSON (*.json)")
        if not path:
            return
        try:
            loaded = load_scenario(path)
        except (OSError, ValueError, RecursionError) as exc:
            self.error(exc)
            return
        if self.confirm_replace():
            self.set_scenario(loaded, Path(path))

    def load_demo(self):
        if self.confirm_replace():
            self.set_scenario(new_scenario(demo_process()))
            self.statusBar().showMessage("Загружен синтетический учебный пример. To-Be пока равен As-Is.")

    def set_scenario(self, scenario, path=None):
        self.loading = True
        self.scenario, self.path = scenario, path
        self.rules = {}
        self.dirty = self.editor_dirty = False
        self.volume.setValue(scenario["volume"])
        self.rate.setValue(scenario["rate"])
        self.process_title.setText(scenario["as_is"]["name"])
        self.process_meta.setText(f"{scenario['as_is']['process_id']}  ·  {len(scenario['as_is']['steps'])} этапов  ·  Исходная модель и сценарий")
        self.navigate(0)
        self.steps_combo.clear()
        for step in scenario["as_is"]["steps"]:
            self.steps_combo.addItem(f"{step['step_id']} · {step['name']}", step["step_id"])
        self.current_id = scenario["as_is"]["steps"][0]["step_id"]
        self.loading = False
        self.save_btn.setEnabled(True)
        self.stack.setCurrentIndex(1)
        self.load_editor()
        self.redraw()
        self.update_metrics()
        self.update_title()
        QTimer.singleShot(0, self.graph.fit)

    def save(self):
        if self.scenario is None:
            return False
        if not self.confirm_editor():
            return False
        suggested = str(self.path.with_name(self.path.stem + "-scenario.json")) if self.path else "process-scenario.json"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить сценарий с исходным процессом", suggested, "JSON (*.json)")
        if not path:
            return False
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            save_scenario(path, self.scenario)
        except (OSError, ValueError) as exc:
            self.error(exc)
            return False
        self.path = Path(path)
        self.dirty = False
        self.update_title()
        self.statusBar().showMessage(f"Сценарий сохранён: {path}")
        return True

    def change_mode(self, mode):
        if self.scenario:
            self.redraw()

    def redraw(self):
        self.graph.draw_process(self.scenario, self.mode, self.current_id)
        selected = self.graph.scene().selectedItems()
        if selected:
            self.graph.ensureVisible(selected[0], 24, 24)

    def node_selected(self):
        selected = self.graph.scene().selectedItems()
        if selected:
            key = selected[0].data(0)
            QTimer.singleShot(0, lambda selected_key=key: self.select_step(selected_key))

    def combo_selected(self, index):
        if not self.loading and self.scenario and index >= 0:
            self.select_step(self.steps_combo.itemData(index))

    def select_step(self, key):
        if key == self.current_id:
            return
        if not self.confirm_editor():
            self.loading = True
            self.steps_combo.setCurrentIndex(self.steps_combo.findData(self.current_id))
            self.loading = False
            self.refresh_selection()
            return
        self.current_id = key
        self.loading = True
        self.steps_combo.setCurrentIndex(self.steps_combo.findData(key))
        self.loading = False
        self.load_editor()
        self.refresh_selection()

    def refresh_selection(self):
        scene = self.graph.scene()
        scene.blockSignals(True)
        for item in scene.items():
            if isinstance(item, Node):
                selected = item.data(0) == self.current_id
                item.setSelected(selected)
                item.setPen(QPen(QColor(ACCENT if selected or item.modified else "#66666b"), 2.5 if selected else 1))
                item.update()
                if selected:
                    self.graph.ensureVisible(item, 24, 24)
        scene.blockSignals(False)
        if self.graph.process_state:
            scenario, mode, _ = self.graph.process_state
            self.graph.process_state = (scenario, mode, self.current_id)

    def load_editor(self):
        self.loading = True
        self.clear_field_errors()
        old = next(s for s in self.scenario["as_is"]["steps"] if s["step_id"] == self.current_id)
        new = next(s for s in self.scenario["to_be"]["steps"] if s["step_id"] == self.current_id)
        edit = self.scenario["edits"].get(self.current_id, {})
        self.active.setValue(new["processing_min"])
        self.waiting.setValue(new["waiting_min"])
        self.factor.setValue(new["processing_min"] / old["processing_min"] if old["processing_min"] else 1)
        self.factor.setEnabled(old["processing_min"] > 0 and old["automation_policy"] != "manual_only")
        self.active.setEnabled(old["automation_policy"] != "manual_only")
        self.technology.setCurrentText(edit.get("technology", "Вручную"))
        self.technology.setEnabled(old["automation_policy"] != "manual_only")
        self.review.setValue(edit.get("review_min", 0))
        self.review_method.setPlainText(edit.get("review_method", ""))
        self.reason.setPlainText(edit.get("reason", ""))
        policies = {"allow": "Автоматизация разрешена при обосновании.",
                    "human_review": "Обязательны ручная проверка и учёт её времени при автоматизации.",
                    "manual_only": "Ручной этап: технология и активное время зафиксированы. Ожидание можно менять по отдельной гипотезе."}
        self.policy_label.setText(f"{old['role']}\n{policies[old['automation_policy']]}\nAs-Is: работа {old['processing_min']:g}, ожидание {old['waiting_min']:g} мин")
        self.editor_dirty = False
        self.apply_btn.setText("Применить к To-Be")
        self.loading = False
        self.show_recommendation()
        self.update_title()

    def active_changed(self):
        if self.loading or not self.scenario:
            return
        old = next(s for s in self.scenario["as_is"]["steps"] if s["step_id"] == self.current_id)
        self.factor.blockSignals(True)
        self.factor.setValue(self.active.value() / old["processing_min"] if old["processing_min"] else 1)
        self.factor.blockSignals(False)

    def factor_changed(self):
        if self.loading or not self.scenario:
            return
        old = next(s for s in self.scenario["as_is"]["steps"] if s["step_id"] == self.current_id)
        self.active.blockSignals(True)
        self.active.setValue(round(old["processing_min"] * self.factor.value(), 2))
        self.active.blockSignals(False)

    def apply_editor(self):
        if not self.scenario:
            return False
        try:
            edit_step(self.scenario, self.current_id, self.active.value(), self.waiting.value(),
                      self.technology.currentText(), self.review.value(), self.review_method.toPlainText(), self.reason.toPlainText())
        except ValidationError as exc:
            self.show_field_error(exc)
            return False
        self.editor_dirty = False
        self.dirty = True
        self.apply_btn.setText("Применить к To-Be")
        self.to_button.setChecked(True)
        self.redraw()
        self.update_metrics()
        self.update_title()
        self.statusBar().showMessage("Изменения применены к To-Be. As-Is сохранён. Для записи в файл нажмите «Сохранить сценарий».")
        return True

    def clear_field_errors(self):
        for key, message in self.field_errors.items():
            message.hide()
            widget = self.editor_fields[key]
            widget.setProperty("invalid", False)
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def show_field_error(self, error):
        key = error.field if error.field in self.field_errors else "reason"
        self.inspector_tabs.setCurrentIndex(0)
        self.clear_field_errors()
        self.field_errors[key].setText(str(error))
        self.field_errors[key].show()
        widget = self.editor_fields[key]
        widget.setProperty("invalid", True)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.setFocus()
        QTimer.singleShot(0, lambda: self.editor_scroll.ensureWidgetVisible(self.field_errors[key], 12, 16))

    def assumptions_changed(self):
        if self.loading or not self.scenario:
            return
        self.scenario["volume"], self.scenario["rate"] = self.volume.value(), self.rate.value()
        self.dirty = True
        self.update_metrics()
        self.update_title()

    def update_metrics(self):
        a = metrics(self.scenario["as_is"], self.scenario["volume"], self.scenario["rate"])
        b = metrics(self.scenario["to_be"], self.scenario["volume"], self.scenario["rate"])
        linear = is_linear(self.scenario["as_is"])
        rows = [("active", "Активная работа, мин / операцию"), ("waiting", "Ожидание, мин / операцию"),
                ("cycle", "Цикл, мин / операцию" if linear else "Сумма времён этапов, мин"),
                ("hours", "Трудозатраты, ч / месяц"), ("cost", "Стоимость труда, ₽ / месяц")]
        for row, (key, label) in enumerate(rows):
            for col, value in enumerate((label, fmt(a[key]), fmt(b[key]), fmt(a[key] - b[key]))):
                item = QTableWidgetItem(value)
                if col:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if col == 3 and a[key] != b[key]:
                    item.setForeground(QColor(GREEN if a[key] > b[key] else "#f09b9b"))
                self.kpi.setItem(row, col, item)
        saving = a["cost"] - b["cost"]
        label = "Валовая экономия" if saving >= 0 else "Увеличение стоимости труда"
        self.summary_titles[0].setText("Цикл, мин · As-Is → To-Be" if linear else "Сумма, мин · As-Is → To-Be")
        self.summary_titles[2].setText("Валовая экономия, ₽ / месяц" if saving >= 0 else "Рост затрат, ₽ / месяц")
        self.summary_values[0].setText(f"{fmt(a['cycle'])} → {fmt(b['cycle'])}")
        self.summary_values[1].setText(f"{fmt(a['hours'])} → {fmt(b['hours'])}")
        self.summary_values[2].setText(fmt(abs(saving)))
        self.summary_values[2].setStyleSheet(f"color: {INK if saving >= 0 else '#f09b9b'};")
        self.branch_note.setText("Ветвящийся или несвязный граф: суммы рассчитаны при допущении, что каждый этап выполняется один раз. Это не календарная длительность и не вероятностная модель маршрутов." if not linear else "")
        self.branch_note.setVisible(not linear)

    def analyze(self):
        self.rules = {r["step_id"]: r for r in recommendations(self.scenario["as_is"])}
        self.inspector_tabs.setCurrentIndex(1)
        self.show_recommendation()
        count = sum(r["change"] for r in self.rules.values())
        self.statusBar().showMessage(f"Анализ завершён: {count} гипотез изменения. Все {len(self.rules)} этапов рассмотрены. Рекомендации ещё не применены.")

    def show_recommendation(self):
        rule = self.rules.get(self.current_id)
        self.accept_btn.setEnabled(bool(rule and rule["change"]))
        if not rule:
            self.analysis.setPlainText("Нажмите «Проанализировать процесс». Анализ использует тип, название, время и ограничения каждого этапа. LLM и внешние API не используются.")
            return
        esc = html.escape
        notes = "".join(f"<p>{esc(n)}</p>" for n in rule["notes"])
        self.analysis.setHtml(f"<b>{esc(rule['problem'])}</b><p>{esc(rule['evidence'])}</p>"
                              f"<p><b>Вариант:</b> {esc(rule['technology'])}; работа {rule['active']:g} мин.</p>"
                              f"<p>{esc(rule['reason'])}</p><p><b>Ограничения:</b> {esc(rule['risk'])}</p>{notes}"
                              + ("" if rule["change"] else "<p><b>Рекомендация: сохранить текущий этап.</b></p>"))

    def accept_recommendation(self):
        rule = self.rules.get(self.current_id)
        if not rule or not rule["change"]:
            return
        if not self.confirm_editor():
            return
        self.loading = True
        self.technology.setCurrentText(rule["technology"])
        self.active.setValue(rule["active"])
        self.waiting.setValue(rule["waiting"])
        self.review.setValue(rule["review_min"])
        self.review_method.setPlainText(rule["review_method"])
        self.reason.setPlainText(rule["reason"])
        self.loading = False
        self.active_changed()
        self.mark_editor()
        self.inspector_tabs.setCurrentIndex(0)
        self.statusBar().showMessage("Гипотеза подставлена в поля. Проверьте её и нажмите «Применить изменения к To-Be».")

    def reset(self):
        answer = QMessageBox.question(self, "Сбросить сценарий?", "Восстановить To-Be из As-Is и удалить допущения этапов? Объём и ставка сохранятся.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.scenario["to_be"] = copy.deepcopy(self.scenario["as_is"])
        self.scenario["edits"] = {}
        self.editor_dirty = False
        self.dirty = True
        self.load_editor()
        self.redraw()
        self.update_metrics()
        self.update_title()

    def show_formulas(self):
        QMessageBox.information(self, "Методика расчёта", "Активная работа = сумма processing_min.\nОжидание = сумма waiting_min.\nЦикл линейного процесса = работа + ожидание.\n\nТрудозатраты за месяц = объём × активная работа / 60.\nСтоимость труда = трудозатраты × ставка.\nВаловая экономия = стоимость As-Is − стоимость To-Be.\n\nОбъём и ставка одинаковы для обеих моделей. Ожидание не входит в стоимость труда. Проверка человеком входит в активное время.\n\nПри ветвлениях считаем каждый этап один раз; сумму времён не выдаём за календарную длительность. Все изменения времени — явные гипотезы пользователя.")

    def closeEvent(self, event):
        if self.confirm_replace():
            event.accept()
        else:
            event.ignore()


def create_app():
    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName("AI Process Architect")
    application.setStyle("Fusion")
    font_path = Path(__file__).resolve().parent / "assets" / "fonts" / "InterVariable.ttf"
    if "Inter Variable" not in QFontDatabase.families():
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        if font_id < 0:
            raise RuntimeError(f"Could not load bundled font: {font_path}")
    application.setFont(QFont("Inter Variable", 10))
    from desktop_ui import STYLE
    application.setStyleSheet(STYLE)
    return application


def main():
    application = create_app()
    window = MainWindow()
    if len(sys.argv) > 1:
        try:
            window.set_scenario(load_scenario(sys.argv[1]), Path(sys.argv[1]))
        except (OSError, ValueError, RecursionError) as exc:
            window.error(exc)
    window.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())

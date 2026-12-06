"""Desktop composition and design tokens, separate from process behavior."""
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QAction, QKeySequence, QPainter, QColor, QRadialGradient
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QStackedWidget,
    QButtonGroup, QSplitter, QComboBox, QTabWidget, QScrollArea,
    QFormLayout, QTextEdit, QTableWidget, QHeaderView, QAbstractItemView,
)

BG = "#0e0e10"
SURFACE = "#27272b"
INK = "#fafafa"
MUTED = "#b0b0b5"
LINE = "#414145"
ACCENT = "#ff7a0a"
GREEN = "#ff9b4a"


def draw_bubbles(painter, rect):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    for x, y, radius in ((0.87, 0.22, 210), (0.25, 0.82, 170), (0.58, 0.52, 110)):
        center = QPointF(rect.left() + rect.width() * x, rect.top() + rect.height() * y)
        gradient = QRadialGradient(center, radius, center - QPointF(radius * .3, radius * .3))
        gradient.setColorAt(0, QColor(255, 122, 10, 48))
        gradient.setColorAt(.65, QColor(255, 122, 10, 18))
        gradient.setColorAt(1, QColor(255, 122, 10, 0))
        painter.setBrush(gradient)
        painter.drawEllipse(center, radius, radius)
    painter.restore()


class BubbleBackground(QWidget):
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(BG))
        draw_bubbles(painter, self.rect())


def label(text, name=None, wrap=False):
    item = QLabel(text)
    if name:
        item.setObjectName(name)
    item.setWordWrap(wrap)
    return item


def panel(name=None):
    widget = QFrame()
    if name:
        widget.setObjectName(name)
    return widget


def build_window(w, button, spin, graph_class, technologies):
    root = QWidget()
    w.setCentralWidget(root)
    shell = QHBoxLayout(root)
    shell.setContentsMargins(0, 0, 0, 0)
    shell.setSpacing(0)

    rail = panel("rail")
    rail.setFixedWidth(184)
    rail_layout = QVBoxLayout(rail)
    rail_layout.setContentsMargins(16, 28, 16, 20)
    rail_layout.setSpacing(10)
    rail_layout.addWidget(label("Process\nArchitect", "brand"))
    rail_layout.addSpacing(28)
    w.nav_group = QButtonGroup(w)
    w.map_nav = button("Схема процесса", lambda: w.navigate(0))
    w.compare_nav = button("Сравнение KPI", lambda: w.navigate(1))
    for nav in (w.map_nav, w.compare_nav):
        nav.setObjectName("navigation")
        nav.setCheckable(True)
        w.nav_group.addButton(nav)
        rail_layout.addWidget(nav)
    w.map_nav.setChecked(True)
    rail_layout.addWidget(button("Методика расчёта", w.show_formulas))
    rail_layout.addStretch()
    rail_layout.addWidget(label("Начните с примера", "muted"))
    rail_layout.addWidget(button("Открыть пример", w.load_demo))
    rail_layout.addSpacing(18)
    rail_layout.addWidget(label("Локальная обработка", "railFoot"))
    rail_layout.addWidget(label("Данные остаются\nна вашем компьютере", "muted"))
    shell.addWidget(rail)

    main = BubbleBackground()
    layout = QVBoxLayout(main)
    layout.setContentsMargins(28, 24, 28, 20)
    layout.setSpacing(18)
    header = QHBoxLayout()
    heading = QVBoxLayout()
    heading.setSpacing(4)
    w.process_title = label("Рабочее пространство", "pageTitle")
    w.process_title.setMinimumWidth(140)
    w.process_title.setMaximumHeight(58)
    w.process_title.setWordWrap(True)
    heading.addWidget(w.process_title)
    w.process_meta = label("Анализ бизнес-процессов и сценарии изменений", "muted")
    heading.addWidget(w.process_meta)
    header.addLayout(heading, 1)
    header.addSpacing(16)
    header.addWidget(button("Открыть JSON", w.open_file))
    w.save_btn = button("Сохранить сценарий", w.save, True)
    header.addWidget(w.save_btn)
    layout.addLayout(header)
    w.stack = QStackedWidget()
    w.stack.setObjectName("workspaceStack")
    layout.addWidget(w.stack, 1)

    empty = QWidget()
    empty.setObjectName("emptyState")
    empty_layout = QVBoxLayout(empty)
    empty_layout.setContentsMargins(40, 24, 40, 24)
    empty_layout.addStretch()
    empty_layout.addWidget(label("Анализ начинается\nс вашего процесса", "emptyTitle"))
    empty_layout.addSpacing(12)
    empty_layout.addWidget(label("Загрузите JSON с этапами и связями. Сравните исходную модель\nс вашим сценарием и проверьте эффект каждого изменения.", "emptyDescription"))
    empty_layout.addSpacing(24)
    actions = QHBoxLayout()
    actions.addWidget(button("Загрузить процесс", w.open_file, True))
    actions.addWidget(button("Открыть пример", w.load_demo))
    actions.addStretch()
    empty_layout.addLayout(actions)
    empty_layout.addSpacing(48)
    flow = QHBoxLayout()
    for title, detail in (("Исходная модель", "Этапы, роли и время"), ("Сценарий изменений", "Технологии и допущения"), ("Проверяемый эффект", "Расчёт по формулам")):
        column = QVBoxLayout()
        column.addWidget(label(title, "sectionTitle"))
        column.addWidget(label(detail, "muted"))
        flow.addLayout(column)
    empty_layout.addLayout(flow)
    empty_layout.addStretch()
    w.stack.addWidget(empty)

    workspace = QWidget()
    workspace.setObjectName("workspacePage")
    workspace_layout = QVBoxLayout(workspace)
    workspace_layout.setContentsMargins(0, 0, 0, 0)
    workspace_layout.setSpacing(16)
    assumptions = panel("assumptions")
    assumptions_layout = QHBoxLayout(assumptions)
    assumptions_layout.setContentsMargins(16, 10, 16, 10)
    assumptions_layout.setSpacing(12)
    assumptions_layout.addWidget(label("Параметры расчёта", "sectionTitle"))
    assumptions_layout.addStretch()
    assumptions_layout.addWidget(label("Операций / месяц", "muted"))
    w.volume = spin(1_000_000_000)
    w.volume.setMaximumWidth(145)
    assumptions_layout.addWidget(w.volume)
    assumptions_layout.addSpacing(12)
    assumptions_layout.addWidget(label("Ставка, ₽ / час", "muted"))
    w.rate = spin(1_000_000_000)
    w.rate.setMaximumWidth(145)
    assumptions_layout.addWidget(w.rate)
    workspace_layout.addWidget(assumptions)
    w.volume.valueChanged.connect(w.assumptions_changed)
    w.rate.valueChanged.connect(w.assumptions_changed)

    w.content_pages = QStackedWidget()
    workspace_layout.addWidget(w.content_pages, 1)
    process_page = QWidget()
    process_layout = QVBoxLayout(process_page)
    process_layout.setContentsMargins(0, 0, 0, 0)
    process_layout.setSpacing(0)
    split = QSplitter(Qt.Orientation.Horizontal)
    split.setHandleWidth(14)
    canvas = panel("canvasPanel")
    canvas_layout = QVBoxLayout(canvas)
    canvas_layout.setContentsMargins(16, 14, 16, 10)
    canvas_layout.setSpacing(12)
    toolbar = QHBoxLayout()
    w.modes = QButtonGroup(w)
    w.as_button = button("As-Is", lambda: w.change_mode("As-Is"))
    w.to_button = button("To-Be", lambda: w.change_mode("To-Be"))
    for b in (w.as_button, w.to_button):
        b.setObjectName("mode")
        b.setCheckable(True)
        w.modes.addButton(b)
        toolbar.addWidget(b)
    w.as_button.setChecked(True)
    toolbar.addStretch()
    for text, callback in (("−", lambda: w.graph.zoom(1 / 1.2)), ("+", lambda: w.graph.zoom(1.2)), ("100 %", lambda: w.graph.fit())):
        control = button(text, callback)
        control.setObjectName("canvasControl")
        toolbar.addWidget(control)
    canvas_layout.addLayout(toolbar)
    w.graph = graph_class()
    w.graph.scene().selectionChanged.connect(w.node_selected)
    canvas_layout.addWidget(w.graph, 1)
    canvas_layout.addWidget(label("Выберите этап на схеме  ·  Ctrl + колесо — масштаб", "muted"))
    split.addWidget(canvas)

    inspector = panel("inspector")
    inspector.setMinimumWidth(340)
    inspector.setMaximumWidth(440)
    inspector_layout = QVBoxLayout(inspector)
    inspector_layout.setContentsMargins(18, 18, 18, 16)
    inspector_layout.setSpacing(12)
    inspector_layout.addWidget(label("Редактирование To-Be", "sectionTitle"))
    w.steps_combo = QComboBox()
    w.steps_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    w.steps_combo.setMinimumContentsLength(18)
    w.steps_combo.setMinimumHeight(38)
    w.steps_combo.setAccessibleName("Выбранный этап")
    w.steps_combo.currentIndexChanged.connect(w.combo_selected)
    inspector_layout.addWidget(w.steps_combo)
    w.inspector_tabs = QTabWidget()
    inspector_layout.addWidget(w.inspector_tabs, 1)

    editor = QWidget()
    editor_layout = QVBoxLayout(editor)
    editor_layout.setContentsMargins(0, 12, 0, 0)
    editor_layout.setSpacing(10)
    scroll = QScrollArea()
    w.editor_scroll = scroll
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    fields = QWidget()
    fields_layout = QVBoxLayout(fields)
    fields_layout.setContentsMargins(0, 0, 8, 0)
    fields_layout.setSpacing(12)
    w.policy_label = label("", "policy", True)
    fields_layout.addWidget(w.policy_label)
    form = QFormLayout()
    form.setVerticalSpacing(12)
    form.setHorizontalSpacing(12)
    w.technology = QComboBox()
    w.technology.addItems(technologies)
    w.technology.setMinimumHeight(38)
    w.active, w.waiting, w.factor, w.review = spin(), spin(), spin(10, 4), spin()
    for field in (w.active, w.waiting, w.review):
        field.setSuffix(" мин")
    w.factor.setToolTip("Коэффициент × исходное активное время. Проверка включена в результат.")
    w.field_errors = {}
    w.editor_fields = {"technology": w.technology, "active": w.active, "factor": w.factor, "waiting": w.waiting, "review": w.review}
    for text, key in (("Технология To-Be", "technology"), ("Работа To-Be", "active"), ("Коэффициент", "factor"), ("Ожидание To-Be", "waiting"), ("Из них проверка", "review")):
        field_column = QVBoxLayout()
        field_column.setSpacing(4)
        field_column.addWidget(w.editor_fields[key])
        error = label("", "fieldError", True)
        error.hide()
        w.field_errors[key] = error
        field_column.addWidget(error)
        form.addRow(text, field_column)
    fields_layout.addLayout(form)
    fields_layout.addWidget(label("Ручной контроль", "fieldTitle"))
    w.review_method = QTextEdit()
    w.review_method.setPlaceholderText("Как сотрудник проверяет результат")
    w.review_method.setFixedHeight(72)
    w.review_method.setAccessibleName("Механизм ручного контроля")
    fields_layout.addWidget(w.review_method)
    w.editor_fields["review_method"] = w.review_method
    w.field_errors["review_method"] = label("", "fieldError", True)
    w.field_errors["review_method"].hide()
    fields_layout.addWidget(w.field_errors["review_method"])
    fields_layout.addWidget(label("Обоснование изменений", "fieldTitle"))
    w.reason = QTextEdit()
    w.reason.setPlaceholderText("Основания для выбранных значений")
    w.reason.setFixedHeight(80)
    w.reason.setAccessibleName("Обоснование изменений этапа")
    fields_layout.addWidget(w.reason)
    w.editor_fields["reason"] = w.reason
    w.field_errors["reason"] = label("", "fieldError", True)
    w.field_errors["reason"].hide()
    fields_layout.addWidget(w.field_errors["reason"])
    fields_layout.addStretch()
    scroll.setWidget(fields)
    editor_layout.addWidget(scroll, 1)
    w.apply_btn = button("Применить к To-Be", w.apply_editor, True)
    editor_layout.addWidget(w.apply_btn)
    w.inspector_tabs.addTab(editor, "Параметры")

    analysis_page = QWidget()
    analysis_layout = QVBoxLayout(analysis_page)
    analysis_layout.setContentsMargins(0, 12, 0, 0)
    analysis_layout.setSpacing(12)
    analysis_layout.addWidget(button("Проанализировать процесс", w.analyze))
    w.analysis = QTextEdit()
    w.analysis.setReadOnly(True)
    w.analysis.setAccessibleName("Объяснение рекомендации")
    analysis_layout.addWidget(w.analysis, 1)
    w.accept_btn = button("Подставить рекомендацию", w.accept_recommendation, True)
    analysis_layout.addWidget(w.accept_btn)
    w.inspector_tabs.addTab(analysis_page, "Рекомендации")
    split.addWidget(inspector)
    split.setSizes([780, 400])
    split.setStretchFactor(0, 1)
    process_layout.addWidget(split, 1)
    w.content_pages.addWidget(process_page)

    comparison_page = panel("comparisonPanel")
    comparison_layout = QVBoxLayout(comparison_page)
    comparison_layout.setContentsMargins(24, 24, 24, 24)
    comparison_layout.setSpacing(16)
    comparison_layout.addWidget(label("Сравнение исходной модели и сценария", "sectionTitle"))
    comparison_layout.addWidget(label("Одинаковые объём и ставка для обеих моделей. Ожидание не входит в стоимость труда.", "muted", True))
    w.kpi = QTableWidget(5, 4)
    w.kpi.setHorizontalHeaderLabels(["Показатель", "As-Is", "To-Be", "Разница"])
    w.kpi.verticalHeader().hide()
    w.kpi.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    w.kpi.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    w.kpi.verticalHeader().setDefaultSectionSize(64)
    w.kpi.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    w.kpi.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    w.kpi.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    w.kpi.setShowGrid(False)
    w.kpi.setMinimumHeight(365)
    comparison_layout.addWidget(w.kpi)
    comparison_layout.addStretch()
    w.reset_btn = button("Сбросить To-Be", w.reset)
    comparison_layout.addWidget(w.reset_btn, 0, Qt.AlignmentFlag.AlignLeft)
    w.content_pages.addWidget(comparison_page)

    w.branch_note = label("", "warning", True)
    workspace_layout.addWidget(w.branch_note)
    summary = panel("summary")
    summary_layout = QHBoxLayout(summary)
    summary_layout.setContentsMargins(20, 16, 20, 16)
    summary_layout.setSpacing(24)
    w.summary_values = []
    w.summary_titles = []
    for title in ("Время, мин · As-Is → To-Be", "Часы / месяц · As-Is → To-Be", "Валовая экономия, ₽ / месяц"):
        column = QVBoxLayout()
        column.setSpacing(6)
        heading = label(title, "muted", True)
        w.summary_titles.append(heading)
        column.addWidget(heading)
        value = label("—", "summaryValue")
        column.addWidget(value)
        summary_layout.addLayout(column, 1)
        w.summary_values.append(value)
    workspace_layout.addWidget(summary)
    workspace_layout.addWidget(label("To-Be — гипотеза. Затраты на внедрение и сопровождение не учтены. Эффект не является ROI.", "muted", True))
    w.stack.addWidget(workspace)
    shell.addWidget(main, 1)

    for widget in (w.active, w.waiting, w.factor, w.review):
        widget.valueChanged.connect(w.mark_editor)
    w.active.valueChanged.connect(w.active_changed)
    w.factor.valueChanged.connect(w.factor_changed)
    w.technology.currentIndexChanged.connect(w.mark_editor)
    w.review_method.textChanged.connect(w.mark_editor)
    w.reason.textChanged.connect(w.mark_editor)
    for title, shortcut, callback in (("Открыть JSON", "Ctrl+O", w.open_file), ("Сохранить сценарий", "Ctrl+S", w.save)):
        action = QAction(title, w)
        action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(callback)
        w.addAction(action)
    w.statusBar().showMessage("Локальная обработка  ·  Исходная модель сохраняется отдельно от сценария")


STYLE = f"""
QWidget {{ color: {INK}; font-family: 'Inter Variable'; font-size: 13px; }}
QMainWindow, QStackedWidget, QWidget {{ background: {BG}; }}
QStackedWidget#workspaceStack, QWidget#emptyState, QWidget#workspacePage {{ background: transparent; }}
QLabel {{ background: transparent; }}
QFrame#rail {{ background: #111113; border-right: 1px solid {LINE}; }}
QLabel#brand {{ font-size: 25px; font-weight: 600; color: {ACCENT}; }}
QLabel#pageTitle {{ font-size: 25px; font-weight: 600; }}
QLabel#emptyTitle {{ font-size: 46px; font-weight: 500; }}
QLabel#emptyDescription {{ font-size: 16px; color: {MUTED}; }}
QLabel#sectionTitle {{ font-size: 17px; font-weight: 600; }}
QLabel#fieldTitle, QLabel#railFoot {{ font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; font-size: 13px; }}
QLabel#policy {{ color: {MUTED}; font-size: 13px; padding: 10px; background: #323236; border-radius: 12px; }}
QLabel#fieldError {{ color: #ffb0a7; font-size: 13px; }}
QWidget[invalid="true"] {{ border: 1px solid #ff8a80; }}
QLabel#warning {{ background: #38291c; color: #ffc18a; padding: 10px; border-radius: 12px; }}
QLabel#summaryValue {{ font-size: 26px; font-weight: 500; }}
QLabel#effect {{ color: {GREEN}; font-size: 13px; }}
QFrame#canvasPanel, QFrame#inspector, QFrame#comparisonPanel {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 20px; }}
QFrame#assumptions, QFrame#summary {{ background: {SURFACE}; border-radius: 20px; }}
QPushButton {{ background: #222225; border: 1px solid {LINE}; border-radius: 12px; padding: 8px 14px; font-weight: 500; }}
QPushButton:hover {{ background: #363639; border-color: #a66a3b; }}
QPushButton:pressed {{ background: #49301f; padding-top: 9px; padding-bottom: 7px; }}
QPushButton#primary {{ background: {ACCENT}; color: {BG}; border-color: {ACCENT}; }}
QPushButton#primary:hover {{ background: #ff963d; }}
QPushButton:disabled {{ background: #29292d; color: #929297; border-color: #3c3c40; }}
QPushButton#primary:disabled {{ background: #39393d; color: #b8b8bd; border-color: #39393d; }}
QPushButton#navigation {{ background: transparent; text-align: left; border: 1px solid transparent; padding-left: 12px; color: {MUTED}; }}
QPushButton#navigation:hover {{ background: #2c2c30; color: {INK}; }}
QPushButton#navigation:checked {{ background: #211a15; color: {ACCENT}; border-color: #ff7a0a; }}
QPushButton#mode {{ background: transparent; color: {MUTED}; min-width: 46px; border-color: transparent; }}
QPushButton#mode:checked {{ background: #211a15; color: {ACCENT}; border-color: #ff7a0a; }}
QPushButton#canvasControl {{ background: transparent; padding: 5px 10px; }}
QPushButton:focus, QComboBox:focus, QDoubleSpinBox:focus, QTextEdit:focus {{ border: 1px solid {ACCENT}; }}
QComboBox, QDoubleSpinBox, QTextEdit {{ background: #111113; color: {INK}; border: 1px solid #454549; border-radius: 12px; padding: 6px 8px; selection-background-color: #75421b; }}
QComboBox:disabled, QDoubleSpinBox:disabled {{ background: #242427; color: #b0b0b5; border-color: #3d3d41; }}
QComboBox QAbstractItemView {{ background: #29292d; color: {INK}; selection-background-color: #75421b; selection-color: white; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 18px; border-left: 1px solid #454549; background: #313135; }}
QAbstractScrollArea, QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget, QTabWidget::pane, QTabWidget QWidget {{ background: {SURFACE}; }}
QTabWidget::pane {{ border: none; border-top: 1px solid {LINE}; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 10px 12px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {ACCENT}; border-bottom-color: {ACCENT}; }}
QTabBar::tab:hover {{ color: {INK}; }}
QTableWidget {{ background: {SURFACE}; border: none; color: {INK}; }}
QTableWidget::item {{ padding: 10px 6px; border-bottom: 1px solid {LINE}; }}
QHeaderView::section {{ background: #303034; color: {MUTED}; border: none; padding: 14px 8px; text-align: left; }}
QSplitter::handle {{ background: {BG}; width: 14px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #626266; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: #626266; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QStatusBar {{ background: #111113; color: {MUTED}; border-top: 1px solid {LINE}; font-size: 11px; }}
QToolTip {{ background: #303034; color: white; border: 1px solid #66666b; padding: 6px; }}
QMessageBox, QFileDialog {{ background: {SURFACE}; }}
"""

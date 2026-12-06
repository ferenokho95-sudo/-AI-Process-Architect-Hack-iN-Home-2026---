"""Capture actual Qt widgets offscreen for reproducible visual inspection."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from pathlib import Path
from PySide6.QtTest import QTest
from app import create_app, MainWindow
from core import demo_process, new_scenario

app = create_app()
window = MainWindow()
folder = Path(__file__).parent / "verification"
folder.mkdir(exist_ok=True)
window.show()
app.processEvents()
window.grab().save(str(folder / "empty.png"))
window.set_scenario(new_scenario(demo_process()))
window.analyze()
window.accept_recommendation()
window.apply_editor()
app.processEvents()
window.graph.fit()
app.processEvents()
window.grab().save(str(folder / "desktop.png"))
window.navigate(1)
app.processEvents()
window.grab().save(str(folder / "comparison.png"))
window.navigate(0)
window.inspector_tabs.setCurrentIndex(1)
app.processEvents()
window.grab().save(str(folder / "recommendations.png"))
window.inspector_tabs.setCurrentIndex(0)
window.resize(1120, 780)
QTest.qWait(50)
window.graph.fit()
QTest.qWait(50)
window.grab().save(str(folder / "compact.png"))
window.dirty = window.editor_dirty = False
window.close()

"""Record actual Qt widgets while exercising the imported Windows application's API."""
import os
import sys
import subprocess
from pathlib import Path
import imageio_ffmpeg

root = Path(__file__).resolve().parents[1]
package = root / 'windows'
sys.path.insert(0, str(package))
import PySide6
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QPA_PLATFORM_PLUGIN_PATH', str(Path(PySide6.__file__).parent / 'plugins' / 'platforms'))
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from app import create_app, MainWindow
from core import load_scenario, save_scenario

output = root / 'docs/media/windows-demo.mp4'
output.parent.mkdir(parents=True, exist_ok=True)
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
log = (root / 'tmp/windows-recording.log').open('wb')
encoder = subprocess.Popen([str(ffmpeg), '-y', '-hide_banner', '-loglevel', 'error',
    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-video_size', '1480x980', '-r', '10', '-i', '-',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p',
    '-movflags', '+faststart', '-an', str(output)], stdin=subprocess.PIPE, stderr=log)
application = create_app()
window = MainWindow()
window.resize(1480, 980)
window.show()
application.processEvents()

def open_file(name):
    path = package / 'examples' / name
    window.dirty = window.editor_dirty = False
    window.set_scenario(load_scenario(path), path)
    window.graph.fit()

events = {
    70: lambda: open_file('P001.json'),
    160: lambda: (window.analyze(), window.inspector_tabs.setCurrentIndex(1)),
    260: window.accept_recommendation,
    350: window.apply_editor,
    460: lambda: (open_file('P001-control-scenario.json'), window.navigate(1)),
    550: lambda: window.volume.setValue(2000),
    650: lambda: (window.navigate(0), window.select_step('S4')),
    730: lambda: save_scenario(root / 'tmp/windows-demo-scenario.json', window.scenario),
    810: lambda: (open_file('optimized.json'), window.analyze(), window.inspector_tabs.setCurrentIndex(1)),
}
try:
    for frame in range(1000):
        if frame in events:
            events[frame]()
            print('Scene at', frame / 10, 'seconds', flush=True)
        application.processEvents()
        image = window.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        if image.width() != 1480 or image.height() != 980:
            image = image.scaled(1480, 980)
        encoder.stdin.write(bytes(image.constBits()))
        QTest.qWait(30)
    encoder.stdin.close()
    if encoder.wait(timeout=45) != 0:
        raise RuntimeError('Video encoding failed; see tmp/windows-recording.log')
finally:
    window.dirty = window.editor_dirty = False
    window.close()
    log.close()
print('Recorded 100 seconds of actual Windows-version Qt UI:', output, flush=True)

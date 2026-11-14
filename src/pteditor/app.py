"""应用启动：创建 QGuiApplication，加载 QML 主窗口。

仅依赖 QtQuick（不引入 QtWidgets），启动更快、体积更小。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from pteditor import __app_name__, __version__

UI_DIR = Path(__file__).resolve().parent / "ui"
MAIN_QML = UI_DIR / "Main.qml"


def _smoke_requested(argv: list[str]) -> bool:
    """无头自检：加载 QML 后自动退出，用于 CI / 本地验证。"""
    return "--smoke-test" in argv or os.environ.get("PTEDITOR_SMOKE") == "1"


def create_application(argv: list[str]) -> QGuiApplication:
    app = QGuiApplication(argv)
    app.setApplicationName(__app_name__)
    app.setOrganizationName("pt-editor")
    app.setApplicationVersion(__version__)
    return app


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    smoke = _smoke_requested(argv)

    app = create_application(argv)

    engine = QQmlApplicationEngine()
    engine.load(QUrl.fromLocalFile(str(MAIN_QML)))
    if not engine.rootObjects():
        print(f"[pt-editor] QML 加载失败：{MAIN_QML}", file=sys.stderr)
        return 1

    if smoke:
        # 给渲染与绑定一点时间，触发潜在的 QML 警告后再退出
        QTimer.singleShot(1200, app.quit)

    if "--diagnose" in argv:
        root = engine.rootObjects()[0]
        _report_window(root, "load")
        QTimer.singleShot(2000, lambda: _report_window(root, "2s"))
        QTimer.singleShot(2600, app.quit)

    return app.exec()


def _report_window(root, tag: str) -> None:
    """排查用：打印 QML 根窗口的实际状态。"""
    from PySide6.QtCore import QPoint

    try:
        pos = root.position() if hasattr(root, "position") else QPoint(0, 0)
        screen = root.screen()
        geo = screen.geometry() if screen else None
        avail = screen.availableGeometry() if screen else None
        print(
            f"[diag:{tag}] type={type(root).__name__} "
            f"visible={root.property('visible')} "
            f"win={root.property('width')}x{root.property('height')} "
            f"pos={pos.x()},{pos.y()} "
            f"winId={root.winId()} "
            f"screen={screen.name() if screen else None} "
            f"dpr={screen.devicePixelRatio() if screen else None} "
            f"geo={geo.width()}x{geo.height()}+{geo.x()}+{geo.y()} "
            f"avail={avail.width()}x{avail.height()}+{avail.x()}+{avail.y()}",
            flush=True,
        )
    except Exception as exc:  # noqa: BLE001 - 诊断代码不应对应用造成影响
        print(f"[diag:{tag}] failed: {exc!r}", flush=True)

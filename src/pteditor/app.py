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
    app.setApplicationDisplayName(__app_name__)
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

    return app.exec()

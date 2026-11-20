"""应用启动：创建 QGuiApplication，加载 QML 主窗口。

仅依赖 QtQuick（不引入 QtWidgets），启动更快、体积更小。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

from pteditor import __app_name__, __version__
from pteditor.bridge import Bridge
from pteditor.searchcontroller import SearchController

UI_DIR = Path(__file__).resolve().parent / "ui"
MAIN_QML = UI_DIR / "Main.qml"
ICON_PATH = Path(__file__).resolve().parent / "resources" / "icon.ico"

# Windows 原生样式不允许自定义控件外观（滚动条等），统一用 Basic 样式自绘
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")


def _smoke_requested(argv: list[str]) -> bool:
    """无头自检：加载 QML 后自动退出，用于 CI / 本地验证。"""
    return "--smoke-test" in argv or os.environ.get("PTEDITOR_SMOKE") == "1"


def _flag_value(argv: list[str], flag: str) -> str | None:
    """取 `--flag value` 或 `--flag=value` 的值。"""
    for index, item in enumerate(argv):
        if item == flag and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith(f"{flag}="):
            return item.split("=", 1)[1]
    return None


def create_application(argv: list[str]) -> QGuiApplication:
    app = QGuiApplication(argv)
    app.setApplicationName(__app_name__)
    app.setOrganizationName("pt-editor")
    app.setApplicationVersion(__version__)
    if ICON_PATH.is_file():
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    return app


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    smoke = _smoke_requested(argv)

    app = create_application(argv)

    engine = QQmlApplicationEngine()
    engine.warnings.connect(_print_qml_warnings)
    bridge = Bridge()
    search = SearchController()
    engine.rootContext().setContextProperty("bridge", bridge)
    engine.rootContext().setContextProperty("search", search)
    engine.rootContext().setContextProperty(
        "startupPath", _flag_value(argv, "--open") or ""
    )
    engine.rootContext().setContextProperty(
        "startupTab", int(_flag_value(argv, "--tab") or -1)
    )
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

    screenshot = _flag_value(argv, "--screenshot")
    if screenshot:
        QTimer.singleShot(1500, lambda: _save_screenshot(engine, screenshot, app))

    return app.exec()


def _print_qml_warnings(warnings) -> None:
    for warning in warnings:
        print(f"[qml] {warning.toString()}", file=sys.stderr, flush=True)


def _save_screenshot(engine: QQmlApplicationEngine, path: str, app) -> None:
    """截取窗口自身内容（用于文档配图与无人值守的界面验证）。"""
    try:
        root = engine.rootObjects()[0]
        image = QQuickWindow.grabWindow(root)
        ok = image.save(path)
        print(f"[screenshot] {path} ok={ok} {image.width()}x{image.height()}", flush=True)
    except Exception as exc:  # noqa: BLE001 - 截图失败不应让进程卡住
        print(f"[screenshot] failed: {exc!r}", flush=True)
    finally:
        app.quit()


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

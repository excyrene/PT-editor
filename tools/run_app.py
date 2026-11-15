"""打包入口：PyInstaller 需要一个真实脚本才能正确收集依赖。

开发时仍用 `python -m pteditor`。
"""

import sys

from pteditor.app import main

if __name__ == "__main__":
    sys.exit(main())

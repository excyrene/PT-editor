"""PT Editor — PNG 元数据查看与编辑器。

包内分三层：
- 领域层：pngchunks（PNG 块编解码）、card（角色卡 v1/v2/v3 归一化）—— 纯标准库，可单测
- 界面层：ui/ 下的 QML + Python 桥接
- 入口：app.py / __main__.py
"""

__version__ = "0.2.0"
__app_name__ = "PT Editor"

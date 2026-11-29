"""PyInstaller 入口：桌面端 GUI（Tkinter，本地离线）。

构建（在仓库根目录执行）::

    python -m PyInstaller --noconfirm --clean --distpath dist/app --workpath dist/_work packaging/InvisMark.spec
"""

import sys

from invismark.desktop.app import main

if __name__ == "__main__":
    sys.exit(main())

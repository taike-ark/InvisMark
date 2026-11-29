"""PyInstaller 入口：命令行（embed / extract / batch / serve 等）。

构建（在仓库根目录执行）::

    python -m PyInstaller --noconfirm --clean --distpath dist/app --workpath dist/_work packaging/InvisMarkCLI.spec
"""

import sys

from invismark.cli import main

if __name__ == "__main__":
    sys.exit(main())

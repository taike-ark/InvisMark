# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""比对两份契约夹具目录是否等价（CI 用：验证 contract/ 可被生成器复现）。

为什么不直接 `git diff contract/`：PNG 的压缩字节依赖 zlib 实现与版本，
Windows 与 Linux 上同一份像素可能压出不同字节。这里只比**语义**：

- `*.json`：按解析后的对象比较；
- `*.png`：解码成 RGB 像素后逐像素比较。

用法::

    python tools/make_contract.py --out /tmp/contract-check
    python tools/check_contract.py contract /tmp/contract-check
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import image as imio  # noqa: E402


def _diff_json(a: Path, b: Path) -> str | None:
    da = json.loads(a.read_text(encoding="utf-8"))
    db = json.loads(b.read_text(encoding="utf-8"))
    if da == db:
        return None
    # 给出第一个差异位置，便于定位
    if isinstance(da, dict) and isinstance(db, dict):
        for key in sorted(set(da) | set(db)):
            if da.get(key) != db.get(key):
                return f"{a.name}: 字段 {key!r} 不一致"
    return f"{a.name}: 内容不一致"


def _diff_png(a: Path, b: Path) -> str | None:
    ia = imio.load(a)
    ib = imio.load(b)
    if ia.shape != ib.shape:
        return f"{a.name}: 尺寸 {ia.shape} != {ib.shape}"
    diff = np.abs(ia.astype(np.int16) - ib.astype(np.int16))
    if not diff.any():
        return None
    return f"{a.name}: 像素不一致（{int((diff > 0).sum())} 个，最大差 {int(diff.max())}）"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("用法: python tools/check_contract.py <已提交目录> <重新生成目录>")
        return 2
    left, right = Path(args[0]), Path(args[1])
    if not left.exists() or not right.exists():
        print(f"目录不存在: {left} / {right}")
        return 2

    problems: list[str] = []
    left_files = sorted(p for p in left.rglob("*") if p.is_file())
    right_files = {p.relative_to(right) for p in right.rglob("*") if p.is_file()}

    for path in left_files:
        rel = path.relative_to(left)
        if rel not in right_files:
            problems.append(f"{rel}: 重新生成后缺失")
            continue
        other = right / rel
        if path.suffix == ".json":
            msg = _diff_json(path, other)
        elif path.suffix == ".png":
            msg = _diff_png(path, other)
        else:
            msg = None if path.read_bytes() == other.read_bytes() else f"{rel}: 字节不一致"
        if msg:
            problems.append(msg)

    extra = right_files - {p.relative_to(left) for p in left_files}
    for rel in sorted(extra):
        problems.append(f"{rel}: 只存在于重新生成的目录")

    if problems:
        print("契约夹具不一致：")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"契约夹具一致（{len(left_files)} 个文件，JSON 语义 + PNG 像素）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

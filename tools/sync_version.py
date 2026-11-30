# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""版本单源同步：以仓库根的 ``VERSION`` 为唯一真值，刷新各处的版本号。

为什么需要
----------
版本号曾分散在 5 个地方（Python 包、pyproject、两个 C# 工程、Flutter pubspec），
改一处漏一处，导致「关于」页、安装包名、Release 标签互相对不上。现在只有
``VERSION`` 一个真值，其余全部由本脚本生成。

用法（仓库根目录）::

    python tools/sync_version.py          # 读取 VERSION 并写入各处
    python tools/sync_version.py --check  # 只校验，不写文件（CI 用）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read_version() -> str:
    text = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", text):
        raise SystemExit(f"VERSION 内容非法：{text!r}（期望 x.y.z）")
    return text


def _targets(version: str) -> list[tuple[Path, str, str]]:
    """(文件, 新内容, 说明) 列表。用正则替换，保留其余格式。"""
    out: list[tuple[Path, str, str]] = []

    py_ver = ROOT / "invismark" / "_version.py"
    out.append(
        (
            py_ver,
            f'# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0\n__version__ = "{version}"\n__all__ = ["__version__"]\n',
            "Python 包版本",
        )
    )

    pyproject = ROOT / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    text = re.sub(r'^version = "[^"]+"$', f'version = "{version}"', text, count=1, flags=re.M)
    out.append((pyproject, text, "pyproject 版本"))

    pubspec = ROOT / "apps" / "mobile" / "pubspec.yaml"
    text = pubspec.read_text(encoding="utf-8")
    # Flutter 的 build number 与版本一起维护：版本号 0.2.0 -> 0.2.0+2
    build = int(version.split(".")[0]) * 10 + int(version.split(".")[1])
    text = re.sub(r"^version: .*$", f"version: {version}+{build}", text, count=1, flags=re.M)
    out.append((pubspec, text, "Flutter 版本"))

    for proj in ("desktop-fluent", "desktop-winui"):
        csproj = ROOT / proj / "InvisMarkDesktop.csproj"
        text = csproj.read_text(encoding="utf-8")
        if "<Version>" in text:
            text = re.sub(r"<Version>[^<]+</Version>", f"<Version>{version}</Version>", text, count=1)
        else:
            text = text.replace(
                "<TargetFramework>", f"<Version>{version}</Version>\n    <TargetFramework>", 1
            )
        out.append((csproj, text, f"{proj} 版本"))

    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验不写")
    ns = ap.parse_args(argv)

    version = _read_version()
    drift = []
    for path, new_text, label in _targets(version):
        rel = path.relative_to(ROOT)
        if not path.exists():
            drift.append(f"[缺失] {rel}")
            continue
        current = path.read_text(encoding="utf-8")
        if current == new_text:
            print(f"[ok] {label:<14} {rel} = {version}")
            continue
        drift.append(f"[漂移] {label:<14} {rel}")
        if not ns.check:
            path.write_text(new_text, encoding="utf-8")
            print(f"[写] {label:<14} {rel} -> {version}")

    if ns.check and drift:
        print("\n版本不一致，请执行 python tools/sync_version.py：")
        for line in drift:
            print("  " + line)
        return 1
    print(f"\nVERSION = {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

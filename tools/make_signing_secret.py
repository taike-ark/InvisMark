# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""把 release keystore 打包成 GitHub Actions Secrets 需要的值。

为什么需要它：GitHub 仓库 Secrets 只能由有 admin 权限的人写入（API 还要求用仓库公钥做
libsodium 密封加密），因此 CI 正式签名的最省事做法是「本地生成 4 个值，粘到 Settings」。

用法::

    python tools/make_signing_secret.py                 # 打印 4 个 Secret 的名字与取值
    python tools/make_signing_secret.py --write out.txt # 写到文件（避免落在 shell 历史里）

四个 Secret：

    ANDROID_KEYSTORE_B64     keystore 的 base64（单行）
    ANDROID_STORE_PASSWORD   keystore 口令
    ANDROID_KEY_ALIAS        key 别名（本仓库为 invismark）
    ANDROID_KEY_PASSWORD     key 口令

安全提醒：这些值等价于正式签名能力。写入 GitHub Secrets 后，任何能改 workflow 的人都能
把它们打出来 —— 所以仓库应当开启分支保护，或改用「只在 release 环境（Environment）
里存放、并要求人工审批」的方式。
"""

from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_PROPS = ROOT / "apps" / "mobile" / "android" / "key.properties"


def load_props(path: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        props[k.strip()] = v.strip()
    return props


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="生成 CI 签名所需的 GitHub Secrets 值")
    ap.add_argument("--keystore", help="keystore 路径（默认取 key.properties 的 storeFile）")
    ap.add_argument("--write", help="写入文件而不是打印到终端")
    ns = ap.parse_args(argv)

    if not KEY_PROPS.exists():
        print(f"找不到 {KEY_PROPS}，请先配置正式签名（见 docs/RELEASE-SIGNING.md）")
        return 2
    props = load_props(KEY_PROPS)
    ks = Path(ns.keystore or props["storeFile"]).expanduser()
    if not ks.exists():
        print(f"keystore 不存在：{ks}")
        return 2

    b64 = base64.b64encode(ks.read_bytes()).decode("ascii")
    lines = [
        "# 隐迹 InvisMark · GitHub Actions Secrets（写入后请立刻删除本文件）",
        "",
        "ANDROID_KEYSTORE_B64=" + b64,
        "ANDROID_STORE_PASSWORD=" + props.get("storePassword", ""),
        "ANDROID_KEY_ALIAS=" + props.get("keyAlias", ""),
        "ANDROID_KEY_PASSWORD=" + props.get("keyPassword", ""),
        "",
        "# 步骤：仓库 Settings → Secrets and variables → Actions → New repository secret",
        "# 逐个粘贴 NAME 与 VALUE（等号右边整行，不要带引号）。",
        f"# keystore: {ks}",
    ]
    text = "\n".join(lines) + "\n"

    if ns.write:
        out = Path(ns.write)
        out.write_text(text, encoding="utf-8")
        print(f"已写入 {out}（含明文口令，粘完后请删除）")
    else:
        print(text)
        print("提示：终端会留下历史记录，建议加 --write 输出到文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

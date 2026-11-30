# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""把正式签名密钥写入 GitHub Actions Secrets（libsodium sealed box 加密）。

GitHub 不接受明文 Secret：必须用仓库公钥（Curve25519）做 sealed box 加密后再上传。
本脚本一次完成 4 个 Secret 的写入，便于轮换密钥或换仓库。

用法（token 走环境变量，不落盘、不进历史）::

    # PowerShell
    $env:GH_TOKEN = "<有 repo 权限的 PAT>"
    python tools/push_signing_secrets.py --repo taike-ark/InvisMark
    Remove-Item Env:GH_TOKEN

    # bash
    GH_TOKEN=xxx python tools/push_signing_secrets.py --repo taike-ark/InvisMark

依赖：pip install pynacl（仅本机用，CI 不需要）。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_PROPS = ROOT / "apps" / "mobile" / "android" / "key.properties"

SECRET_NAMES = (
    "ANDROID_KEYSTORE_B64",
    "ANDROID_STORE_PASSWORD",
    "ANDROID_KEY_ALIAS",
    "ANDROID_KEY_PASSWORD",
)

API = "https://api.github.com"


def _request(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"{API}{path}", data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "InvisMark-signing-setup")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise SystemExit(f"{method} {path} 失败：{exc.code} {detail}") from exc


def _load_props(path: Path) -> dict[str, str]:
    props: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        props[key.strip()] = value.strip()
    return props


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="写入 GitHub Actions 签名 Secrets")
    ap.add_argument("--repo", required=True, help="owner/repo")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要写入的 Secret 名")
    ns = ap.parse_args(argv)

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("缺少 GH_TOKEN / GITHUB_TOKEN 环境变量", file=sys.stderr)
        return 2

    try:
        from nacl.public import PublicKey, SealedBox  # type: ignore
    except Exception:
        print("需要 PyNaCl：python -m pip install pynacl", file=sys.stderr)
        return 2

    if not KEY_PROPS.exists():
        print(f"找不到 {KEY_PROPS}", file=sys.stderr)
        return 2
    props = _load_props(KEY_PROPS)
    keystore = Path(props["storeFile"]).expanduser()
    if not keystore.exists():
        print(f"keystore 不存在：{keystore}", file=sys.stderr)
        return 2

    values = {
        "ANDROID_KEYSTORE_B64": base64.b64encode(keystore.read_bytes()).decode("ascii"),
        "ANDROID_STORE_PASSWORD": props.get("storePassword", ""),
        "ANDROID_KEY_ALIAS": props.get("keyAlias", ""),
        "ANDROID_KEY_PASSWORD": props.get("keyPassword", ""),
    }
    missing = [k for k in SECRET_NAMES if not values.get(k)]
    if missing:
        print(f"以下 Secret 取值为空：{', '.join(missing)}", file=sys.stderr)
        return 2

    if ns.dry_run:
        for name in SECRET_NAMES:
            print(f"[dry-run] {name}: {len(values[name])} 字符")
        return 0

    key_info = _request("GET", f"/repos/{ns.repo}/actions/secrets/public-key", token)
    public_key = PublicKey(base64.b64decode(key_info["key"]))
    sealed = SealedBox(public_key)

    for name in SECRET_NAMES:
        encrypted = base64.b64encode(sealed.encrypt(values[name].encode("utf-8"))).decode("ascii")
        _request(
            "PUT",
            f"/repos/{ns.repo}/actions/secrets/{name}",
            token,
            {"encrypted_value": encrypted, "key_id": key_info["key_id"]},
        )
        print(f"[ok] {name}（{len(values[name])} 字符）")

    listing = _request("GET", f"/repos/{ns.repo}/actions/secrets", token)
    print(f"\n仓库现有 Secret 数量：{listing.get('total_count', 0)}")
    for item in listing.get("secrets", []):
        print(f"  - {item['name']}  更新于 {item['updated_at']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

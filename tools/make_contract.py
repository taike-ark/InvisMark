# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""生成跨端契约夹具（contract/）：图案金标准 + 图像金标准。

为什么需要
----------
算法在 Python（服务端/桌面）与 Dart（手机离线）各有一份实现。只要两端的
「码图案」（置乱顺序 + 扩频符号）或检波口径出现差异，就会出现「手机嵌入的图电脑
验不出」——历史上正是如此（Python 用 numpy PCG64，Dart 用 splitmix64）。
本脚本把**唯一真值**固化成 JSON 与 PNG，两端测试都必须通过：

    contract/pattern_vectors.json   图案金标准（FNV-1a 64 校验 + 头尾样本）
    contract/cases.json             图像用例清单
    contract/images/<case>.src.png  无水印原图（应判「未检出」）
    contract/images/<case>.wm.png   Python 嵌入的成图（Dart 必须能解出 trace）

用法（仓库根目录）::

    python tools/make_contract.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import image as imio  # noqa: E402
from invismark.core import pattern, pipeline, trace  # noqa: E402

OUT = ROOT / "contract"
SEED = 20260115
BASE = 1200
# 固定嵌入时刻（UTC）：让夹具生成完全确定，CI 才能校验「可复现」
FIXED_EMBED_AT = datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc)
M63 = (1 << 63) - 1
FNV_OFFSET = 0xCBF29CE484222325 & M63
FNV_PRIME = 0x100000001B3


def fnv1a64(data: bytes) -> int:
    """与 Dart 端 test/contract_test.dart 内同名函数逐位一致（63 位掩码）。"""
    h = FNV_OFFSET
    for b in data:
        h = ((h ^ b) * FNV_PRIME) & M63
    return h


# ------------------------------------------------------------------ 图案向量


def pattern_vectors() -> dict:
    seeds = [SEED, 1, 0xDEADBEEF]
    ks = [8, 14, 32]
    vectors = []
    for seed in seeds:
        order = pattern.scramble_order(seed)
        order_bytes = order.astype("<u2").tobytes()
        vectors.append(
            {
                "kind": "order",
                "seed": seed,
                "hash": fnv1a64(order_bytes),
                "head": [int(v) for v in order[:16]],
                "tail": [int(v) for v in order[-4:]],
                "is_permutation": True,
            }
        )
        for k in ks:
            used = pattern.BITS * k
            signs = pattern.spread_signs(seed, used)
            sign_bytes = bytes(int(v) + 1 for v in signs)  # -1/0/1 -> 0/1/2
            vectors.append(
                {
                    "kind": "signs",
                    "seed": seed,
                    "k": k,
                    "used": used,
                    "hash": fnv1a64(sign_bytes),
                    "sum": int(signs.sum()),
                    "abs_sum": int(np.abs(signs).sum()),
                    "head": [int(v) for v in signs[:24]],
                    "tail": [int(v) for v in signs[-8:]],
                }
            )
    return {"version": pattern.PATTERN_VERSION, "bits": pattern.BITS, "vectors": vectors}


# ------------------------------------------------------------------ 图像用例


def _doc() -> np.ndarray:
    """白底黑字文档：大面积平坦高光 + 硬边缘文字条（真实回归现场）。"""
    h, w = 900, 1200
    img = np.full((h, w, 3), 252, np.uint8)
    rng = np.random.default_rng(3)
    y = 40
    while y + 12 < h - 20:
        line_w = int(rng.integers(w // 3, w - 60))
        img[y : y + 9, 30 : 30 + line_w] = rng.integers(10, 60)
        y += int(rng.integers(16, 26))
    return img


def _photo() -> np.ndarray:
    """类照片：渐变 + 光斑 + 噪声，中频能量自然分布。"""
    h, w = 900, 1200
    rng = np.random.default_rng(7)
    x = np.linspace(0, 255, w, dtype=np.float32)[None, :]
    y = np.linspace(0, 255, h, dtype=np.float32)[:, None]
    base = 0.6 * x + 0.4 * y
    img = np.stack([base, base * 0.85 + 30.0, base * 0.7 + 55.0], axis=-1)
    yy, xx = np.mgrid[0:h, 0:w]
    for cx, cy, r, amp in ((w * 0.3, h * 0.4, min(h, w) * 0.25, 60), (w * 0.72, h * 0.62, min(h, w) * 0.18, -50)):
        mask = ((xx - cx) ** 2 + (yy - cy) ** 2) < r * r
        img[mask] += amp
    # 结构代替像素噪声：PNG 里纯噪声压不下去，而中频能量靠硬边就够
    for i in range(6):
        x0 = int(rng.integers(0, w - 160))
        y0 = int(rng.integers(0, h - 120))
        img[y0 : y0 + int(rng.integers(40, 120)), x0 : x0 + int(rng.integers(60, 160))] *= 0.55
    img += rng.normal(0, 1.5, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def _ui() -> np.ndarray:
    """浅色 UI 截图：卡片、圆角块、文字行——手机端最常见的一类输入。"""
    h, w = 1200, 750
    img = np.full((h, w, 3), 246, np.uint8)
    img[40:220, 24:376] = 255          # 白色卡片
    img[240:400, 24:376] = 255
    img[60:76, 44:200] = 30            # 标题条
    img[92:104, 44:320] = 96
    img[112:124, 44:300] = 96
    img[150:168, 44:180] = 40
    img[262:276, 44:180] = 30
    img[292:304, 44:340] = 120
    img[320:340, 44:150] = 210
    img[360:396, 44:120] = (34, 211, 238)
    return img


CASES = [
    {"name": "doc", "image": _doc, "note": "白底黑字文档（平坦高光 + 硬边缘）"},
    {"name": "photo", "image": _photo, "note": "类照片（渐变 + 光斑 + 噪声）"},
    {"name": "ui", "image": _ui, "note": "浅色 UI 截图（卡片 + 文字行）"},
]


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="生成跨端契约夹具")
    ap.add_argument("--out", default=str(ROOT / "contract"), help="输出目录（默认 contract/）")
    ns = ap.parse_args(argv)
    global OUT
    OUT = Path(ns.out).resolve()

    (OUT / "images").mkdir(parents=True, exist_ok=True)
    (OUT / "pattern_vectors.json").write_text(
        json.dumps(pattern_vectors(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    cases = []
    for spec in CASES:
        src = spec["image"]()
        # 固定嵌入时刻：追溯码里带分钟级时间戳，用 now() 会让每次生成的夹具都不同，
        # 「夹具可复现」这条 CI 检查就永远红。时间本身不参与算法，固定即可。
        code = trace.TraceCode.new("F13241", 7, embedded_at=FIXED_EMBED_AT)
        res = pipeline.embed(src, code, SEED, base_long_edge=BASE)

        src_path = OUT / "images" / f"{spec['name']}.src.png"
        wm_path = OUT / "images" / f"{spec['name']}.wm.png"
        imio.save(src_path, src)
        imio.save(wm_path, res.image)

        # 自检：Python 自己能解回来，且原图不误报
        got = pipeline.extract(res.image, SEED, base_long_edge=BASE, allow_legacy=False)
        clean = pipeline.extract(src, SEED, base_long_edge=BASE, allow_legacy=False)
        if not got.found or got.trace_id != code.hex:
            print(f"[FAIL] {spec['name']} 自检失败：{got.reason}")
            return 1
        if clean.found:
            print(f"[FAIL] {spec['name']} 原图误报")
            return 1

        cases.append(
            {
                "name": spec["name"],
                "note": spec["note"],
                "seed": SEED,
                "base_long_edge": BASE,
                "src": f"images/{spec['name']}.src.png",
                "wm": f"images/{spec['name']}.wm.png",
                "trace_id": code.hex,
                "psnr": round(res.psnr, 2),
                "corrected_bytes": got.corrected_bytes,
            }
        )
        print(
            f"[ok] {spec['name']:<6} {src.shape[1]}x{src.shape[0]} PSNR {res.psnr:5.2f} "
            f"k={res.blocks_per_bit} 纠错 {got.corrected_bytes}B"
        )

    (OUT / "cases.json").write_text(
        json.dumps(
            {
                "pattern_version": pattern.PATTERN_VERSION,
                "generated_by": "tools/make_contract.py",
                "cases": cases,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n已写入 {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

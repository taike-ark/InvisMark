# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""探针：文档/截图类图像（白底黑字）在不同基准分辨率下的纠错余量。

用来回答「截图这种主力场景，RS(64,24) 还剩多少余量」，也用来定 base/alpha 的档位。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import pipeline, trace  # noqa: E402

SEED = 20260115
CODE = trace.TraceCode.new("F13241", 7)


def doc_like(width: int, height: int, aa: bool = False) -> np.ndarray:
    img = np.full((height, width, 3), 252, np.uint8)
    rng = np.random.default_rng(3)
    y = 60
    while y + 12 < height - 40:
        line_w = int(rng.integers(width // 3, width - 80))
        img[y : y + 9, 40 : 40 + line_w] = rng.integers(10, 60)
        if aa:  # 抗锯齿：边缘加一档灰，贴近真实截图
            img[y + 9 : y + 10, 40 : 40 + line_w] = 170
        y += int(rng.integers(18, 30))
    return img


def main() -> int:
    cases = [
        ("900x1200 硬边", doc_like(900, 1200)),
        ("900x1200 抗锯齿", doc_like(900, 1200, aa=True)),
    ]
    for tag, img in cases:
        print(f"\n[{tag}] {img.shape[1]}x{img.shape[0]}")
        for base in (800, 1600, 2400):
            res = pipeline.embed(img, CODE, SEED, base_long_edge=base)
            got = pipeline.extract(res.image, SEED, base_long_edge=base)
            print(
                f"  base={base:<5} k={res.blocks_per_bit:<3} PSNR {res.psnr:5.2f} "
                f"检出 {'OK' if got.found else 'FAIL':<4} 纠错字节 {got.corrected_bytes:>2}/20"
                f"  BER {got.ber * 100:5.1f}%"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""实验脚本：验证「高光饱和导致符号破坏」是不是真实图片提取失败的主因。

做法：把 y 通道做高光压制（255 -> 255*k），给 ±amp 腾出头部空间，再嵌入并比较位 BER。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import image as imio  # noqa: E402
from invismark.core import pipeline, rs, trace  # noqa: E402

SEED = 20260115
CODE = trace.TraceCode.new("F13241", 7)
EXPECTED = rs.encode(CODE.to_bytes())
BITS = pipeline.BITS_PER_CODEWORD


def bit_ber(img: np.ndarray, base: int) -> float:
    y, _cb, _cr = imio.to_ycbcr(img)
    score, _used = pipeline._demodulate(y, base, BITS, SEED, 0)
    raw = np.zeros_like(score, dtype=np.uint8)
    raw[pipeline._scramble_order(SEED)] = (score > 0).astype(np.uint8)
    got = pipeline._bits_to_bytes(raw)
    diff = np.unpackbits(np.frombuffer(bytes(a ^ b for a, b in zip(got, EXPECTED)), np.uint8))
    return float(diff.sum()) / BITS


def tone_map(img: np.ndarray, k: float, bias: float = 0.0) -> np.ndarray:
    """高光压制：Y 通道乘 k（<1）并抬 bias，等价于把 255 压到 255k+bias，留出嵌入余量。"""
    y, cb, cr = imio.to_ycbcr(img)
    y2 = np.clip(y * k + bias, 0, 255)
    return imio.from_ycbcr(y2, cb, cr)


def main(argv=None) -> int:
    paths = argv[1:] if argv else ["../arch.png", "../orig_page.png", "../poster.png"]
    base = pipeline.BASE_LONG_EDGE
    print(f"base={base}  alpha={pipeline.DEFAULT_ALPHA}")
    for p in paths:
        src = imio.load(p)
        h, w = src.shape[:2]
        print(f"\n[{Path(p).name}] {w}x{h}")
        for k, bias in ((1.0, 0.0), (0.92, 2.0), (0.85, 3.0), (0.78, 4.0)):
            img = src if k == 1.0 else tone_map(src, k, bias)
            res = pipeline.embed(img, CODE, SEED, base_long_edge=base)
            ber = bit_ber(res.image, base)
            ok = pipeline.extract(res.image, SEED, base_long_edge=base)
            print(
                f"  高光压制 k={k:<4} bias={bias:<4} → BER {ber*100:5.1f}%  "
                f"PSNR {res.psnr:5.2f}  检出 {'OK' if ok.found else 'FAIL'}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

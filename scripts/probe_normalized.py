# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""实验：把检波器从「绝对 DCT 系数相关」换成「归一化 AC 系数相关」后误码率如何变化。

管线里 `_carrier()` 已经算出了 c = C(1,1)/‖AC‖，但嵌入与检波仍在**绝对系数**空间做相关；
真实图片的内容偏置远大于注入幅度，绝对空间 SNR 不够。这里并排比较两种检波器的位 BER。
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


def _transform(img: np.ndarray, base: int):
    """复刻 _demodulate 的前半段，返回 (c, energy, 绝对 C(1,1), lvl)。"""
    y, _cb, _cr = imio.to_ycbcr(img)
    h, w = y.shape
    bh, bw = pipeline._base_dims(h, w, base, 0)
    y_base = np.clip(imio.resize(y, bh, bw).astype(np.float64), 0, 255)
    lvl = pipeline._auto_level(bh, bw, 0)
    bands = pipeline._analyze(y_base, lvl)
    blocks = pipeline._to_blocks(bands[-1][0])
    coef = pipeline._dct_blocks(blocks)
    c, energy = pipeline._carrier(coef)
    return c, energy, coef[:, 1, 1].copy(), lvl


def _bits_from_score(score: np.ndarray) -> bytes:
    raw = np.zeros(score.shape[0], dtype=np.uint8)
    raw[pipeline._scramble_order(SEED)] = (score > 0).astype(np.uint8)
    return pipeline._bits_to_bytes(raw)


def ber_of(codeword: bytes) -> float:
    diff = np.unpackbits(np.frombuffer(bytes(a ^ b for a, b in zip(codeword, EXPECTED)), np.uint8))
    return float(diff.sum()) / BITS


def score_abs(amp: np.ndarray, energy: np.ndarray, k: int) -> np.ndarray:
    """现状：绝对系数相关（复刻 _demodulate 的核心步骤）。"""
    n_used = BITS * k
    signs = pipeline._spread_signs(SEED, n_used)
    a = amp[:n_used].copy()
    ok = energy[:n_used] > pipeline.MIN_AC_ENERGY
    if ok.any():
        a = a - float(np.mean(a[ok]))
    idx = np.arange(n_used) % BITS
    s = np.zeros(BITS)
    cnt = np.zeros(BITS)
    np.add.at(s, idx, a)
    np.add.at(cnt, idx, 1.0)
    a = a - (s / np.maximum(cnt, 1.0))[idx]
    score = np.zeros(BITS)
    np.add.at(score, idx, a * signs)
    return score


def score_norm(c: np.ndarray, energy: np.ndarray, k: int) -> np.ndarray:
    """改进：归一化 AC 系数 + 能量门限 + 两级偏置消除。"""
    n_used = BITS * k
    signs = pipeline._spread_signs(SEED, n_used)
    valid = energy[:n_used] > pipeline.MIN_AC_ENERGY
    v = c[:n_used].copy()
    if valid.any():
        v = v - float(np.mean(v[valid]))
    idx = np.arange(n_used) % BITS
    s = np.zeros(BITS)
    cnt = np.zeros(BITS)
    np.add.at(s, idx, np.where(valid, v, 0.0))
    np.add.at(cnt, idx, valid.astype(float))
    v = np.where(valid, v - (s / np.maximum(cnt, 1.0))[idx], 0.0)
    score = np.zeros(BITS)
    np.add.at(score, idx, v * signs)
    return score


def main(argv=None) -> int:
    paths = argv[1:] if argv else ["../arch.png", "../orig_page.png", "../poster.png"]
    base = pipeline.BASE_LONG_EDGE
    for p in paths:
        for tag, tone in (("原图", None), ("高光压制0.85", 0.85)):
            src = imio.load(p)
            if tone:
                y, cb, cr = imio.to_ycbcr(src)
                src = imio.from_ycbcr(np.clip(y * tone + 3, 0, 255), cb, cr)
            res = pipeline.embed(src, CODE, SEED, base_long_edge=base)
            c, energy, amp, lvl = _transform(res.image, base)
            k = energy.shape[0] // BITS
            ba = ber_of(_bits_from_score(score_abs(amp, energy, k)))
            bb = ber_of(_bits_from_score(score_norm(c, energy, k)))
            print(
                f"[{Path(p).name}] {tag:<12} lvl={lvl} k={k:<3} "
                f"绝对空间 BER {ba*100:5.1f}%   归一化 BER {bb*100:5.1f}%"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

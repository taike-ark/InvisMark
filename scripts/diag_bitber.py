# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""诊断：为什么某张图提不出来（逐比特误码率 + 饱和/重采样归因）。

用法::

    python scripts/diag_bitber.py 图片.png [--base 2400] [--alpha 0.6]
"""

from __future__ import annotations

import argparse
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


def bit_ber(img: np.ndarray, base: int, seed: int = SEED) -> tuple[float, np.ndarray, int]:
    y, _cb, _cr = imio.to_ycbcr(img)
    score, used = pipeline._demodulate(y, base, BITS, seed, 0)
    bits = (score > 0).astype(np.uint8)
    raw = np.zeros_like(bits)
    raw[pipeline._scramble_order(seed)] = bits
    got = pipeline._bits_to_bytes(raw)
    diff = np.unpackbits(np.frombuffer(bytes(a ^ b for a, b in zip(got, EXPECTED)), np.uint8))
    return float(diff.sum()) / BITS, score, used


def img_stats(rgb: np.ndarray) -> str:
    y, _cb, _cr = imio.to_ycbcr(rgb)
    white = float((y >= 250).mean() * 100)
    black = float((y <= 5).mean() * 100)
    return f"近白 {white:5.1f}%  近黑 {black:5.1f}%  亮度std {y.std():5.1f}"


def run(tag: str, rgb: np.ndarray, base: int, alpha: float) -> dict:
    res = pipeline.embed(rgb, CODE, SEED, alpha=alpha, base_long_edge=base)
    ber, score, used = bit_ber(res.image, base)
    ok = pipeline.extract(res.image, SEED, base_long_edge=base)
    print(
        f"  {tag:<28} 位BER {ber*100:5.1f}%  块/比特 {res.blocks_per_bit:<3} "
        f"PSNR {res.psnr:5.2f}  检出 {'OK' if ok.found else 'FAIL'}"
        f"{'' if ok.found else '  (' + ok.reason + ')'}"
    )
    return {"tag": tag, "ber": ber, "found": ok.found}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?")
    ap.add_argument("--synth", metavar="WxH", help="用合成图代替文件，考察分辨率因素")
    ap.add_argument("--base", type=int, default=pipeline.BASE_LONG_EDGE)
    ap.add_argument("--alpha", type=float, default=pipeline.DEFAULT_ALPHA)
    ns = ap.parse_args(argv)

    if ns.synth:
        from tests.support import synth

        w, h = (int(v) for v in ns.synth.lower().split("x"))
        src = synth(w, h, seed=0)
        ns.image = f"synth {w}x{h}"
    else:
        src = imio.load(ns.image)
    h, w = src.shape[:2]
    print(f"\n[{Path(ns.image).name}] {w}x{h}  base={ns.base}  alpha={ns.alpha}")
    print(f"  {img_stats(src)}")

    rows = []
    rows.append(run("原图直接嵌入", src, ns.base, ns.alpha))

    # 先把图缩到基准长边，消除「缩回原分辨率」的重采样往返
    f = ns.base / max(h, w)
    pre = imio.resize(src, max(8, round(h * f)), max(8, round(w * f)))
    rows.append(run("先缩到基准长边再嵌入", pre, ns.base, ns.alpha))

    for a in (0.3, 0.9):
        rows.append(run(f"alpha={a}", src, ns.base, a))

    print("\n  结论提示：若「原图」FAIL 而「先缩到基准」OK，说明是缩放往返（base≠原尺寸）的锅；")
    print("            若两者都 FAIL 且近白/近黑占比高，说明是饱和区截断破坏符号；")
    print("            若只有大 alpha 才 OK，说明扩频幅度不够，需要提高 alpha 或降 base。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

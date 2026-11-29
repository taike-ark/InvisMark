# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""真实图片检出复核：嵌入 → PNG / JPEG（4:4:4、4:2:0）/ 缩放 → 提取。

用法::

    python scripts/real_image_check.py 图片1.png [图片2.jpg ...] [--base 2400] [--alpha 0.6]

和 tests/test_pipeline.py 的区别：那边用合成图（平滑渐变），这里用真实照片/截图，
能暴露「内容偏置」「文字边缘」「JPEG 色度下采样」造成的真实失败。
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import image as imio  # noqa: E402
from invismark.core import pipeline, trace  # noqa: E402

SEED = 20260115
CODE = trace.TraceCode.new("F13241", 7)


def _jpeg(rgb: np.ndarray, quality: int, subsampling: int) -> np.ndarray:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(rgb)).save(
        buf, format="JPEG", quality=quality, subsampling=subsampling
    )
    return imio.load_bytes(buf.getvalue())


def _resize_long_edge(rgb: np.ndarray, long_edge: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    f = long_edge / max(h, w)
    return imio.resize(rgb, max(1, round(h * f)), max(1, round(w * f))).astype(np.uint8)


def report(label: str, rgb: np.ndarray, res: pipeline.ExtractResult, seed: int) -> bool:
    mark = "OK  " if res.found else "FAIL"
    ok = res.found and res.trace_id == CODE.hex
    detail = res.reason if not res.found else f"{res.trace_id} corr={res.corrected_bytes}B ber={res.ber:.3f}"
    print(f"  {mark} {label:<22} blocks={res.blocks_used:<6} {detail}")
    return ok


def check_image(path: Path, base: int, alpha: float) -> dict:
    rgb = imio.load(path)
    h, w = rgb.shape[:2]
    print(f"\n[{path.name}] {w}x{h}")

    res = pipeline.embed(rgb, CODE, SEED, alpha=alpha, base_long_edge=base)
    print(
        f"  embed {res.elapsed_ms:6.0f}ms  PSNR {res.psnr:5.2f}  SSIM {res.ssim:.4f}  "
        f"base={res.base_size[1]}x{res.base_size[0]}  k={res.blocks_per_bit}"
    )
    emb = res.image
    rows = {}

    def run(label, img):
        got = pipeline.extract(img, SEED, base_long_edge=base)
        rows[label] = report(label, img, got, SEED)

    run("原始 PNG", emb)
    if imio._pillow() is None:
        print("  （未安装 Pillow，跳过 JPEG 场景：pip install pillow）")
    else:
        run("JPEG q95 4:4:4", _jpeg(emb, 95, 0))
        run("JPEG q85 4:2:0", _jpeg(emb, 85, 2))
        run("JPEG q75 4:2:0", _jpeg(emb, 75, 2))
        run("长边 1280 JPEG q85", _jpeg(_resize_long_edge(emb, 1280), 85, 2))
    run("缩小 0.5x", _resize_long_edge(emb, max(h, w) // 2))
    run("长边 1280 PNG", _resize_long_edge(emb, 1280))

    # 对照：错 seed / 无水印图不该误报
    wrong = pipeline.extract(emb, SEED + 1, base_long_edge=base)
    print(f"  {'OK  ' if not wrong.found else '误报'} 错 seed 应不检出        found={wrong.found}")
    clean = pipeline.extract(imio.load(path), SEED, base_long_edge=base)
    print(f"  {'OK  ' if not clean.found else '误报'} 无水印原图应不检出      found={clean.found}")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--base", type=int, default=pipeline.BASE_LONG_EDGE)
    ap.add_argument("--alpha", type=float, default=pipeline.DEFAULT_ALPHA)
    ns = ap.parse_args(argv)

    all_rows = []
    for p in ns.images:
        path = Path(p)
        if not path.exists():
            print(f"跳过（不存在）：{p}")
            continue
        all_rows.append(check_image(path, ns.base, ns.alpha))

    if all_rows:
        keys = list(all_rows[0].keys())
        print("\n汇总（列 = 图片，行 = 处理后是否检出）")
        head = "  " + "场景".ljust(22) + "".join(f"#{i + 1}".ljust(6) for i in range(len(all_rows)))
        print(head)
        for k in keys:
            print("  " + k.ljust(22) + "".join(("OK" if r[k] else "FAIL").ljust(6) for r in all_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

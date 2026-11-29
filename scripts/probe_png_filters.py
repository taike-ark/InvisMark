# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""验证自家 PNG 解码器能否无损读回「别的工具写出的 PNG」。

自家 encoder 只写一部分滤镜，测不出 Sub/Average/Paeth 的边界；而 Photoshop / Pillow /
系统截图导出的 PNG 大量使用 Paeth。这里用 Pillow 重编码（它走 libpng 自适应滤镜），
再用 imio 解码并逐像素对比；任何不一致都会让「跨工具传回来的图」直接验不出水印。
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from invismark.core import image as imio  # noqa: E402
from invismark.core import png  # noqa: E402


def compare(tag: str, src: np.ndarray, data: bytes) -> bool:
    try:
        got = png.decode(data)
    except Exception as exc:  # noqa: BLE001
        print(f"  {tag:<26} 解码失败: {exc}")
        return False
    if got.shape != src.shape:
        print(f"  {tag:<26} 尺寸不一致 {got.shape} != {src.shape}")
        return False
    diff = np.abs(got.astype(np.int16) - src.astype(np.int16))
    n = int((diff > 0).sum())
    print(f"  {tag:<26} 不一致像素 {n:>9} ({n / diff.size * 100:6.3f}%)  maxΔ {int(diff.max())}")
    return n == 0


def main(argv=None) -> int:
    from PIL import Image

    paths = argv[1:] if argv else ["../arch.png", "../orig_page.png"]
    ok = True
    for p in paths:
        src = imio.load(p)
        h, w = src.shape[:2]
        print(f"[{Path(p).name}] {w}x{h}")
        for tag, kwargs in (
            ("libpng 默认", {}),
            ("optimize=True", {"optimize": True}),
            ("compress_level=9", {"compress_level": 9}),
        ):
            buf = io.BytesIO()
            Image.fromarray(np.ascontiguousarray(src)).save(buf, format="PNG", **kwargs)
            ok &= compare(tag, src, buf.getvalue())

        # 纯色 + 硬边（最容易触发 Sub/Paeth 的合成图）
        solid = np.zeros((120, 160, 3), np.uint8)
        solid[:, :] = (245, 245, 245)
        solid[40:80, 30:130] = (12, 18, 30)
        buf = io.BytesIO()
        Image.fromarray(solid).save(buf, format="PNG")
        ok &= compare("纯色+硬边合成图", solid, buf.getvalue())

    print("\n结论：" + ("全部一致（无损）" if ok else "存在不一致 → 解码器滤镜回放有 bug"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

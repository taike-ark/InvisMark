# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""PNG 编解码回归：重点是 Sub / Average / Paeth 三种非线性滤镜的无损回放。

历史 bug（2026-11-29）：解码器的 Paeth/Average 分支把 numpy 的 uint8 标量直接相加，
发生 8 位回绕，用 Pillow 重存的 PNG 解码后 47% 像素是垃圾 —— 表现就是
「别人的工具过一遍，水印就验不出来了」。这里用手工构造的滤镜行把它钉死。
"""

from __future__ import annotations

import struct
import unittest
import zlib

import numpy as np

from invismark.core import png

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(ctype: bytes, body: bytes) -> bytes:
    return (
        struct.pack(">I", len(body))
        + ctype
        + body
        + struct.pack(">I", zlib.crc32(ctype + body) & 0xFFFFFFFF)
    )


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def encode_with_filter(img: np.ndarray, ftype: int) -> bytes:
    """把 RGB 图按指定滤镜类型逐行编码成 PNG（正向预测，与解码器对偶）。"""
    h, w = img.shape[:2]
    bpp = 3
    stride = w * bpp
    raw = bytearray()
    prev = bytes(stride)
    for y in range(h):
        row = img[y].tobytes()
        raw.append(ftype)
        if ftype == 0:
            raw += row
        else:
            out = bytearray(stride)
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if ftype == 1:
                    pred = a
                elif ftype == 2:
                    pred = b
                elif ftype == 3:
                    pred = (a + b) >> 1
                else:
                    pred = _paeth(a, b, c)
                out[i] = (row[i] - pred) & 0xFF
            raw += out
        prev = row
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (
        PNG_SIG
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


def sample_image(h: int = 24, w: int = 32) -> np.ndarray:
    rng = np.random.default_rng(7)
    img = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
    # 加一条纯色区与一条渐变，覆盖「平坦 → 预测器退化」的边界
    img[: h // 4] = 250
    img[:, w // 2 :] = np.linspace(0, 255, w - w // 2, dtype=np.uint8)[None, :, None]
    return img


class PngFilterTest(unittest.TestCase):
    def test_all_filter_types_are_lossless(self):
        img = sample_image()
        for ftype in (0, 1, 2, 3, 4):
            with self.subTest(filter=ftype):
                data = encode_with_filter(img, ftype)
                got = png.decode(data)
                np.testing.assert_array_equal(got, img)

    def test_own_encoder_roundtrip(self):
        img = sample_image(64, 96)
        got = png.decode(png.encode(img))
        np.testing.assert_array_equal(got, img)

    def test_uint8_wraparound_regression(self):
        """整行 255 的 Paeth 行：曾因 uint8 回绕被解成 0。"""
        img = np.full((8, 8, 3), 255, np.uint8)
        img[3:, :] = 0
        got = png.decode(encode_with_filter(img, 4))
        np.testing.assert_array_equal(got, img)


if __name__ == "__main__":
    unittest.main()

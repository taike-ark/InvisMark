# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""跨端契约测试（Python 侧）：与 contract/ 夹具、与 Dart 端产物互相验证。

三条契约：

1. **图案金标准** —— ``pattern_vectors.json`` 里的 FNV-1a 64 校验值必须能被本地实现复现，
   说明 splitmix64 图案没有漂移（Dart 端有同名校验，见 apps/mobile/test/contract_test.dart）。
2. **图像金标准** —— Python 嵌入的成图，Python 必须能解回同一 trace；原图不得误报。
3. **反向契约** —— 若 Flutter 测试已落盘 ``apps/mobile/build/contract_dart/dart.wm.png``，
   Python 必须能解出 Dart 嵌入的 trace（手机嵌入 → 电脑验证）。

没有 contract/ 时跳过而非失败，方便只跑算法测试的场景。
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from invismark.core import image as imio
from invismark.core import pattern, pipeline

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contract"
DART_OUT = ROOT / "apps" / "mobile" / "build" / "contract_dart"

_M63 = (1 << 63) - 1
_FNV_OFFSET = 0xCBF29CE484222325 & _M63
_FNV_PRIME = 0x100000001B3


def fnv1a64(data: bytes) -> int:
    h = _FNV_OFFSET
    for b in data:
        h = ((h ^ b) * _FNV_PRIME) & _M63
    return h


@unittest.skipUnless(CONTRACT.exists(), "contract/ 未生成：python tools/make_contract.py")
class PatternContractTest(unittest.TestCase):
    def test_vectors_reproduce(self):
        doc = json.loads((CONTRACT / "pattern_vectors.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["version"], pattern.PATTERN_VERSION)
        self.assertEqual(doc["bits"], pattern.BITS)

        for v in doc["vectors"]:
            if v["kind"] == "order":
                order = pattern.scramble_order(v["seed"])
                self.assertEqual(sorted(order.tolist()), list(range(pattern.BITS)))
                self.assertEqual(fnv1a64(order.astype("<u2").tobytes()), v["hash"])
                self.assertEqual([int(x) for x in order[:16]], v["head"])
                self.assertEqual([int(x) for x in order[-4:]], v["tail"])
            else:
                signs = pattern.spread_signs(v["seed"], v["used"])
                self.assertEqual(int(signs.sum()), v["sum"])
                self.assertEqual(int(np.abs(signs).sum()), v["abs_sum"])
                self.assertEqual(
                    fnv1a64(bytes(int(s) + 1 for s in signs)), v["hash"]
                )
                self.assertEqual([int(x) for x in signs[:24]], v["head"])


@unittest.skipUnless(CONTRACT.exists(), "contract/ 未生成：python tools/make_contract.py")
class ImageContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = json.loads((CONTRACT / "cases.json").read_text(encoding="utf-8"))
        cls.cases = doc["cases"]

    def test_python_embedded_images_still_decode(self):
        for case in self.cases:
            with self.subTest(case=case["name"]):
                img = imio.load(CONTRACT / case["wm"])
                got = pipeline.extract(
                    img,
                    case["seed"],
                    base_long_edge=case["base_long_edge"],
                    allow_legacy=False,
                )
                self.assertTrue(got.found, f"{case['name']} 解不出：{got.reason}")
                self.assertEqual(got.trace_id, case["trace_id"])
                self.assertEqual(got.pattern_version, pattern.PATTERN_VERSION)

    def test_unmarked_images_are_rejected(self):
        for case in self.cases:
            with self.subTest(case=case["name"]):
                img = imio.load(CONTRACT / case["src"])
                got = pipeline.extract(
                    img,
                    case["seed"],
                    base_long_edge=case["base_long_edge"],
                    allow_legacy=False,
                )
                self.assertFalse(got.found, f"{case['name']} 原图误报")


class ReverseContractTest(unittest.TestCase):
    """手机（Dart）嵌入 → 桌面/服务端（Python）验证。"""

    def test_dart_embedded_image_decodes_in_python(self):
        meta_path = DART_OUT / "dart_case.json"
        if not meta_path.exists():
            self.skipTest("Dart 侧未落盘：先跑 apps/mobile 的 flutter test")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        img = imio.load(DART_OUT / meta["image"])
        got = pipeline.extract(
            img,
            meta["seed"],
            base_long_edge=meta["base_long_edge"],
            allow_legacy=False,
        )
        self.assertTrue(got.found, f"无法解开 Dart 嵌入的图：{got.reason}")
        self.assertEqual(got.trace_id, meta["trace_id"])


if __name__ == "__main__":
    unittest.main()

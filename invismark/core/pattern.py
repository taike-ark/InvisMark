# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""码图案生成器：**跨实现唯一随机源契约**（splitmix64 + Fisher–Yates）。

为什么要有这个模块
------------------
算法需要两个确定性"图案"：

1. ``scramble_order(seed)``  —— 512 个比特的置乱顺序（嵌入打乱、提取还原）；
2. ``spread_signs(seed, used)`` —— 每个块一个 ±1 扩频符号，组内正负严格平衡。

图案由 seed 唯一决定，**两端必须逐位一致**，否则「手机嵌入的图电脑验不出」。
历史实现里 Python 用 numpy PCG64、Dart 用 splitmix64，图案天然不互认
（见 mobile 引擎旧注释），跨端溯源形同虚设。

本模块把 splitmix64 定义为规范实现：Python 与 Dart（``apps/mobile/lib/core/pattern.dart``）
各写一份同样的 20 行，并用 ``contract/pattern_vectors.json`` 的金标准向量互相钉死。
任何一端改动算法都会立刻被该向量测试抓住。

兼容性
------
v1（numpy PCG64）图案仍然保留在 ``legacy_*`` 里，仅供**提取**存量图片；
新嵌入一律使用 v2（本模块）。提取时先试 v2，失败再回退 v1。
"""

from __future__ import annotations

import numpy as np

BITS = 512  # RS(64,24) 码字比特数

_M63 = (1 << 63) - 1
_GOLDEN = 0x9E3779B97F4A7C15
_M1 = 0xBF58476D1CE4E5B9
_M2 = 0x94D049BB133111EB

PATTERN_VERSION = 2


class _Rng:
    """splitmix64，与 Dart 侧 ``_Rng`` 逐位一致（63 位掩码，避免符号问题）。"""

    __slots__ = ("_state",)

    def __init__(self, seed: int) -> None:
        self._state = int(seed) & _M63

    def next(self) -> int:
        s = (self._state + _GOLDEN) & _M63
        self._state = s
        z = s
        z = ((z ^ (z >> 30)) * _M1) & _M63
        z = ((z ^ (z >> 27)) * _M2) & _M63
        return (z ^ (z >> 31)) & _M63

    def next_int(self, bound: int) -> int:
        return self.next() % bound


def scramble_order(seed: int, bits: int = BITS) -> np.ndarray:
    """Fisher–Yates 降序洗牌，返回长度 ``bits`` 的置乱索引。"""
    rng = _Rng(int(seed) ^ 0x5EED5EED)
    order = list(range(bits))
    for i in range(bits - 1, 0, -1):
        j = rng.next_int(i + 1)
        order[i], order[j] = order[j], order[i]
    return np.asarray(order, dtype=np.int64)


def spread_signs(seed: int, used: int, bits: int = BITS) -> np.ndarray:
    """每比特的 k 个块内正负严格相等，再按种子洗牌。

    扁平化布局：``index = b + j * bits``（``b`` 为比特号，``j`` 为该比特第几个块），
    与 ``pipeline._to_blocks`` 的块序一致。
    """
    k = used // bits
    keep = 2 * (k // 2)
    base = np.zeros(k, dtype=np.float64)
    base[: keep // 2] = -1.0
    base[keep // 2 : keep] = 1.0

    rng = _Rng(int(seed) ^ 0xA11CE)
    rows = [base.copy() for _ in range(bits)]
    for row in rows:
        for i in range(k - 1, 0, -1):
            j = rng.next_int(i + 1)
            row[i], row[j] = row[j], row[i]

    signs = np.zeros(bits * k, dtype=np.float64)
    for j in range(k):
        for b in range(bits):
            idx = b + j * bits
            if idx < used:
                signs[idx] = rows[b][j]
    return signs


# --------------------------------------------------------------- 兼容层（只读）


def legacy_scramble_order(seed: int, bits: int = BITS) -> np.ndarray:
    """v1：numpy PCG64 置乱顺序，仅用于解开存量图片。"""
    rng = np.random.default_rng(int(seed) & 0xFFFFFFFFFFFFFFFF)
    return rng.permutation(bits)


def legacy_spread_signs(seed: int, used: int, bits: int = BITS) -> np.ndarray:
    """v1：numpy PCG64 扩频符号，仅用于解开存量图片。"""
    k = used // bits
    keep = 2 * (k // 2)
    base = np.zeros(k)
    base[: keep // 2] = -1.0
    base[keep // 2 : keep] = 1.0
    signs = np.tile(base, (bits, 1))
    rng = np.random.default_rng((int(seed) & 0xFFFFFFFFFFFFFFFF) ^ 0xA11CE)
    for row in signs:
        rng.shuffle(row)
    return signs.T.reshape(-1)

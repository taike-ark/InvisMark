// 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
//
// 码图案生成器（Dart 侧）：与 Python 端 invismark/core/pattern.py 逐位一致。
//
// 规范：splitmix64（63 位掩码）+ Fisher–Yates 降序洗牌。
// 金标准向量：contract/pattern_vectors.json，两端测试都必须通过它——
// 任何一端改了算法，跨端溯源立刻断链，必须在 CI 里被抓住。

import 'dart:typed_data';

/// 码字比特数，与 RS(64,24) 一致。
const int patternBits = 512;

/// 当前图案版本。v1 是历史 numpy PCG64 实现（仅 Python 端保留，用于解开存量图片）。
const int patternVersion = 2;

const int _m63 = 0x7FFFFFFFFFFFFFFF;
const int _golden = 0x9E3779B97F4A7C15;
const int _mul1 = 0xBF58476D1CE4E5B9;
const int _mul2 = 0x94D049BB133111EB;

/// splitmix64：确定、跨平台、跨语言一致的伪随机源。
class PatternRng {
  PatternRng(int seed) : _state = seed & _m63;

  int _state;

  int next() {
    final int s = (_state + _golden) & _m63;
    _state = s;
    int z = s;
    z = ((z ^ (z >> 30)) * _mul1) & _m63;
    z = ((z ^ (z >> 27)) * _mul2) & _m63;
    return (z ^ (z >> 31)) & _m63;
  }

  int nextInt(int bound) => next() % bound;
}

/// 图案接口：**只暴露两个确定性的纯函数**，实现细节全部藏在类内。
class PatternCodec {
  PatternCodec._();

  /// 512 个比特的置乱顺序（嵌入打乱、提取还原用同一份）。
  static List<int> scrambleOrder(int seed, {int bits = patternBits}) {
    final PatternRng rng = PatternRng(seed ^ 0x5EED5EED);
    final List<int> order = List<int>.generate(bits, (int i) => i);
    for (int i = bits - 1; i > 0; i--) {
      final int j = rng.nextInt(i + 1);
      final int t = order[i];
      order[i] = order[j];
      order[j] = t;
    }
    return order;
  }

  /// 每比特 k 个块内 ±1 严格平衡的扩频符号；扁平布局 index = b + j * bits。
  static Int8List spreadSigns(int seed, int used, {int bits = patternBits}) {
    final int k = used ~/ bits;
    final int keep = 2 * (k ~/ 2);
    final List<int> base = List<int>.filled(k, 0);
    for (int j = 0; j < keep ~/ 2; j++) {
      base[j] = -1;
    }
    for (int j = keep ~/ 2; j < keep; j++) {
      base[j] = 1;
    }

    final PatternRng rng = PatternRng(seed ^ 0xA11CE);
    final List<List<int>> rows =
        List<List<int>>.generate(bits, (int b) => List<int>.from(base));
    for (final List<int> row in rows) {
      for (int i = k - 1; i > 0; i--) {
        final int j = rng.nextInt(i + 1);
        final int t = row[i];
        row[i] = row[j];
        row[j] = t;
      }
    }

    final Int8List signs = Int8List(used);
    for (int j = 0; j < k; j++) {
      for (int b = 0; b < bits; b++) {
        final int idx = b + j * bits;
        if (idx < used) signs[idx] = rows[b][j];
      }
    }
    return signs;
  }
}

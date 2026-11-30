// 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
//
// 跨端契约测试：手机端（Dart）必须与契约夹具（contract/，由 Python 生成）一致。
//
// 1) 图案金标准：splitmix64 + Fisher–Yates 的输出必须逐位相同（FNV-1a 64 校验）；
// 2) 图像金标准：Python 嵌入的成图，Dart 必须能解出同一个 trace；原图必须不误报。
//
// 为什么要它：算法在两端各有一份实现，历史上就因为「随机源不同 + 检波口径不同」
// 导致手机嵌入的图电脑验不出。这组测试是防止再次漂移的唯一闸门。

import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:invismark_mobile/core/pattern.dart';
import 'package:invismark_mobile/core/png_codec.dart';
import 'package:invismark_mobile/core/trace_codec.dart';
import 'package:invismark_mobile/core/watermark.dart';

const int _m63 = 0x7FFFFFFFFFFFFFFF;
const int _fnvOffset = 0xCBF29CE484222325 & _m63;
const int _fnvPrime = 0x100000001B3;

/// 与 tools/make_contract.py 的 fnv1a64 逐位一致（63 位掩码）。
int fnv1a64(List<int> data) {
  int h = _fnvOffset;
  for (final int b in data) {
    h = ((h ^ (b & 0xFF)) * _fnvPrime) & _m63;
  }
  return h;
}

Directory get _contractDir => Directory('../../contract');

Map<String, dynamic> _readJson(String name) =>
    jsonDecode(File('${_contractDir.path}/$name').readAsStringSync())
        as Map<String, dynamic>;

void main() {
  setUpAll(() {
    if (!_contractDir.existsSync()) {
      fail('contract/ 不存在：请先在仓库根目录执行 python tools/make_contract.py');
    }
  });

  group('图案金标准（跨端唯一随机源）', () {
    test('pattern_vectors.json 全部命中', () {
      final Map<String, dynamic> doc = _readJson('pattern_vectors.json');
      expect(doc['version'], patternVersion);
      expect(doc['bits'], patternBits);

      final List<dynamic> vectors = doc['vectors'] as List<dynamic>;
      expect(vectors, isNotEmpty);

      for (final dynamic raw in vectors) {
        final Map<String, dynamic> v = raw as Map<String, dynamic>;
        final int seed = v['seed'] as int;

        if (v['kind'] == 'order') {
          final List<int> order = PatternCodec.scrambleOrder(seed);
          expect(order.length, patternBits);
          expect(order.toSet().length, patternBits, reason: '置乱必须是排列');

          final Uint8List bytes = Uint8List(order.length * 2);
          final ByteData view = ByteData.view(bytes.buffer);
          for (int i = 0; i < order.length; i++) {
            view.setUint16(i * 2, order[i], Endian.little);
          }
          expect(fnv1a64(bytes), v['hash'], reason: 'order hash seed=$seed');
          expect(order.take(16).toList(), v['head']);
          expect(order.sublist(order.length - 4), v['tail']);
        } else {
          final int k = v['k'] as int;
          final int used = v['used'] as int;
          final Int8List signs = PatternCodec.spreadSigns(seed, used);
          expect(signs.length, used);

          final int sum = signs.fold<int>(0, (int a, int b) => a + b);
          final int absSum = signs.fold<int>(0, (int a, int b) => a + b.abs());
          expect(sum, v['sum']);
          expect(absSum, v['abs_sum']);
          expect(
            fnv1a64(signs.map((int s) => s + 1).toList()),
            v['hash'],
            reason: 'signs hash seed=$seed k=$k',
          );
          expect(signs.take(24).toList(), v['head']);
          expect(signs.sublist(signs.length - 8), v['tail']);
        }
      }
    });
  });

  group('图像金标准（Python 嵌入 → Dart 提取）', () {
    final Map<String, dynamic> doc = _readJson('cases.json');
    final List<dynamic> cases = doc['cases'] as List<dynamic>;

    test('至少覆盖三种真实形态', () => expect(cases.length, greaterThanOrEqualTo(3)));

    for (final dynamic raw in cases) {
      final Map<String, dynamic> c = raw as Map<String, dynamic>;
      final String name = c['name'] as String;
      final int seed = c['seed'] as int;
      final int base = c['base_long_edge'] as int;
      final String expected = c['trace_id'] as String;

      test('$name：成图应解出 trace', () {
        final Uint8List wmBytes = File('${_contractDir.path}/${c['wm']}').readAsBytesSync();
        final ImageData wm = PngCodec.decode(wmBytes);
        final ExtractOutcome out =
            WatermarkEngine.extract(wm, seed, baseLongEdge: base);

        expect(out.found, isTrue, reason: '未检出：${out.reason}');
        expect(out.trace?.hex, expected);
        expect(out.ber, lessThan(0.5));
      });

      test('$name：原图应不误报', () {
        final Uint8List srcBytes =
            File('${_contractDir.path}/${c['src']}').readAsBytesSync();
        final ImageData src = PngCodec.decode(srcBytes);
        final ExtractOutcome out =
            WatermarkEngine.extract(src, seed, baseLongEdge: base);
        expect(out.found, isFalse, reason: '无水印原图被误判为有码');
      });
    }
  });

  group('反向契约（Dart 嵌入 → 供 Python 校验）', () {
    test('Dart 嵌入的成图落盘，Python 侧必须能解出', () {
      final Map<String, dynamic> doc = _readJson('cases.json');
      final Map<String, dynamic> c =
          (doc['cases'] as List<dynamic>).first as Map<String, dynamic>;
      final int seed = c['seed'] as int;
      final int base = c['base_long_edge'] as int;

      final ImageData src =
          PngCodec.decode(File('${_contractDir.path}/${c['src']}').readAsBytesSync());
      final TraceCode code = TraceCode.newCode(
        resourceCode: 'F13241',
        userIndex: 7,
        embeddedAt: DateTime.utc(2026, 11, 30),
      );
      final EmbedOutcome out = WatermarkEngine.embed(src, code, seed, baseLongEdge: base);
      final Uint8List png = PngCodec.encode(out.image);

      // 自证：编码 → 解码 → 提取 仍然命中
      final ExtractOutcome reread = WatermarkEngine.extract(
        PngCodec.decode(png),
        seed,
        baseLongEdge: base,
      );
      expect(reread.found, isTrue, reason: '自读回失败：${reread.reason}');
      expect(reread.trace?.hex, code.hex);

      // 落盘给 Python 校验（build/ 已被 gitignore）
      final Directory dir = Directory('build/contract_dart');
      dir.createSync(recursive: true);
      File('${dir.path}/dart.wm.png').writeAsBytesSync(png);
      File('${dir.path}/dart_case.json').writeAsStringSync(
        const JsonEncoder.withIndent('  ').convert(<String, dynamic>{
          'seed': seed,
          'base_long_edge': base,
          'trace_id': code.hex,
          'image': 'dart.wm.png',
          'generated_by': 'apps/mobile/test/contract_test.dart',
        }),
      );
    });
  });
}

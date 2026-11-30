# 领域词汇与不变量（CONTEXT）

本文件是全项目共享的语言。改代码前先在这里对齐词义——术语漂移是架构腐化的起点。

## 一、核心名词

| 术语 | 含义 | 代码位置 |
|---|---|---|
| **追溯码（trace_id）** | 24 字节载荷，把「谁、哪份资源、哪一分钟」压进固定长度里 | `invismark/core/trace.py`、`apps/mobile/lib/core/trace_codec.dart` |
| **资源码（resource_code）** | 6 位 base36，标识被保护的素材/图纸，用户可见 | 同上 |
| **用户索引（user_index）** | u16 整数，索引到映射表；**水印里不放明文身份** | `invismark/store.py` |
| **种子（seed）** | 决定码图案的整数；换租户换种子，等于换一把锁 | `invismark/config.py::Settings.seed_for` |
| **码图案（pattern）** | 由种子派生的两样东西：512 比特置乱顺序 + 每块 ±1 扩频符号 | `invismark/core/pattern.py`、`apps/mobile/lib/core/pattern.dart` |
| **载体系数（carrier）** | 归一化中频系数 `c = C(1,1)/‖AC‖`，水印真正改写的量 | `pipeline._carrier` |
| **基准图（base）** | 缩放到固定长边后做变换的工作图；桌面/服务端 2400，契约夹具 1200 | `pipeline._base_dims` |
| **扩频（spread）** | 一个比特铺在 k 个块上用 ±1 累加，k 越大越抗干扰 | `pipeline._spread_signs` |
| **检出 / 未检出（fail-open）** | 提取失败返回 `found=false` 而不是抛异常；批量检测不允许中断 | `pipeline.extract` |
| **证据包（evidence）** | 原图哈希 + 成图哈希 + 审计链 + 清单，离线可验 | `invismark/evidence.py` |
| **离线号段（reserve）** | 桌面端断网时预分配的 trace_id 批次 | `service.reserve` |

## 二、不可违反的不变量

1. **图案跨端一致**：同一 seed 在 Python 与 Dart 必须产生逐位相同的置乱顺序与扩频符号。
   由 `contract/pattern_vectors.json` 与两侧测试钉死；改算法必须同时升 `pattern.PATTERN_VERSION`。
2. **水印不含明文个人信息**：只放 user_index，映射表留在服务端。
3. **提取 fail-open**：任何失败路径都返回 `found=false` + 原因，绝不抛到调用方。
4. **嵌入与提取的基准必须一致**：同图同 seed 同 base，否则块数 k 变化 → 图案错位 → 必失败。
5. **画质预算**：PSNR ≥ 45 dB、SSIM ≥ 0.99（α=0.6，2400 基准）；`alpha` 提高会同时换取鲁棒性与画质下降。
6. **契约优先于实现**：两端行为冲突时，以 `contract/` 夹具与 `VERSION` 记录的算法版本为准。

## 三、模块地图

```
invismark/core/pattern.py   码图案（唯一随机源契约）
invismark/core/pipeline.py  嵌入/提取（归一化 AC 扩频 + RS 纠错）
invismark/core/rs.py        RS(64,24)，纯 Python
invismark/core/image.py     PNG/JPEG 编解码、缩放、PSNR/SSIM
invismark/service.py        业务编排：配额 → 追溯码 → 嵌入 → 落库 → 证据
invismark/store.py          SQLite：租户、用户索引、资产、追溯、审计链
invismark/cli.py            命令行（薄适配层）
invismark/api/app.py        HTTP API（薄适配层）
apps/mobile/lib/core/       移动端同构实现（pattern/pipeline/png/rs/trace）
contract/                   跨端金标准夹具，两端测试的共同真值
```

## 四、常见误解

- **「水印能扛一切」**：不能。中心裁切、极端二次压缩、黑盒去水印攻击都会让它失效；
  产品承诺必须限定为「非针对性攻击」。
- **「两端算法一样所以能互通」**：算法一样不代表互通，**图案与检波口径**才是互通的前提，
  历史上就断在这里。
- **「手机离线优先、云端兜底」**：离线是默认（`offlineMode = true`），所以移动端算法必须
  与 Python 对齐，否则用户永远只能在本机自证。

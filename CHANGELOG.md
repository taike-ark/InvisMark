# 更新日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.2.0] - 2026-11-30

> 主题：**两端互认**。0.1.x 的手机端与服务端各用一套随机源，跨端溯源实际不可用；本版把
> 码图案收进唯一契约，并补上双向回归。

### 新增

- **`invismark/core/pattern.py` + `apps/mobile/lib/core/pattern.dart`**：码图案唯一随机源
  （splitmix64 + Fisher–Yates，63 位掩码），逐位一致。
- **`contract/`**：跨端金标准夹具（图案 FNV-1a 64 校验 + 三种真实形态的 Python 成图）。
- **双向契约测试**：Dart 解 Python 成图（`apps/mobile/test/contract_test.dart`）、
  Python 解 Dart 成图（`tests/test_contract.py`）、图案向量两侧对表。
- **`VERSION` 单源 + `tools/sync_version.py`**：版本号不再散落在 5 处。
- **`tools/build.py`**：统一构建入口（desktop / mobile / contract / all），支持离线 Gradle。
- **`tools/make_contract.py`**：夹具生成器（自检 embedding→extraction）。
- **`docs/CONTEXT.md`**：领域词汇、六条不变量、常见误解。

### 重构

- 移动端 `WatermarkEngine` 不再自带 PRNG 与扩频实现，统一走 `PatternCodec`。
- 提取路径拆成 `_features`（一次变换）+ `_score_with_signs`（按版本重算相关），
  使「v2 失败回退 v1」只多付一次相关成本，不重跑 DWT/DCT。
- 删除 `dist/` 下 20 个一次性发布脚本与历史构建壳，改由 `tools/build.py` 统一产出。

### 修复

- **移动端检波器与 0.1.1 的服务端修复对齐**：改用归一化 AC 系数 + 能量门限 + 两级去偏置。
- **移动端 PNG Paeth 解码**：`|p|` 误当 `|p-a|`，外部工具重存的 PNG 会解错整行。
- `ExtractResult` 增加 `pattern_version`，便于判断「存量图片走的是老图案」。

### 兼容性

- 新嵌入一律使用 **图案 v2**；v1（numpy PCG64）仅保留在提取侧，0.1.x 生成的图仍可验证。
- 0.1.x 的 APK 与本版之间**互不可解**（这是本版修正的目标）。

## [0.1.1] - 2026-11-29

### 修复（「图能嵌入，但验不出追溯码」三根因）

- **检波器在绝对 DCT 系数空间做相关**（`core/pipeline.py::_demodulate`）：
  嵌入侧注入 `ΔC = α·‖AC‖`，即信号在**归一化**空间；检波却对绝对系数 `C(1,1)` 做相关。
  合成平滑渐变图的绝对系数本就很小，CI 测不出来；真实照片/截图的内容偏置远大于注入幅度，
  位 BER 高达 **14%~27%**，RS(64,24) 必定失败。
  改为对 `c = C(1,1)/‖AC‖` 做相关（能量门限 + 两级偏置消除）后，同一批图片 BER **0.0%**。
- **PNG 解码器 Paeth/Average 分支 uint8 回绕**（`core/png.py`）：`int + np.uint8` 在 NumPy 里
  按 8 位回绕，预测值算错，用 Pillow/Photoshop/截图工具重存过的 PNG 解码后 **47% 像素是垃圾**。
  改为先转 Python int 再运算；现在 libpng 五种滤镜全部无损。
- **SSIM 用 float32 累加溢出**（`core/image.py`）：2400px 宽图 cumsum 到 1.5e8 量级丢精度，
  同一张图会测出 0.78 与 0.97 两个值；改 float64 + 方差钳零，画质报告恢复可信。

### 变更

- **Pillow 提升为核心依赖**：JPEG/WebP/HEIC 是用户主力输入，缺它等于只能吃 PNG。
- 单元测试 74 → 75：新增文档类/条纹/非等比几何三种真实形态回归 + PNG 五种滤镜回归。
- 新增探针脚本：`scripts/real_image_check.py`（真实图片 × 七种攻击）、`scripts/probe_normalized.py`
  （绝对 vs 归一化检波 BER 对比）、`scripts/probe_png_filters.py`（外部 PNG 滤镜无损）、
  `scripts/probe_doclike.py`（文档类图像的基准分辨率余量）、`scripts/diag_bitber.py`（逐比特 BER 归因）。

### 实测（真实图片，基准 2400，α=0.6）

| 场景 | 海报 756×2622 | 架构图 1900×1210 | 页面截图 1488×2102 |
|---|---|---|---|
| 原始 PNG | ✅ 0 纠错 | ✅ 0 纠错 | ✅ 0 纠错 |
| JPEG q95 4:4:4 | ✅ 0 | ✅ 0 | ✅ 0 |
| JPEG q85 4:2:0 | ✅ 6 | ✅ 0 | ✅ 3 |
| JPEG q75 4:2:0 | ✅ 16 | ✅ 14 | ❌ |
| 缩小 0.5× | ✅ 0 | ✅ 0 | ✅ 0 |
| 长边 1280 PNG | ✅ 2 | ✅ 0 | ✅ 0 |
| 长边 1280 JPEG q85 | ❌ | ✅ 1 | ❌ |

画质：PSNR 45.4–49.9 dB，SSIM 0.994–0.997。

## [0.1.0] - 2026-11-15

首个可运行的开源参考实现（对应项目说明书的 M0/M1 之间）。

### 新增

- **算法内核** `invismark/core/`
  - 两级 Haar DWT + 4×4 分块 DCT + 归一化 AC 系数扩频调制（α 可调）
  - Reed–Solomon RS(64,24)：缩短自 RS(255,215)，Berlekamp–Massey + Chien + Forney，纯 Python
  - 24 字节追溯码（base36 资源码 + u16 用户索引 + u32 分钟时间 + 序号 + CRC32 + 保留位）
  - 纯 Python PNG 编解码（8/16 bit、灰度/RGB/调色板/RGBA、白底合成），PNG 零第三方依赖
  - 差异回注、YCbCr 色度保留、PSNR/SSIM 指标
- **业务层** `service.py`：嵌入 / 提取 / 追溯 / 证据包 / 离线号段 / 配额
- **存储层** `store.py`：SQLite（租户、用户索引映射、资产、追溯、提取日志、审计哈希链）
- **证据包** `evidence.py`：ZIP + manifest + 独立校验脚本 `verify.py`
- **CLI** `invismark`（`python -m invismark`）：demo / embed / extract / batch / trace / evidence / verify / serve / gui
- **HTTP API**（stdlib `http.server`）：`/v1/embed`、`/v1/extract`、`/v1/traces/{id}`、`/v1/reports`、`/v1/quota`、`/v1/traces/reserve`、`/v1/chain/verify`
- **桌面端**（Tkinter）：单图/批量/证据包/审计链，本地离线
- **移动端脚手架**（Flutter，液态玻璃三档降级）
- **工程化**：59 个 unittest、CI、Dockerfile / compose、鲁棒性矩阵跑批脚本、Apache-2.0 许可与社区文件

### 已知限制

- 中心裁剪后无法提取（块网格相位失配），路线图 v0.2 用同步头解决
- 长边小于 2400 px 的图会先放大到基准，SNR 有 3–6 dB 损失
- 大面积纯色 + 细线文字场景检出率低
- JPEG 攻击矩阵未实测（解码 JPEG 需 Pillow）
- 与 wmforge / blind-watermark 不保证位级兼容

- **桌面端界面重构（Fluent / WinUI）**：新增 `desktop-fluent/`（WPF + Fluent：左侧导航、卡片、
  圆角、深浅色跟随系统）与 `desktop-winui/`（WinUI 3 + Windows App SDK 1.7），后端统一调用
  `InvisMarkCLI.exe`，覆盖嵌入/检测/批量/证据包/审计链校验。WinUI 3 版本已在 Visual Studio 18
  环境下用 MSBuild 构建并运行验证。### 新增

- **自定义嵌入内容（v2 追溯码）**：24 字节载荷新增 v2 布局（1 版本 + 13 字节 UTF-8 文本 +
  4 字节分钟时间 + 2 字节序号 + 4 字节 CRC32），用户可把「张三-内部 / 合同A / 2026」这类文字
  写进水印并在提取时原样读回；上限 13 字节 UTF-8（约 4 个汉字），超长会明确报错。
  CLI `embed --text`、HTTP `custom_text`、移动端选图面板、桌面端嵌入页均已支持；v1 旧码保持兼容。

### 修复

- **手机端「检不出水印」根因修复**：移动端基准长边曾为省内存降到 1600，真实照片（大片平滑区域）
  每比特只有 k≈8 个块，RS 纠错扛不住误码 → 嵌入成功但提取失败。已恢复与 Python 参考实现一致的
  **2400** 基线（实测 1600/2000 时真实照片 k=8/14 检出失败，2400 时 k=20+ 通过），
  输入降采样上限同步为 2400；新增低纹理照片回归测试锁住该行为。


- **手机端选图后加不上水印**：系统文件选择器在部分 ROM 上返回的 URI 读不出字节（表现为选完图没反应），
  改为**内置相册**（直接查 MediaStore 列表 + 缩略图 + 按需读原图），首页与检测页共用。
  同时把大图处理的内存压下来（Float32 缓冲、输入长边 1600 预降采样、PNG CRC 流式计算、largeHeap），
  并补了模态进度提示与「设置 → 本地引擎自检」。实机验证：自检通过、嵌入 PSNR 45.9 dB、
  保存到相册、检测命中 100%（截图见 `docs/apk-*-screenshot.png`）。
- **Android 启动崩溃**（`ClassNotFoundException: MainActivity`）：Flutter 3.50 模板的入口是 Kotlin 版
  `MainActivity.kt`，在当前工具链（AGP 9.3.1 + `android.builtInKotlin=false`）下 Kotlin 源未被编译，
  dex 缺少入口类。已改为 Java 版 `MainActivity.java`（javac 始终参与），并在 vivo V1921A / Android 10
  上实机验证启动与首页渲染正常。详见 `docs/PACKAGING.md` §2 第 5 条。
- **手机端改为独立离线运行**：水印引擎移植到 Dart（`apps/mobile/lib/core/`），嵌入/提取在本机完成，
  不再依赖服务端；设置页可切回服务端模式。
- **桌面端数据目录**：SQLite 默认落 `%APPDATA%\InvisMark\`，启动失败弹窗提示，不再因只读 cwd 闪退。



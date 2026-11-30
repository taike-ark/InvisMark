# 正式签名（release keystore）

> 这份文档只讲**怎么用与怎么保命**，不记录任何口令。密钥与口令存在仓库之外。

## 1. 密钥在哪

| 项 | 位置 |
|---|---|
| keystore | `F:\gonzuoqu\_signing\invismark\invismark-release.keystore`（PKCS12） |
| 口令与指纹 | 同目录 `invismark-release.info.txt` |
| Gradle 配置 | `apps/mobile/android/key.properties`（绝对路径 + 口令，**已 gitignore**） |
| 模板 | `apps/mobile/android/key.properties.example`（入库，不含真实值） |

参数：`RSA 4096 / SHA256withRSA`，alias `invismark`，有效期 10950 天（约 30 年），
storePassword 与 keyPassword 相同（PKCS12 约定）。

## 2. 构建签名包

```bash
python tools/build.py mobile --gradle-dist-zip F:\gonzuoqu\_tools\gradle-dist\gradle-9.5.0-all.zip
```

- `key.properties` 存在且密钥路径有效 → 自动用**官方签名**；
- 不存在 → 回落到调试签名（CI、新克隆机器不阻塞）。

验证签名：

```bash
# Android SDK build-tools 里的 apksigner
apksigner verify --print-certs apps/mobile/build/app/outputs/flutter-apk/app-release.apk
```

应当看到 `CN=InvisMark, OU=Release, O=InvisMark, ...`，且 `v2/v3` 方案均为 true。

## 3. 保命三条

1. **离线备份两次**：keystore + 口令分别存到两处（密码管理器附件 + 移动硬盘/离线介质）。
2. **口令与密钥分开**：存在同一介质等于没加密。
3. **永不入库**：`*.keystore`、`key.properties` 已在 `.gitignore`；调试密钥是唯一例外。

> 丢失 keystore 的后果：**Google Play / 应用商店无法再更新该应用**（签名必须一致），
> 只能换包名重新发布、用户流失。这条没有补救手段。

## 4. 为什么签名不能换

Android 要求同一包名的更新包必须由**同一签名**签发，否则系统拒绝安装覆盖。
所以：

- `applicationId = com.invismark.invismark_mobile` 一旦对外发布，签名就锁死了；
- 换机器只是把 keystore 搬过去、改 `key.properties` 的 `storeFile`，**不要重新生成**。

## 5. 曾经踩过的坑（已固化在配置里）

| 现象 | 原因 | 现在 |
|---|---|---|
| `AccessDeniedException: debug.keystore.lock` | 默认 `$HOME/.android` 在受限环境不可写 | 调试签名固定指向仓库内 `android/keystore/debug.keystore` |
| R8 `Missing class com.getkeepsafe.relinker.*` | Flutter 引擎可选引用 + R8 full mode | `isMinifyEnabled=false`（体量无压力） |
| 签名换不回来 | 误用新 keystore 覆盖 | 生成脚本对已存在的 keystore 先改名备份 |

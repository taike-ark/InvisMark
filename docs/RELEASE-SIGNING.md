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

## 4. CI 签名（GitHub Actions）

`android-apk.yml` 是手动触发的工作流，签名策略是「两层保险」：

| 条件 | 产物名 | 能否挂到 Release |
|---|---|---|
| 配置了 Secrets | `InvisMark-<ver>-android.apk`（正式签名） | ✅ 允许 |
| 未配置 Secrets | `InvisMark-<ver>-android-devdebug.apk`（调试签名） | ❌ 直接 `exit 1` 拒绝 |

也就是说：**没配密钥的 CI 永远发不出正式资产**，避免「调试包伪装正式包」。
即使配上密钥，工作流还会校验签名者 DN 必须是 `CN=InvisMark`，否则失败。

### 一次性配置（4 个 Secrets）

1. 本地生成要粘贴的值：

   ```bash
   python tools/make_signing_secret.py --write .signing-secrets.txt
   ```

   文件里是 `NAME=VALUE` 四行（含明文口令）。

2. GitHub 仓库 → Settings → Secrets and variables → Actions → **New repository secret**，
   逐个新建：

   | Secret | 内容 |
   |---|---|
   | `ANDROID_KEYSTORE_B64` | keystore 文件的 base64（单行，很长） |
   | `ANDROID_STORE_PASSWORD` | keystore 口令 |
   | `ANDROID_KEY_ALIAS` | `invismark` |
   | `ANDROID_KEY_PASSWORD` | key 口令 |

3. 立刻删除本地 `.signing-secrets.txt`。

### 发版流程

```
Actions → android-apk → Run workflow
  tag     = v0.2.0
  publish = true      # 只有正式签名包才会真正挂上去
```

产物同时作为 workflow artifact 保留 14 天，便于核对。

> 安全边界：Secrets 一旦写入，能修改 workflow 的人就能把它们打印出来。仓库应开启
> 分支保护；更严格的做法是把这 4 个值放进 **Environment（如 `release`）** 并要求人工审批，
> 工作流里用 `environment: release` 引用。

## 5. 为什么签名不能换

Android 要求同一包名的更新包必须由**同一签名**签发，否则系统拒绝安装覆盖。
所以：

- `applicationId = com.invismark.invismark_mobile` 一旦对外发布，签名就锁死了；
- 换机器只是把 keystore 搬过去、改 `key.properties` 的 `storeFile`，**不要重新生成**。

## 6. 曾经踩过的坑（已固化在配置里）

| 现象 | 原因 | 现在 |
|---|---|---|
| `AccessDeniedException: debug.keystore.lock` | 默认 `$HOME/.android` 在受限环境不可写 | 调试签名固定指向仓库内 `android/keystore/debug.keystore` |
| R8 `Missing class com.getkeepsafe.relinker.*` | Flutter 引擎可选引用 + R8 full mode | `isMinifyEnabled=false`（体量无压力） |
| 签名换不回来 | 误用新 keystore 覆盖 | 生成脚本对已存在的 keystore 先改名备份 |

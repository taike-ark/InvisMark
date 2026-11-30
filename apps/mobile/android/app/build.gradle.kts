import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// 正式签名：配置在 android/key.properties（仓库外密钥的绝对路径 + 口令），该文件被 gitignore。
// 缺失时自动回落到调试签名，保证 CI / 新克隆的仓库仍能出包。
val keystorePropsFile = rootProject.file("key.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) {
        FileInputStream(keystorePropsFile).use { load(it) }
    }
}
val hasReleaseKey = keystorePropsFile.exists() && keystoreProps.getProperty("storeFile")?.let { file(it).exists() } == true

android {
    namespace = "com.invismark.invismark_mobile"
    compileSdk = flutter.compileSdkVersion

    // 调试签名固定指向仓库内的 keystore/debug.keystore：
    // 默认位置 $HOME/.android/debug.keystore 在受限环境（CI/沙箱/只读用户目录）会
    // AccessDenied: debug.keystore.lock，导致 release 包根本签不出来。
    signingConfigs {
        getByName("debug") {
            storeFile = file("../keystore/debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
            storeType = "JKS"
        }
        if (hasReleaseKey) {
            create("release") {
                storeFile = file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.invismark.invismark_mobile"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        release {
            // 有正式密钥就用正式签名，否则回落调试签名（CI / 新克隆仍可出包）
            signingConfig =
                if (hasReleaseKey) signingConfigs.getByName("release")
                else signingConfigs.getByName("debug")
            // 关闭 R8 收缩：Flutter 引擎对 com.getkeepsafe.relinker.* 是可选引用，
            // R8 full mode 会把它当「缺类」直接失败；本 App 没有体量压力，关掉更稳。
            isMinifyEnabled = false
            isShrinkResources = false
        }
    }
}

flutter {
    source = "../.."
}

dependencies {
    // 仅用于 FileProvider（相机拍照落盘 / 系统分享），不引入任何三方 SDK
    implementation("androidx.core:core:1.13.1")
}

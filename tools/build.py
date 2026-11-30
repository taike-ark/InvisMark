# 隐迹 InvisMark · SPDX-License-Identifier: Apache-2.0
"""统一构建入口：桌面端 / 移动端 / 契约夹具，替代 dist/ 下那批一次性脚本。

用法（仓库根目录）::

    python tools/build.py desktop            # PyInstaller（GUI+CLI）+ WPF 桌面端
    python tools/build.py mobile             # Flutter release APK
    python tools/build.py all
    python tools/build.py desktop --skip-dotnet
    python tools/build.py mobile --gradle-offline   # 无外网时用本地 Gradle 缓存

产物统一落到 ``dist/<version>/``，版本号取自 ``VERSION``（唯一真值）。

依赖的环境变量（缺省值按本机约定，可在命令行覆盖）：
    JAVA_HOME / ANDROID_SDK_ROOT / PUB_CACHE / GRADLE_USER_HOME
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def version() -> str:
    return (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> None:
    print("$ " + " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=str(cwd or ROOT), env=env, check=True)


# ------------------------------------------------------------------ 桌面端


def build_desktop(*, skip_dotnet: bool = False) -> Path:
    ver = version()
    out = DIST / f"desktop-{ver}"
    out.mkdir(parents=True, exist_ok=True)

    print("\n== 1/3 PyInstaller：GUI（onedir）==")
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(DIST / "app"), "--workpath", str(DIST / "_work"),
         str(ROOT / "packaging" / "InvisMark.spec")])

    print("\n== 2/3 PyInstaller：CLI（onedir + onefile 后端）==")
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(DIST / "app"), "--workpath", str(DIST / "_work"),
         str(ROOT / "packaging" / "InvisMarkCLI.spec")])
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile",
         "--name", "InvisMarkCLI",
         "--distpath", str(DIST / "_onefile"), "--workpath", str(DIST / "_work_one"),
         str(ROOT / "packaging" / "entry_cli.py")])

    backend = DIST / "_onefile" / "InvisMarkCLI.exe"
    if not backend.exists():
        raise SystemExit("onefile 后端构建失败：dist/_onefile/InvisMarkCLI.exe 不存在")

    print("\n== 3/3 桌面端外壳 ==")
    if skip_dotnet:
        print("跳过 .NET 发布（--skip-dotnet）")
    else:
        run(["dotnet", "publish", str(ROOT / "desktop-fluent" / "InvisMarkDesktop.csproj"),
             "-c", "Release", "-r", "win-x64", "--self-contained", "true",
             f"-p:Version={ver}", "-o", str(out)])

    (out / "backend").mkdir(parents=True, exist_ok=True)
    shutil.copy2(backend, out / "backend" / "InvisMarkCLI.exe")

    # 兼容既有目录布局：两个桌面工程旁边也放一份最新后端
    for legacy in ("desktop-winui", "desktop-fluent"):
        target = DIST / ("winui_app" if legacy == "desktop-winui" else "fluent_app") / "backend"
        if target.parent.exists():
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(backend, target / "InvisMarkCLI.exe")

    print(f"\n桌面端产物：{out}")
    return out


# ------------------------------------------------------------------ 移动端


def build_mobile(*, gradle_offline: bool = False) -> Path:
    ver = version()
    mobile = ROOT / "apps" / "mobile"
    out = DIST / f"mobile-{ver}"
    out.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.setdefault("JAVA_HOME", r"C:\Program Files\Java\jdk-17")
    env.setdefault("ANDROID_SDK_ROOT", r"F:\gonzuoqu\_tools\android-sdk")
    env.setdefault("ANDROID_HOME", env["ANDROID_SDK_ROOT"])
    env.setdefault("PUB_CACHE", r"F:\gonzuoqu\_tools\pub_cache")
    env.setdefault("GRADLE_USER_HOME", r"F:\gonzuoqu\_tools\gradle")
    env["CI"] = "true"

    gradlew = mobile / "android" / "gradlew"
    backup = gradlew.with_suffix(".bak")
    wrapper = mobile / "android" / "gradle" / "wrapper" / "gradle-wrapper.properties"
    wrapper_backup = wrapper.with_suffix(".bak")
    patched = False
    patched_wrapper = False
    if gradle_offline:
        zip_path = os.environ.get("GRADLE_DIST_ZIP", r"F:\gonzuoqu\_tools\gradle-dist\gradle-9.5.0-all.zip")
        if not Path(zip_path).exists():
            raise SystemExit(f"离线构建需要本地 Gradle 发行包：{zip_path}（可用 GRADLE_DIST_ZIP 指定）")
        print(f"== Gradle 离线模式：本地发行包 {zip_path} ==")
        if gradlew.exists():
            shutil.copy2(gradlew, backup)
            text = gradlew.read_text(encoding="utf-8", errors="replace")
            gradlew.write_text(
                text.replace('GradleWrapperMain "$@"', 'GradleWrapperMain "$@" --offline'),
                encoding="utf-8",
            )
            patched = True
        if wrapper.exists():
            shutil.copy2(wrapper, wrapper_backup)
            url = "file\\:/" + zip_path.replace("\\", "/")
            lines = [
                "distributionUrl=" + url if ln.startswith("distributionUrl=") else ln
                for ln in wrapper.read_text(encoding="utf-8").splitlines()
            ]
            wrapper.write_text("\n".join(lines) + "\n", encoding="utf-8")
            patched_wrapper = True

    try:
        print("\n== flutter build apk --release ==")
        run([r"F:\gonzuoqu\_tools\flutter\bin\flutter.bat", "build", "apk", "--release"],
            cwd=mobile, env=env)
    finally:
        if patched and backup.exists():
            shutil.copy2(backup, gradlew)
            backup.unlink()
        if patched_wrapper and wrapper_backup.exists():
            shutil.copy2(wrapper_backup, wrapper)
            wrapper_backup.unlink()
        if patched or patched_wrapper:
            print("== 已还原 gradlew / gradle-wrapper.properties ==")

    apk = mobile / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk"
    if not apk.exists():
        raise SystemExit("APK 未生成：apps/mobile/build/app/outputs/flutter-apk/app-release.apk")
    target = out / f"InvisMark-{ver}-android.apk"
    shutil.copy2(apk, target)
    print(f"\nAPK：{target}（{target.stat().st_size / 1e6:.1f} MB）")
    return target


# ------------------------------------------------------------------ 契约


def build_contract() -> None:
    run([sys.executable, "tools/make_contract.py"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="InvisMark 统一构建入口")
    ap.add_argument("target", choices=["desktop", "mobile", "contract", "all"])
    ap.add_argument("--skip-dotnet", action="store_true", help="不重新发布 .NET 桌面外壳")
    ap.add_argument("--gradle-offline", action="store_true", help="无外网时用本地 Gradle 缓存构建")
    ns = ap.parse_args(argv)

    if ns.target in ("contract", "all"):
        build_contract()
    if ns.target in ("desktop", "all"):
        build_desktop(skip_dotnet=ns.skip_dotnet)
    if ns.target in ("mobile", "all"):
        build_mobile(gradle_offline=ns.gradle_offline)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

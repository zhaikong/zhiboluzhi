"""
VoxCap 发布构建脚本

执行完整发布流程：
1. PyInstaller 打包
2. 复制外部工具和资源
3. 净化客户发布目录
4. 生成便携版 ZIP
5. 生成校验文件和发布元数据
6. 生成 Inno Setup 安装器脚本
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from sanitize_release_package import sanitize_release_directory


PROJECT_ROOT = Path(__file__).parent
DEFAULT_DIST_DIR = PROJECT_ROOT / "dist" / "Win版" / "VoxCap"
RELEASE_DIR = PROJECT_ROOT / "release" / "Win版"
BUILD_DIR = PROJECT_ROOT / "build" / "Win版"
VERSION_CONFIG_PATH = PROJECT_ROOT / "config" / "version.json"


def run_pyinstaller() -> bool:
    """运行 PyInstaller 打包"""
    print("=" * 50)
    print("Step 1: Running PyInstaller...")
    print("=" * 50)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "voxcap.spec",
            "--noconfirm",
            "--distpath",
            str(DEFAULT_DIST_DIR.parent),
            "--workpath",
            str(BUILD_DIR),
        ],
        cwd=PROJECT_ROOT,
    )

    if result.returncode != 0:
        print(f"PyInstaller failed with code {result.returncode}")
        return False

    print("PyInstaller completed successfully!")
    return True


def copy_external_tools(dist_dir: Path) -> bool:
    """复制外部工具到 dist 目录"""
    print("\n" + "=" * 50)
    print("Step 2: Copying external tools...")
    print("=" * 50)

    if not dist_dir.exists():
        print(f"Dist directory not found: {dist_dir}")
        return False

    items_to_copy = [
        ("tools", "tools"),
        ("assets", "assets"),
        ("locales", "locales"),
    ]

    for src_name, dst_name in items_to_copy:
        src = PROJECT_ROOT / src_name
        dst = dist_dir / dst_name

        if dst.exists():
            shutil.rmtree(dst)

        if src.exists():
            shutil.copytree(src, dst)
            print(f"Copied: {src_name} -> {dst_name}")
        else:
            print(f"Warning: {src_name} not found, skipping...")

    startup_bat = PROJECT_ROOT / "启动.bat"
    if startup_bat.exists():
        shutil.copy2(startup_bat, dist_dir / "启动.bat")
        print("Copied: 启动.bat")

    print("External tools copied successfully!")
    return True


def sanitize_release(dist_dir: Path) -> bool:
    """净化发布目录，移除开发机路径、日志和测试数据"""
    print("\n" + "=" * 50)
    print("Step 3: Sanitizing release package...")
    print("=" * 50)

    if not dist_dir.exists():
        print(f"Dist directory not found: {dist_dir}")
        return False

    try:
        summary = sanitize_release_directory(dist_dir)
    except Exception as exc:
        print(f"Release sanitization failed: {exc}")
        return False

    print("Release package sanitized successfully!")
    print(f"Settings files sanitized: {summary['settings_files_sanitized']}")
    print(f"JSON files cleared: {summary['json_files_cleared']}")
    print(f"Directories emptied: {summary['directories_emptied']}")
    print(f"Entries removed: {summary['entries_removed']}")
    return True


def load_release_version() -> str:
    payload = json.loads(VERSION_CONFIG_PATH.read_text(encoding="utf-8"))
    version_updates = payload.get("version_updates") or []
    if not version_updates:
        return "0.0.0"
    return str(version_updates[0].get("version") or "0.0.0")


def ensure_release_dir() -> None:
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)


def compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_portable_zip(dist_dir: Path, version: str) -> Path:
    print("\n" + "=" * 50)
    print("Step 4: Creating portable ZIP...")
    print("=" * 50)

    ensure_release_dir()
    zip_path = RELEASE_DIR / f"VoxCap-Windows-v{version}-portable.zip"
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file_path in sorted(dist_dir.rglob("*")):
            if file_path.is_file():
                archive.write(file_path, arcname=file_path.relative_to(dist_dir))

    print(f"Portable ZIP created: {zip_path}")
    return zip_path


def write_release_metadata(dist_dir: Path, portable_zip: Path, version: str) -> tuple[Path, Path]:
    print("\n" + "=" * 50)
    print("Step 5: Writing release metadata...")
    print("=" * 50)

    ensure_release_dir()

    file_count = 0
    total_size = 0
    for file_path in dist_dir.rglob("*"):
        if file_path.is_file():
            file_count += 1
            total_size += file_path.stat().st_size

    manifest = {
        "product": "VoxCap",
        "platform": "windows",
        "version": version,
        "dist_dir": "dist/Win版/VoxCap",
        "portable_zip": portable_zip.name,
        "portable_zip_size": portable_zip.stat().st_size,
        "portable_zip_sha256": compute_sha256(portable_zip),
        "dist_file_count": file_count,
        "dist_total_size": total_size,
        "artifacts": {
            "portable_zip": portable_zip.name,
            "installer_script": "VoxCap-Windows-Installer.iss",
            "checksums": f"VoxCap-Windows-v{version}-checksums.sha256",
        },
    }

    manifest_path = RELEASE_DIR / f"VoxCap-Windows-v{version}-release.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")

    checksums_path = RELEASE_DIR / f"VoxCap-Windows-v{version}-checksums.sha256"
    lines = [
        f"{compute_sha256(portable_zip)}  {portable_zip.name}",
        f"{compute_sha256(dist_dir / 'VoxCap.exe')}  VoxCap.exe",
        f"{compute_sha256(manifest_path)}  {manifest_path.name}",
    ]
    checksums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Release manifest written: {manifest_path}")
    print(f"Checksums written: {checksums_path}")
    return manifest_path, checksums_path


def write_inno_setup_script(version: str) -> Path:
    print("\n" + "=" * 50)
    print("Step 6: Generating installer script...")
    print("=" * 50)

    ensure_release_dir()
    script_path = RELEASE_DIR / "VoxCap-Windows-Installer.iss"
    script_content = f"""#define MyAppName "VoxCap"
#define MyAppVersion "{version}"
#define MyAppPublisher "VoxCap"
#define MyAppURL "https://github.com/zhaikong/VoxCaps"
#define MyAppExeName "VoxCap.exe"
#define MySourceDir "..\\\\..\\\\dist\\\\Win版\\\\VoxCap"

[Setup]
AppId={{{{2BAA0A4A-3D20-4D6A-8DAA-6AF89C1A2E44}}}}
AppName={{#MyAppName}}
AppVersion={{#MyAppVersion}}
AppPublisher={{#MyAppPublisher}}
AppPublisherURL={{#MyAppURL}}
AppSupportURL={{#MyAppURL}}
AppUpdatesURL={{#MyAppURL}}
DefaultDirName={{autopf}}\\{{#MyAppName}}
DefaultGroupName={{#MyAppName}}
AllowNoIcons=yes
LicenseFile=..\\..\\LICENSE
OutputDir=.
OutputBaseFilename=VoxCap-Windows-v{version}-setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
SetupIconFile=..\\..\\assets\\icon.ico
UninstallDisplayIcon={{app}}\\{{#MyAppExeName}}

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"; Flags: unchecked

[Files]
Source: "{{#MySourceDir}}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{group}}\\{{#MyAppName}}"; Filename: "{{app}}\\{{#MyAppExeName}}"
Name: "{{autodesktop}}\\{{#MyAppName}}"; Filename: "{{app}}\\{{#MyAppExeName}}"; Tasks: desktopicon

[Run]
Filename: "{{app}}\\{{#MyAppExeName}}"; Description: "启动 {{#MyAppName}}"; Flags: nowait postinstall skipifsilent
"""
    script_path.write_text(script_content, encoding="utf-8")
    print(f"Inno Setup script written: {script_path}")
    return script_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and package VoxCap customer releases.")
    parser.add_argument(
        "--dist-dir",
        default=str(DEFAULT_DIST_DIR),
        help="Path to the packaged dist directory (default: dist/Win版/VoxCap)",
    )
    parser.add_argument(
        "--skip-pyinstaller",
        action="store_true",
        help="Skip PyInstaller and reuse an existing dist directory.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dist_dir = Path(args.dist_dir).resolve()
    version = load_release_version()

    print("VoxCap Build Script")
    print("=" * 50)
    print(f"Version: {version}")
    print(f"Dist directory: {dist_dir}")

    if not args.skip_pyinstaller:
        if not run_pyinstaller():
            return 1

    if not copy_external_tools(dist_dir):
        return 1

    if not sanitize_release(dist_dir):
        return 1

    portable_zip = create_portable_zip(dist_dir, version)
    write_release_metadata(dist_dir, portable_zip, version)
    write_inno_setup_script(version)

    print("\n" + "=" * 50)
    print("BUILD COMPLETED SUCCESSFULLY!")
    print("=" * 50)
    print(f"Sanitized dist: {dist_dir}")
    print(f"Portable ZIP: {portable_zip}")
    print(f"Installer script: {RELEASE_DIR / 'VoxCap-Windows-Installer.iss'}")
    print(f"Release metadata dir: {RELEASE_DIR}")
    print("\nNext step on Windows: compile release/Win版/VoxCap-Windows-Installer.iss with Inno Setup 6.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

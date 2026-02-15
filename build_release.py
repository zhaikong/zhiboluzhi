"""
VoxCap 完整打包脚本
执行所有打包步骤：PyInstaller打包、复制工具、清理配置
"""
import os
import sys
import shutil
import subprocess
from pathlib import Path


def run_pyinstaller():
    """运行 PyInstaller 打包"""
    print("=" * 50)
    print("Step 1: Running PyInstaller...")
    print("=" * 50)
    
    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", "voxcap.spec", "--noconfirm"],
        cwd=Path(__file__).parent,
    )
    
    if result.returncode != 0:
        print(f"PyInstaller failed with code {result.returncode}")
        return False
    
    print("PyInstaller completed successfully!")
    return True


def copy_external_tools():
    """复制外部工具到 dist 目录"""
    print("\n" + "=" * 50)
    print("Step 2: Copying external tools...")
    print("=" * 50)
    
    project_root = Path(__file__).parent
    dist_dir = project_root / "dist" / "VoxCap"
    
    if not dist_dir.exists():
        print(f"Dist directory not found: {dist_dir}")
        return False
    
    items_to_copy = [
        ("tools", "tools"),
        ("assets", "assets"),
        ("locales", "locales"),
    ]
    
    for src_name, dst_name in items_to_copy:
        src = project_root / src_name
        dst = dist_dir / dst_name
        
        if dst.exists():
            shutil.rmtree(dst)
        
        if src.exists():
            shutil.copytree(src, dst)
            print(f"Copied: {src_name} -> {dst_name}")
        else:
            print(f"Warning: {src_name} not found, skipping...")
    
    startup_bat = project_root / "启动.bat"
    if startup_bat.exists():
        shutil.copy2(startup_bat, dist_dir / "启动.bat")
        print("Copied: 启动.bat")
    
    print("External tools copied successfully!")
    return True


def clean_config_paths():
    """清理配置文件中的绝对路径"""
    print("\n" + "=" * 50)
    print("Step 3: Cleaning config paths...")
    print("=" * 50)
    
    project_root = Path(__file__).parent
    config_dir = project_root / "dist" / "VoxCap" / "_internal" / "config"
    
    if not config_dir.exists():
        print(f"Config directory not found: {config_dir}")
        return False
    
    import json
    
    user_settings_file = config_dir / "user_settings.json"
    if user_settings_file.exists():
        with open(user_settings_file, 'r', encoding='utf-8') as f:
            settings = json.load(f)
        
        settings["live_save_path"] = ""
        
        with open(user_settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=4)
        print(f"Cleaned: user_settings.json (live_save_path cleared)")
    
    recordings_file = config_dir / "recordings.json"
    if recordings_file.exists():
        with open(recordings_file, 'w', encoding='utf-8') as f:
            json.dump([], f)
        print(f"Cleaned: recordings.json (cleared all recordings)")
    
    print("Config paths cleaned successfully!")
    return True


def main():
    print("VoxCap Build Script")
    print("=" * 50)
    
    if not run_pyinstaller():
        return 1
    
    if not copy_external_tools():
        return 1
    
    if not clean_config_paths():
        return 1
    
    print("\n" + "=" * 50)
    print("BUILD COMPLETED SUCCESSFULLY!")
    print("=" * 50)
    print(f"\nOutput: dist/VoxCap/")
    print("\nYou can now test or distribute the application.")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
打包后处理脚本 - 清理配置文件中的绝对路径
在 PyInstaller 打包完成后运行此脚本
"""
import os
import json
import shutil
from pathlib import Path


def clean_config_paths(dist_dir: str):
    """
    清理配置文件中的绝对路径，使其在不同电脑上都能正常工作
    """
    config_dir = Path(dist_dir) / "VoxCap" / "_internal" / "config"
    
    if not config_dir.exists():
        config_dir = Path(dist_dir) / "_internal" / "config"
    
    if not config_dir.exists():
        print(f"Config directory not found: {config_dir}")
        return False
    
    print(f"Cleaning config files in: {config_dir}")
    
    user_settings_file = config_dir / "user_settings.json"
    if user_settings_file.exists():
        with open(user_settings_file, 'r', encoding='utf-8') as f:
            settings = json.load(f)
        
        settings["live_save_path"] = ""
        
        with open(user_settings_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=4)
        print(f"Cleaned: {user_settings_file}")
    
    recordings_file = config_dir / "recordings.json"
    if recordings_file.exists():
        with open(recordings_file, 'w', encoding='utf-8') as f:
            json.dump([], f)
        print(f"Cleaned: {recordings_file}")
    
    return True


def main():
    project_root = Path(__file__).parent
    dist_dir = project_root / "dist"
    
    if not dist_dir.exists():
        print(f"Dist directory not found: {dist_dir}")
        return
    
    clean_config_paths(str(dist_dir))
    print("Config paths cleaned successfully!")


if __name__ == "__main__":
    main()

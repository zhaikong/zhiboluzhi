import os
import sys

from .initialization.installation_manager import InstallationManager

if getattr(sys, 'frozen', False):
    # 对于打包应用，使用 EXE 所在目录作为执行目录
    # 这样配置文件可以持久化保存
    execute_dir = os.path.dirname(sys.executable)
    # Handle PyInstaller >= 6.0 _internal structure
    internal_dir = os.path.join(execute_dir, "_internal")
    if os.path.exists(internal_dir):
        execute_dir = internal_dir
else:
    execute_dir = os.path.split(os.path.realpath(sys.argv[0]))[0]

__all__ = ["InstallationManager", "execute_dir"]

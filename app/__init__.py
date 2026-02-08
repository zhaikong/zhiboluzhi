import os
import sys

from .initialization.installation_manager import InstallationManager

if getattr(sys, 'frozen', False):
    if hasattr(sys, '_MEIPASS'):
        # OneFile
        execute_dir = sys._MEIPASS
    else:
        # OneDir
        execute_dir = os.path.dirname(sys.executable)
        # Handle PyInstaller >= 6.0 _internal structure
        internal_dir = os.path.join(execute_dir, "_internal")
        if os.path.exists(internal_dir):
            execute_dir = internal_dir
else:
    execute_dir = os.path.split(os.path.realpath(sys.argv[0]))[0]

__all__ = ["InstallationManager", "execute_dir"]

import os
import sys

from .initialization.installation_manager import InstallationManager

if getattr(sys, 'frozen', False):
    execute_dir = os.path.dirname(sys.executable)
    internal_dir = os.path.join(execute_dir, "_internal")
    if os.path.exists(internal_dir):
        execute_dir = internal_dir
    resource_dir = getattr(sys, "_MEIPASS", execute_dir)
else:
    execute_dir = os.path.split(os.path.realpath(sys.argv[0]))[0]
    resource_dir = execute_dir

__all__ = ["InstallationManager", "execute_dir", "resource_dir"]

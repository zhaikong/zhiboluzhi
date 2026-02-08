import os
import sys


def get_app_base_dir() -> str:
    """
    获取应用程序的基础目录（便携式应用模式）。
    - 打包后的应用：返回可执行文件所在目录
    - 开发模式：返回项目根目录
    """
    if getattr(sys, "frozen", False):
        # 打包后的应用，使用可执行文件所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发模式，使用当前工作目录或脚本所在目录
        return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_user_data_dir(app_name: str) -> str:
    """
    获取用户数据目录。
    注意：对于便携式应用，建议使用 get_app_base_dir() 代替此函数。
    """
    if sys.platform == "win32":
        base_dir = os.getenv("APPDATA") or os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base_dir = os.path.expanduser("~/Library/Application Support")
    else:
        base_dir = os.getenv("XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share"))

    data_dir = os.path.join(base_dir, app_name)
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

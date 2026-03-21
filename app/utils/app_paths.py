import os
import sys

APP_NAME = "VoxCap"


def get_project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_executable_base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return get_project_root()


def get_app_base_dir(app_name: str = APP_NAME) -> str:
    """
    获取应用程序的可写基础目录。
    - macOS 打包应用：写入用户数据目录，避免写入 .app 包
    - 其他打包环境：保持便携式行为，写入可执行文件所在目录
    - 开发模式：返回项目根目录
    """
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return get_user_data_dir(app_name)
        return get_executable_base_dir()
    return get_project_root()


def get_user_data_dir(app_name: str = APP_NAME) -> str:
    """
    获取用户数据目录。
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


def get_logs_dir(app_name: str = APP_NAME) -> str:
    logs_dir = os.path.join(get_app_base_dir(app_name), "logs")
    os.makedirs(logs_dir, exist_ok=True)
    return logs_dir


def get_default_download_dir(app_name: str = APP_NAME) -> str:
    download_dir = os.path.join(get_app_base_dir(app_name), "downloads")
    os.makedirs(download_dir, exist_ok=True)
    return download_dir

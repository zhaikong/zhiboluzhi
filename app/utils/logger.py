import os
import sys

from loguru import logger

from .app_paths import get_logs_dir

LOG_LEVEL = os.getenv("VOXCAP_LOG_LEVEL", "INFO").upper()
LOG_DIR = get_logs_dir("VoxCap")
APP_LOG_PATH = os.path.join(LOG_DIR, "VoxCap-App.log")
STREAM_LOG_PATH = os.path.join(LOG_DIR, "VoxCap-Stream.log")
ERROR_LOG_PATH = os.path.join(LOG_DIR, "VoxCap-Error.log")

logger.remove()
logger.add(
    sys.stderr,
    level=LOG_LEVEL,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
)

logger.add(
    APP_LOG_PATH,
    level="DEBUG",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
    filter=lambda i: i["level"].name != "STREAM",
    serialize=False,
    retention=10,
    rotation="10 MB",
    encoding="utf-8",
)

logger.level("STREAM", no=22, color="<blue>")
logger.add(
    STREAM_LOG_PATH,
    level="STREAM",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {message}",
    filter=lambda i: i["level"].name == "STREAM",
    serialize=False,
    retention=5,
    rotation="5 MB",
    encoding="utf-8",
)

logger.add(
    ERROR_LOG_PATH,
    level="ERROR",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
    filter=lambda i: i["level"].name in {"ERROR", "CRITICAL"},
    serialize=False,
    retention=20,
    rotation="10 MB",
    encoding="utf-8",
)

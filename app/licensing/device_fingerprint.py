import hashlib
import os
import platform
import re
import subprocess
import uuid


def _get_windows_machine_guid() -> str | None:
    try:
        import winreg
    except ImportError:
        return None

    try:
        key_path = r"SOFTWARE\Microsoft\Cryptography"
        access = winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, access) as key:
            return winreg.QueryValueEx(key, "MachineGuid")[0]
    except OSError:
        return None


def _get_macos_platform_uuid() -> str | None:
    try:
        output = subprocess.check_output(
            ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None

    match = re.search(r'"IOPlatformUUID" = "([^"]+)"', output)
    return match.group(1) if match else None


def _get_fallback_id() -> str:
    try:
        return str(uuid.getnode())
    except Exception:
        return platform.node() or "unknown"


def get_device_fingerprint() -> str:
    system = platform.system().lower()

    if system == "windows":
        value = _get_windows_machine_guid()
    elif system == "darwin":
        value = _get_macos_platform_uuid()
    else:
        value = None

    if not value:
        value = _get_fallback_id()

    return value.strip()


def get_device_code() -> str:
    system = platform.system().lower()
    fingerprint = get_device_fingerprint()
    raw = f"{system}:{fingerprint}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest().upper()

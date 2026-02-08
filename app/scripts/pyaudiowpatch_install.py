"""
PyAudioWPatch 安装脚本

PyAudioWPatch 是 PyAudio/PortAudio 的分支，支持 Windows WASAPI loopback 录制
GitHub: https://github.com/s0d3s/PyAudioWPatch
PyPI: https://pypi.org/project/PyAudioWPatch/

作者: VoxCap Project
许可: Apache-2.0
"""

import subprocess
import sys
from pathlib import Path

from ..utils.logger import logger
from ..utils.utils import get_startup_info


def check_pyaudiowpatch_installed() -> bool:
    """检查 PyAudioWPatch 是否已安装"""
    try:
        import pyaudiowpatch as pyaudio
        # 检查版本
        version = getattr(pyaudio, '__version__', 'unknown')
        logger.info(f"PyAudio 版本: {version}")

        # 测试 WASAPI 支持
        p = pyaudio.PyAudio()
        device_count = p.get_device_count()
        p.terminate()

        logger.info(f"PyAudio 已安装，检测到 {device_count} 个音频设备")
        return True
    except ImportError:
        logger.warning("PyAudio 未安装")
        return False
    except Exception as e:
        logger.warning(f"PyAudio 检查失败: {e}")
        return False


def install_pyaudiowpatch() -> bool:
    """
    安装 PyAudioWPatch

    PyAudioWPatch 是 PyAudio 的分支，支持 Windows WASAPI loopback
    可以直接录制系统音频，无需虚拟声卡
    """
    try:
        logger.info("正在安装 PyAudioWPatch...")

        # 使用 pip 安装 PyAudioWPatch
        cmd = [
            sys.executable, "-m", "pip", "install", "-U",
            "pyaudiowpatch", "--no-cache-dir"
        ]

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            startupinfo=get_startup_info()
        )

        # 实时输出安装日志
        for line in process.stdout:
            line = line.strip()
            if line:
                logger.info(f"[pip] {line}")

        return_code = process.wait()

        if return_code == 0:
            logger.success("PyAudioWPatch 安装成功！")

            # 验证安装
            if check_pyaudiowpatch_installed():
                logger.success("PyAudioWPatch 验证成功")
                return True
            else:
                logger.warning("PyAudioWPatch 已安装，但验证失败")
                return False
        else:
            logger.error(f"PyAudioWPatch 安装失败，返回码: {return_code}")
            return False

    except Exception as e:
        logger.error(f"安装 PyAudioWPatch 时出错: {e}")
        return False


def get_pyaudiowpatch_info() -> dict:
    """获取 PyAudioWPatch 安装信息"""
    info = {
        "installed": False,
        "version": None,
        "wasapi_devices": [],
    }

    try:
        import pyaudiowpatch as pyaudio

        info["installed"] = True
        info["version"] = getattr(pyaudio, "__version__", "unknown")

        # 列出 WASAPI 设备
        p = pyaudio.PyAudio()
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            if "wasapi" in str(device_info).lower():
                info["wasapi_devices"].append({
                    "index": i,
                    "name": device_info["name"],
                    "max_output_channels": device_info["maxOutputChannels"],
                })
        p.terminate()

    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"获取 PyAudioWPatch 信息失败: {e}")

    return info


def main():
    """主函数 - 用于手动测试"""
    print("PyAudioWPatch 安装脚本")
    print("=" * 50)

    if check_pyaudiowpatch_installed():
        print("PyAudioWPatch 已安装")
        info = get_pyaudiowpatch_info()
        print(f"版本: {info['version']}")
        print(f"WASAPI 设备数量: {len(info['wasapi_devices'])}")
        for device in info['wasapi_devices']:
            print(f"  - {device['name']}")
    else:
        print("PyAudioWPatch 未安装，正在安装...")
        if install_pyaudiowpatch():
            print("安装成功！")
        else:
            print("安装失败，请检查日志")


if __name__ == "__main__":
    main()

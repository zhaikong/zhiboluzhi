"""
音频提取工具 - 从直播录制视频中提取音频用于语音转文字

使用方法:
    python extract_audio.py <视频文件路径>

示例:
    python extract_audio.py "downloads/主播名_2026-02-08_12-30-45.mp4"

支持的音频格式: WAV, MP3, M4A, AAC
"""

import os
import sys
import asyncio
import subprocess
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.scripts.ffmpeg_install import get_ffmpeg_exe
from app.utils.logger import logger


def extract_audio(
    video_path: str,
    output_format: str = "wav",
    sample_rate: int = 16000,
    channels: int = 1
) -> str:
    """
    使用 ffmpeg 从视频中提取音频

    Args:
        video_path: 视频文件路径
        output_format: 输出音频格式 (wav/mp3/m4a/aac)
        sample_rate: 采样率 (16000 适合 Whisper)
        channels: 声道数 (1=单声道, 2=立体声)

    Returns:
        输出音频文件路径
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"视频文件不存在: {video_path}")

    # 获取 ffmpeg 路径
    ffmpeg_exe = get_ffmpeg_exe()
    logger.info(f"使用 FFmpeg: {ffmpeg_exe}")

    # 构造输出路径
    video_dir = os.path.dirname(video_path)
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    output_path = os.path.join(video_dir, f"{video_name}.{output_format}")

    # ffmpeg 参数
    # -i: 输入文件
    # -vn: 不处理视频
    # -acodec: 音频编码器
    # -ar: 采样率
    # -ac: 声道数
    # -y: 覆盖已存在的文件

    codec_map = {
        "wav": "pcm_s16le",
        "mp3": "libmp3lame",
        "m4a": "aac",
        "aac": "aac"
    }

    cmd = [
        ffmpeg_exe,
        "-i", video_path,
        "-vn",  # 不处理视频流
        "-acodec", codec_map.get(output_format, "pcm_s16le"),
        "-ar", str(sample_rate),
        "-ac", str(channels),
        "-y",  # 覆盖输出文件
        output_path
    ]

    logger.info(f"提取音频: {video_path}")
    logger.info(f"输出文件: {output_path}")
    logger.info(f"命令: {' '.join(cmd)}")

    try:
        # 执行 ffmpeg
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )

        stdout, stderr = process.communicate()

        if process.returncode == 0:
            logger.success(f"音频提取成功: {output_path}")
            logger.info(f"文件大小: {os.path.getsize(output_path) / 1024 / 1024:.2f} MB")
            return output_path
        else:
            error_msg = stderr.decode('utf-8', errors='ignore')
            logger.error(f"FFmpeg 错误: {error_msg}")
            raise RuntimeError(f"音频提取失败: {error_msg}")

    except Exception as e:
        logger.error(f"音频提取出错: {e}")
        raise


def batch_extract_audio(
    directory: str,
    output_format: str = "wav",
    recursive: bool = False
) -> list:
    """
    批量提取目录中所有视频的音频

    Args:
        directory: 目录路径
        output_format: 输出音频格式
        recursive: 是否递归处理子目录

    Returns:
        成功提取的音频文件列表
    """
    video_extensions = ['.mp4', '.ts', '.flv', '.mkv', '.mov', '.avi']
    audio_files = []

    # 查找视频文件
    if recursive:
        pattern = "**/*"
    else:
        pattern = "*"

    for file_path in Path(directory).glob(pattern):
        if file_path.suffix.lower() in video_extensions:
            try:
                audio_path = extract_audio(str(file_path), output_format)
                audio_files.append(audio_path)
            except Exception as e:
                logger.error(f"处理 {file_path} 失败: {e}")
                continue

    return audio_files


def print_usage():
    """打印使用说明"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                    音频提取工具 v1.0                          ║
║              VoxCap 语音转文字辅助工具                          ║
╚══════════════════════════════════════════════════════════════╝

使用方法:
  python extract_audio.py <视频文件路径> [选项]

选项:
  --format <格式>    输出音频格式 (wav/mp3/m4a/aac), 默认: wav
  --rate <采样率>    采样率 (默认: 16000, 推荐: 16000)
  --channels <声道>  声道数 (1=单声道, 2=立体声, 默认: 1)
  --batch            批量模式: 处理整个目录
  --recursive        递归处理子目录

示例:
  # 单个文件提取
  python extract_audio.py "downloads/主播A_2026-02-08_12-30-45.mp4"

  # 批量提取目录中的所有视频
  python extract_audio.py "downloads" --batch

  # 提取为 MP3 格式
  python extract_audio.py "视频.mp4" --format mp3

  # 高质量立体声 WAV
  python extract_audio.py "视频.mp4" --rate 48000 --channels 2

推荐设置 (用于 Whisper 语音转文字):
  - 格式: WAV (无损)
  - 采样率: 16000 Hz (Whisper 推荐)
  - 声道: 1 (单声道, 减小文件大小)
""")


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print_usage()
        return

    # 解析参数
    input_path = sys.argv[1]
    output_format = "wav"
    sample_rate = 16000
    channels = 1
    batch_mode = False
    recursive = False

    i = 2
    while i < len(sys.argv):
        arg = sys.argv[i]

        if arg == "--format" and i + 1 < len(sys.argv):
            output_format = sys.argv[i + 1].lower().lstrip('.')
            i += 2
        elif arg == "--rate" and i + 1 < len(sys.argv):
            sample_rate = int(sys.argv[i + 1])
            i += 2
        elif arg == "--channels" and i + 1 < len(sys.argv):
            channels = int(sys.argv[i + 1])
            i += 2
        elif arg == "--batch":
            batch_mode = True
            i += 1
        elif arg == "--recursive":
            recursive = True
            i += 1
        else:
            i += 1

    try:
        if batch_mode:
            print(f"\n批量处理模式: {input_path}")
            audio_files = batch_extract_audio(input_path, output_format, recursive)
            print(f"\n✓ 成功提取 {len(audio_files)} 个音频文件")
        else:
            output_path = extract_audio(input_path, output_format, sample_rate, channels)
            print(f"\n✓ 音频已保存: {output_path}")

    except Exception as e:
        print(f"\n✗ 错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

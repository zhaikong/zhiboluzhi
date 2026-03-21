#!/usr/bin/env python3
"""macOS smoke test for transcription, short-video download, and app shutdown."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT_DIR / "tools" / "logs"
SMOKE_DIR = ROOT_DIR / "tools" / "tmp_smoke_macos"
DEFAULT_DOWNLOAD_URLS = [
    "https://www.kuaishou.com/f/X4cCwEtfx6bouwr",
    "https://www.kuaishou.com/f/X7zshlzlvxI3xUz",
]

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@dataclass
class SmokeResult:
    name: str
    ok: bool
    detail: str
    extra: dict[str, Any] | None = None


def _run(cmd: list[str], timeout: float = 60.0, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=ROOT_DIR,
        check=check,
        text=True,
        capture_output=True,
        timeout=timeout,
    )


def _ensure_dirs() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if SMOKE_DIR.exists():
        shutil.rmtree(SMOKE_DIR)
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)


def _pick_chinese_voice() -> str:
    proc = _run(["say", "-v", "?"], timeout=30.0)
    for line in proc.stdout.splitlines():
        if "中文（中国大陆）" in line:
            return line.split(maxsplit=1)[0]
    return "Tingting"


def _generate_test_audio() -> Path:
    voice = _pick_chinese_voice()
    aiff_path = SMOKE_DIR / "smoke_input.aiff"
    wav_path = SMOKE_DIR / "smoke_input.wav"
    sample_text = "北京时间二零二六年三月二十一日，VoxCap mac 冒烟测试，测试转写、下载和关闭流程。"

    _run(["say", "-v", voice, "-o", str(aiff_path), sample_text], timeout=60.0)
    _run(
        [
            "afconvert",
            "-f",
            "WAVE",
            "-d",
            "LEI16@16000",
            "-c",
            "1",
            str(aiff_path),
            str(wav_path),
        ],
        timeout=60.0,
    )
    return wav_path


async def run_transcription_smoke() -> SmokeResult:
    from app.core.config.config_manager import ConfigManager
    from app.core.transcription.whisper_service import WhisperService

    wav_path = _generate_test_audio()
    config_manager = ConfigManager(str(ROOT_DIR), resource_path=str(ROOT_DIR))
    service = WhisperService(config_manager)

    transcript = await service.transcribe(
        audio_path=str(wav_path),
        video_path=str(wav_path),
        model="funasr_nano_2512",
        language="zh",
        progress_callback=lambda stage, percent, message: print(
            f"[transcribe] {stage} {percent}% {message}",
            flush=True,
        ),
    )

    if not transcript or not transcript.transcription_text.strip():
        return SmokeResult(
            name="transcription",
            ok=False,
            detail="FunASR 转写未返回有效文本",
        )

    text = transcript.transcription_text.strip()
    return SmokeResult(
        name="transcription",
        ok=True,
        detail="FunASR 转写成功",
        extra={
            "audio_path": str(wav_path),
            "transcript_preview": text[:120],
            "transcript_length": len(text),
        },
    )


async def run_download_smoke() -> SmokeResult:
    from app.core.download.video_downloader import VideoDownloader
    from app.models.download.download_task_model import DownloadStatus

    downloader = VideoDownloader(max_concurrent=1)
    output_dir = SMOKE_DIR / "downloads"
    output_dir.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    configured_urls = [
        item.strip()
        for item in os.environ.get("VOXCAP_SMOKE_DOWNLOAD_URLS", "").split(",")
        if item.strip()
    ]
    candidate_urls = configured_urls or DEFAULT_DOWNLOAD_URLS

    for url in candidate_urls:
        task = await downloader.add_download(
            url=url,
            output_dir=str(output_dir),
            quality="best",
            progress_callback=lambda task_obj: print(
                f"[download] {task_obj.status.value} {task_obj.progress:.1f}% {task_obj.title}",
                flush=True,
            ),
        )

        deadline = time.monotonic() + 240.0
        while time.monotonic() < deadline:
            if task.status in {DownloadStatus.COMPLETED, DownloadStatus.FAILED}:
                break
            await asyncio.sleep(1.0)

        if task.status == DownloadStatus.COMPLETED and task.filepath and os.path.exists(task.filepath):
            return SmokeResult(
                name="download",
                ok=True,
                detail=f"短视频下载成功: {url}",
                extra={
                    "url": url,
                    "filepath": task.filepath,
                    "title": task.title,
                    "platform": task.platform,
                },
            )

        errors.append(f"{url}: {task.error or 'timeout'}")

    return SmokeResult(
        name="download",
        ok=False,
        detail="所有候选短视频链接均未下载成功",
        extra={"errors": errors},
    )


def _osascript(script: str, timeout: float = 20.0, check: bool = True) -> str:
    proc = _run(["osascript", "-e", script], timeout=timeout, check=check)
    return proc.stdout.strip()


def _find_voxcap_process_name() -> str:
    script = r'''
tell application "System Events"
	repeat with process_name in {"Flet", "Python", "python", "VoxCap"}
		if exists application process process_name then
			tell application process process_name
				try
					repeat with w in windows
						if name of w is "VoxCap" then
							return (contents of process_name) as text
						end if
					end repeat
				end try
			end tell
		end if
	end repeat
	repeat with p in application processes
		if name of p is "Finder" then
			-- Finder 可能正好打开了 VoxCap 项目目录，这里显式跳过
		else
			try
				repeat with w in windows of p
					if name of w is "VoxCap" then
						return name of p
					end if
				end repeat
			end try
		end if
	end repeat
end tell
return ""
'''
    try:
        return _osascript(script, timeout=10.0, check=False)
    except subprocess.TimeoutExpired:
        return ""


def _click_exit_button(proc_name: str, process: subprocess.Popen[str] | None = None) -> None:
    selectors = [
        'click button "退出程序" of window 1',
        'click button "退出程序" of sheet 1 of window 1',
        'click button "Exit Program" of window 1',
        'click button "Exit Program" of sheet 1 of window 1',
    ]

    for _ in range(20):
        if process is not None and process.poll() is not None:
            return
        for action in selectors:
            if process is not None and process.poll() is not None:
                return
            script = f'''
tell application "System Events"
	tell application process "{proc_name}"
		try
			{action}
			return "clicked"
		end try
	end tell
end tell
return ""
'''
            try:
                if _osascript(script, timeout=2.0) == "clicked":
                    return
            except subprocess.TimeoutExpired:
                pass
            except subprocess.CalledProcessError:
                pass
        time.sleep(0.5)

    # Fallback to Cmd+Q if the dialog button is not directly accessible.
    _osascript(
        f'''
tell application "System Events"
	tell application process "{proc_name}"
		keystroke "q" using command down
	end tell
end tell
''',
        timeout=5.0,
        check=False,
    )


def _wait_for_process_exit(process: subprocess.Popen[str], app_log: Path, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    saw_cleanup_log = False

    while time.monotonic() < deadline:
        if process.poll() is not None:
            return True

        if app_log.exists():
            try:
                log_text = app_log.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                log_text = ""

            if "Application cleanup finished" in log_text:
                saw_cleanup_log = True

        if saw_cleanup_log:
            time.sleep(0.5)
        else:
            time.sleep(1.0)

    return process.poll() is not None


def run_close_smoke() -> SmokeResult:
    app_log = LOG_DIR / "macos_smoke_app.log"
    with open(app_log, "w", encoding="utf-8") as log_fp:
        process = subprocess.Popen(
            [sys.executable, str(ROOT_DIR / "main.py")],
            cwd=ROOT_DIR,
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            text=True,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )

        try:
            deadline = time.monotonic() + 30.0
            proc_name = ""
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    return SmokeResult(
                        name="close",
                        ok=False,
                        detail="应用在关闭测试前已提前退出",
                        extra={"returncode": process.returncode, "log": str(app_log)},
                    )
                proc_name = _find_voxcap_process_name()
                if proc_name:
                    break
                time.sleep(1.0)

            if not proc_name:
                process.terminate()
                return SmokeResult(
                    name="close",
                    ok=False,
                    detail="未找到 VoxCap 窗口，无法执行关闭冒烟",
                    extra={"log": str(app_log)},
                )

            _osascript(
                f'tell application "System Events" to set frontmost of first application process whose name is "{proc_name}" to true',
                timeout=10.0,
                check=False,
            )
            _osascript(
                f'tell application "System Events" to tell application process "{proc_name}" to click button 1 of window 1',
                timeout=10.0,
                check=False,
            )
            _click_exit_button(proc_name, process)

            if not _wait_for_process_exit(process, app_log, timeout=30.0):
                process.kill()
                return SmokeResult(
                    name="close",
                    ok=False,
                    detail="应用未在 30 秒内完成关闭",
                    extra={"log": str(app_log)},
                )

            return SmokeResult(
                name="close",
                ok=process.returncode == 0,
                detail="应用关闭流程执行完成" if process.returncode == 0 else "应用退出码非 0",
                extra={"returncode": process.returncode, "log": str(app_log)},
            )
        finally:
            if process.poll() is None:
                process.kill()


async def main() -> int:
    if sys.platform != "darwin":
        print("smoke_macos.py 仅支持 macOS", file=sys.stderr)
        return 2

    _ensure_dirs()
    started_at = time.strftime("%Y-%m-%d %H:%M:%S")
    results = [
        await run_transcription_smoke(),
        await run_download_smoke(),
        run_close_smoke(),
    ]

    report = {
        "started_at": started_at,
        "python": sys.executable,
        "results": [asdict(item) for item in results],
    }
    report_path = LOG_DIR / "macos_smoke_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for item in results:
        prefix = "PASS" if item.ok else "FAIL"
        print(f"[{prefix}] {item.name}: {item.detail}")
        if item.extra:
            print(json.dumps(item.extra, ensure_ascii=False, indent=2))

    print(f"[INFO] report: {report_path}")
    return 0 if all(item.ok for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

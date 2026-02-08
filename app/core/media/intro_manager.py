"""
IntroManager - 片头管理器

功能:
1. 获取北京时间
2. 探测视频文件参数（分辨率、编码、帧率）
3. 生成动态时钟片头
4. 录制北京时间校准网页
5. 截取主播主页并转换为视频

作者: VoxCap Project (移植)
许可: Apache-2.0
"""

import asyncio
import json
import os
import sys
import subprocess
from datetime import datetime, timedelta
import httpx

from ...utils.app_paths import get_user_data_dir
from ...utils.logger import logger


class IntroManager:
    """片头管理器 - 负责生成时间认证视频和片头内容"""

    _playwright_ready = None

    def __init__(self, app):
        self.app = app
        self.playwright_browsers_dir = os.path.join(get_user_data_dir("VoxCap"), "playwright")
        os.makedirs(self.playwright_browsers_dir, exist_ok=True)
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", self.playwright_browsers_dir)

    def _get_font_path(self) -> str:
        """Get system font path for Chinese text rendering."""
        font_path = ""
        if sys.platform == "darwin":
            candidates = [
                "/System/Library/Fonts/PingFang.ttc",
                "/System/Library/Fonts/STHeiti Light.ttc",
                "/System/Library/Fonts/STHeiti Medium.ttc"
            ]
            for c in candidates:
                if os.path.exists(c):
                    font_path = c
                    break
        elif sys.platform == "win32":
            font_path = "C\\\\:/Windows/Fonts/msyh.ttc"
        return font_path

    @staticmethod
    def _is_missing_playwright_browser(error: Exception) -> bool:
        msg = str(error).lower()
        return (
            "executable doesn't exist" in msg
            or "playwright install" in msg
            or "browser_type.launch" in msg
        )

    async def _install_playwright_chromium(self) -> bool:
        try:
            from playwright._impl._driver import compute_driver_executable, get_driver_env
        except Exception as e:
            logger.error(f"Playwright driver import failed: {e}")
            return False

        try:
            driver_executable, driver_cli = compute_driver_executable()
        except Exception as e:
            logger.error(f"Playwright driver path failed: {e}")
            return False

        logger.info("Installing Playwright Chromium browser...")
        try:
            env = get_driver_env()
            env["PLAYWRIGHT_BROWSERS_PATH"] = self.playwright_browsers_dir
            process = await asyncio.create_subprocess_exec(
                driver_executable,
                driver_cli,
                "install",
                "chromium",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()
            if process.returncode != 0:
                logger.error(f"Playwright install failed: {stderr.decode() if stderr else 'Unknown error'}")
                return False
            logger.info("Playwright Chromium installed successfully")
            return True
        except Exception as e:
            logger.error(f"Playwright install exception: {e}")
            return False

    async def _ensure_playwright_chromium(self) -> bool:
        if IntroManager._playwright_ready is True:
            return True
        if IntroManager._playwright_ready is False:
            return False
        IntroManager._playwright_ready = await self._install_playwright_chromium()
        return IntroManager._playwright_ready

    async def get_beijing_time(self) -> str:
        """
        从可靠服务器（百度）获取北京时间
        网络失败时回退到系统时间
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.head("https://www.baidu.com")
                date_str = resp.headers.get("date")
                if date_str:
                    gmt_time = datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %Z")
                    beijing_time = gmt_time + timedelta(hours=8)
                    return f"北京时间: {beijing_time.strftime('%Y-%m-%d %H:%M:%S')}"
        except Exception as e:
            logger.warning(f"Failed to fetch network time: {e}")

        return f"北京时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    async def probe_file(self, file_path: str) -> dict:
        """探测视频文件参数"""
        from ...scripts.ffmpeg_install import get_ffmpeg_exe

        cmd = [
            get_ffmpeg_exe().replace("ffmpeg.exe", "ffprobe.exe") if sys.platform == "win32" else "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            file_path
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            stdout, _ = await process.communicate()
            if process.returncode == 0:
                return json.loads(stdout.decode())
            return {}
        except Exception as e:
            logger.error(f"FFprobe failed: {e}")
            return {}

    async def generate_dynamic_clock_video(
        self,
        output_path: str,
        width: int = 1280,
        height: int = 720,
        duration: int = 5,
        frame_rate: str = "30/1",
        pix_fmt: str = "yuv420p",
        sample_rate: str = "44100",
        channel_layout: str = "stereo"
    ) -> bool:
        """
        生成动态时钟片头视频
        使用图像序列方法 - 每秒生成一张图像，时间递增
        """
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError:
            logger.error("PIL not installed. Run: pip install pillow")
            return False

        # 获取当前北京时间作为基准
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.head("https://www.baidu.com")
                date_str = resp.headers.get("date")
                if date_str:
                    gmt_time = datetime.strptime(date_str, "%a, %d %b %Y %H:%M:%S %Z")
                    beijing_time = gmt_time + timedelta(hours=8)
                else:
                    beijing_time = datetime.now()
        except Exception as e:
            logger.warning(f"Failed to get network time: {e}")
            beijing_time = datetime.now()

        logger.info(f"Generating dynamic clock: {width}x{height}, {duration}s")

        # 创建临时目录存放图像序列
        import tempfile
        temp_dir = tempfile.mkdtemp()

        try:
            # 加载字体
            font_path = self._get_font_path()
            is_portrait = width < height
            font_size = int(width / 12) if is_portrait else int(height / 12)

            try:
                font_title = ImageFont.truetype(font_path, font_size)
                font_time = ImageFont.truetype(font_path, font_size)
            except:
                font_title = ImageFont.load_default()
                font_time = ImageFont.load_default()

            # 每秒生成一张图像
            image_files = []
            for i in range(duration):
                current_time = beijing_time + timedelta(seconds=i)
                time_str = current_time.strftime("%Y-%m-%d %H:%M:%S")

                # 创建图像
                img = Image.new('RGB', (width, height), color='black')
                draw = ImageDraw.Draw(img)

                if is_portrait:
                    # 竖屏：两行显示
                    title_text = "北京时间"
                    bbox_title = draw.textbbox((0, 0), title_text, font=font_title)
                    title_w = bbox_title[2] - bbox_title[0]
                    title_x = (width - title_w) // 2
                    title_y = int(height * 0.4)

                    bbox_time = draw.textbbox((0, 0), time_str, font=font_time)
                    time_w = bbox_time[2] - bbox_time[0]
                    time_x = (width - time_w) // 2
                    time_y = int(height * 0.5)

                    draw.text((title_x, title_y), title_text, font=font_title, fill='white')
                    draw.text((time_x, time_y), time_str, font=font_time, fill='white')
                else:
                    # 横屏：单行显示
                    full_text = f"北京时间 {time_str}"
                    bbox = draw.textbbox((0, 0), full_text, font=font_title)
                    text_w = bbox[2] - bbox[0]
                    text_h = bbox[3] - bbox[1]
                    text_x = (width - text_w) // 2
                    text_y = (height - text_h) // 2

                    draw.text((text_x, text_y), full_text, font=font_title, fill='white')

                # 保存图像
                img_path = os.path.join(temp_dir, f"frame_{i:03d}.png")
                img.save(img_path)
                image_files.append(img_path)

            # 使用 FFmpeg 将图像序列转换为视频
            from ...scripts.ffmpeg_install import get_ffmpeg_exe
            ffmpeg_exe = get_ffmpeg_exe()

            fps_num = int(frame_rate.split('/')[0])
            fps_den = int(frame_rate.split('/')[1]) if '/' in frame_rate else 1
            fps_value = fps_num / fps_den

            cmd = [
                ffmpeg_exe, "-y",
                "-framerate", "1",  # 每秒1张图像
                "-i", os.path.join(temp_dir, "frame_%03d.png"),
                "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl={channel_layout}:d={duration}",
                "-filter_complex",
                f"[0:v]fps={fps_value},format={pix_fmt}[v_out];[1:a]aformat=sample_rates={sample_rate}:channel_layouts={channel_layout}[a_out]",
                "-map", "[v_out]",
                "-map", "[a_out]",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-c:a", "aac",
                "-video_track_timescale", "90000",
                "-t", str(duration),
                output_path
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"Failed to generate dynamic clock: {stderr.decode()}")
                return False

            logger.info(f"Dynamic clock video generated: {output_path}")
            return True

        except Exception as e:
            logger.error(f"Dynamic clock generation exception: {e}")
            return False
        finally:
            # 清理临时文件
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def capture_page_screenshot(self, page_url: str, output_path: str, wait_time: int = 5000) -> bool:
        """
        使用 Playwright 截取网页截图
        用于截取主播主页显示 IP 位置
        """
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright not installed")
            return False

        logger.info(f"Capturing screenshot: {page_url}")

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--no-sandbox'
                    ]
                )

                context = await browser.new_context(
                    viewport={'width': 1920, 'height': 1080},
                    user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
                )

                page = await context.new_page()
                await page.goto(
                    page_url,
                    wait_until='domcontentloaded',
                    timeout=60000
                )
                await page.wait_for_timeout(wait_time)
                await page.screenshot(path=output_path, full_page=False)
                await browser.close()

            logger.info(f"Screenshot saved: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Screenshot capture failed: {e}")
            logger.warning("提示：请使用博主的完整主页URL（不要使用短链接）")
            return False

    async def generate_screenshot_video(
        self,
        screenshot_path: str,
        output_path: str,
        width: int = 1280,
        height: int = 720,
        duration: int = 5,
        frame_rate: str = "30/1",
        pix_fmt: str = "yuv420p",
        sample_rate: str = "44100",
        channel_layout: str = "stereo"
    ) -> bool:
        """将截图转换为视频片段"""
        if not os.path.exists(screenshot_path):
            logger.error(f"Screenshot not found: {screenshot_path}")
            return False

        logger.info(f"Converting screenshot to video: {duration}s, {width}x{height}")

        from ...scripts.ffmpeg_install import get_ffmpeg_exe
        ffmpeg_exe = get_ffmpeg_exe()

        target_aspect = width / height

        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop", "1",
            "-i", screenshot_path,
            "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl={channel_layout}:d={duration}",
            "-filter_complex",
            f"[0:v]crop='if(gt(iw/ih,{target_aspect}),ih*{target_aspect},iw)':'if(gt(iw/ih,{target_aspect}),ih,iw/{target_aspect})',scale={width}:{height},format={pix_fmt}[v_out];"
            f"[1:a]aformat=sample_rates={sample_rate}:channel_layouts={channel_layout}[a_out]",
            "-map", "[v_out]",
            "-map", "[a_out]",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-c:a", "aac",
            "-t", str(duration),
            "-video_track_timescale", "90000",
            output_path
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"Screenshot video generation failed: {stderr.decode()}")
                return False
            logger.info(f"Screenshot video generated: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Screenshot video exception: {e}")
            return False

    async def generate_webpage_recording(
        self,
        page_url: str,
        output_path: str,
        width: int = 1280,
        height: int = 720,
        duration: int = 10,
        capture_fps: int = 30,
        frame_rate: str = "30/1",
        pix_fmt: str = "yuv420p",
        sample_rate: str = "44100",
        channel_layout: str = "stereo"
    ) -> bool:
        """使用 Playwright 录制网页并编码为 MP4"""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright not installed")
            return False

        import tempfile
        import shutil

        duration = max(1, int(duration))
        target_fps = int(capture_fps)
        if target_fps not in (25, 30):
            target_fps = 30

        temp_dir = tempfile.mkdtemp()
        record_dir = os.path.join(temp_dir, "recordings")
        os.makedirs(record_dir, exist_ok=True)

        try:
            logger.info(f"Recording time proof page: {page_url}, {duration}s @ {target_fps}fps")
            async with async_playwright() as p:
                try:
                    browser = await p.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-sandbox"
                        ]
                    )
                except Exception as e:
                    if self._is_missing_playwright_browser(e):
                        logger.warning("Playwright browser missing, attempting install...")
                        if await self._ensure_playwright_chromium():
                            browser = await p.chromium.launch(
                                headless=True,
                                args=[
                                    "--disable-blink-features=AutomationControlled",
                                    "--no-sandbox"
                                ]
                            )
                        else:
                            logger.error("Playwright browser install failed")
                            return False
                    else:
                        logger.error(f"Playwright launch failed: {e}")
                        return False

                context = await browser.new_context(
                    viewport={"width": width, "height": height},
                    record_video_dir=record_dir,
                    record_video_size={"width": width, "height": height},
                    device_scale_factor=1,
                    user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
                )

                page = await context.new_page()
                await page.goto(page_url, wait_until="domcontentloaded", timeout=60000)
                await page.wait_for_timeout(1000)
                await page.wait_for_timeout(int(duration * 1000))

                video = page.video
                await page.close()
                await context.close()

                if video is None:
                    logger.error("Playwright video capture unavailable")
                    return False

                video_path = await video.path()
                await browser.close()

            from ...scripts.ffmpeg_install import get_ffmpeg_exe
            ffmpeg_exe = get_ffmpeg_exe()

            fps_value = float(target_fps)

            cmd = [
                ffmpeg_exe, "-y",
                "-i", video_path,
                "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl={channel_layout}:d={duration}",
                "-filter_complex",
                f"[0:v]fps={fps_value},format={pix_fmt}[v_out];"
                f"[1:a]aformat=sample_rates={sample_rate}:channel_layouts={channel_layout}[a_out]",
                "-map", "[v_out]",
                "-map", "[a_out]",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-c:a", "aac",
                "-video_track_timescale", "90000",
                "-t", str(duration),
                output_path
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"Time proof recording failed: {stderr.decode()}")
                return False

            logger.info(f"Time proof video generated: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Time proof recording exception: {e}")
            return False
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def generate_time_proof_video(
        self,
        page_url: str,
        output_path: str,
        duration: int = 10,
        capture_fps: int = 30,
        width: int = 1920,
        height: int = 1080,
        frame_rate: str = "30/1",
        pix_fmt: str = "yuv420p",
        sample_rate: str = "44100",
        channel_layout: str = "stereo"
    ) -> bool:
        """
        专门用于预生成时间认证视频
        使用通用参数生成，确保与大多数直播录制格式兼容
        """
        return await self.generate_webpage_recording(
            page_url=page_url,
            output_path=output_path,
            width=width,
            height=height,
            duration=duration,
            capture_fps=capture_fps,
            frame_rate=frame_rate,
            pix_fmt=pix_fmt,
            sample_rate=sample_rate,
            channel_layout=channel_layout
        )

    async def generate_combined_intro(
        self,
        props: dict,
        output_path: str,
        streamer_page_url: str = None,
        time_proof_url: str = None,
        time_proof_duration: int = 10,
        time_proof_capture_fps: int = 1,
        screenshot_duration: int = 5
    ) -> bool:
        """
        生成组合片头视频：
        1. 可选的北京时间校准网页录制
        2. 主播主页截图（screenshot_duration 秒）- 如果提供了 URL
        """
        video_stream = next((s for s in props.get("streams", []) if s["codec_type"] == "video"), None)
        audio_stream = next((s for s in props.get("streams", []) if s["codec_type"] == "audio"), None)

        if not video_stream:
            logger.error("No video stream found in probe data")
            return False

        # 提取视频参数
        width = video_stream.get("width", 1280)
        height = video_stream.get("height", 720)
        pix_fmt = video_stream.get("pix_fmt", "yuv420p")
        frame_rate = video_stream.get("r_frame_rate", "30/1")
        if frame_rate == "0/0":
            frame_rate = "30/1"

        # 提取音频参数
        sample_rate = "44100"
        channel_layout = "stereo"
        if audio_stream:
            sample_rate = str(audio_stream.get("sample_rate", "44100"))
            channel_layout = audio_stream.get("channel_layout", "stereo")
            if channel_layout == "unknown":
                channels = str(audio_stream.get("channels", 2))
                channel_layout = "stereo" if channels == "2" else "mono"

        output_dir = os.path.dirname(output_path)
        screenshot_path = os.path.join(output_dir, "temp_screenshot.png")
        screenshot_video_path = os.path.join(output_dir, "temp_screenshot.mp4")
        time_proof_video_path = os.path.join(output_dir, "temp_timeproof.mp4")
        concat_list_path = os.path.join(output_dir, "concat_list.txt")
        intro_segments = []

        try:
            if time_proof_url:
                time_proof_success = await self.generate_webpage_recording(
                    time_proof_url,
                    time_proof_video_path,
                    width,
                    height,
                    time_proof_duration,
                    time_proof_capture_fps,
                    frame_rate,
                    pix_fmt,
                    sample_rate,
                    channel_layout
                )
                if time_proof_success:
                    intro_segments.append(time_proof_video_path)
                else:
                    logger.warning("Time proof recording failed, continuing without it")

            if streamer_page_url:
                screenshot_success = await self.capture_page_screenshot(streamer_page_url, screenshot_path)
                if screenshot_success:
                    video_success = await self.generate_screenshot_video(
                        screenshot_path, screenshot_video_path,
                        width, height, screenshot_duration,
                        frame_rate, pix_fmt, sample_rate, channel_layout
                    )
                    if video_success:
                        intro_segments.append(screenshot_video_path)
                    else:
                        logger.warning("Screenshot video generation failed, skipping screenshot intro")
                else:
                    logger.warning("Screenshot capture failed, skipping screenshot intro")

            if not intro_segments:
                logger.warning("No intro segments generated")
                return False

            if len(intro_segments) == 1:
                os.rename(intro_segments[0], output_path)
                logger.info(f"Intro generated: {output_path}")
                return True

            with open(concat_list_path, "w") as f:
                for segment in intro_segments:
                    f.write(f"file '{segment}'\n")

            from ...scripts.ffmpeg_install import get_ffmpeg_exe
            ffmpeg_exe = get_ffmpeg_exe()

            cmd = [
                ffmpeg_exe, "-y",
                "-f", "concat", "-safe", "0",
                "-i", concat_list_path,
                "-c", "copy",
                output_path
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"Concat failed: {stderr.decode()}")
                os.rename(intro_segments[0], output_path)
            else:
                logger.info(f"Combined intro generated: {output_path}")

            return True

        except Exception as e:
            logger.error(f"Combined intro generation failed: {e}")
            return False
        finally:
            for temp_file in [
                screenshot_video_path,
                screenshot_path,
                time_proof_video_path,
                concat_list_path,
            ]:
                if temp_file and os.path.exists(temp_file) and os.path.abspath(temp_file) != os.path.abspath(output_path):
                    try:
                        os.remove(temp_file)
                    except Exception:
                        pass

    async def generate_intro(self, props: dict, output_path: str, text_content: str, duration: int = 5):
        """
        生成与目标视频属性严格匹配的片头视频
        """
        video_stream = next((s for s in props.get("streams", []) if s["codec_type"] == "video"), None)
        audio_stream = next((s for s in props.get("streams", []) if s["codec_type"] == "audio"), None)

        if not video_stream:
            logger.error("No video stream found in probe data")
            return False

        # 提取严格参数
        width = video_stream.get("width", 1280)
        height = video_stream.get("height", 720)
        pix_fmt = video_stream.get("pix_fmt", "yuv420p")

        # 帧率处理
        r_frame_rate = video_stream.get("r_frame_rate", "30/1")
        if r_frame_rate == "0/0":
            r_frame_rate = "30/1"

        # 音频参数
        sample_rate = "44100"
        channels = "2"
        channel_layout = "stereo"
        if audio_stream:
            sample_rate = str(audio_stream.get("sample_rate", "44100"))
            channels = str(audio_stream.get("channels", 2))
            channel_layout = audio_stream.get("channel_layout", "stereo")
            if channel_layout == "unknown":
                channel_layout = "stereo" if channels == "2" else "mono"

        # 字体路径
        font_path = ""
        if sys.platform == "darwin":
            candidates = [
                "/System/Library/Fonts/PingFang.ttc",
                "/System/Library/Fonts/STHeiti Light.ttc",
                "/System/Library/Fonts/STHeiti Medium.ttc"
            ]
            for c in candidates:
                if os.path.exists(c):
                    font_path = c
                    break
        elif sys.platform == "win32":
            font_path = "C\\\\:/Windows/Fonts/msyh.ttc"

        # 转义
        escaped_text = text_content.replace(":", "\\:").replace("'", "")
        font_option = f":fontfile='{font_path}'" if font_path else ""

        # 自适应字体大小（竖屏 vs 横屏）
        is_portrait = width < height
        if is_portrait:
            # 竖屏：使用宽度作为参考，分成两行
            parts = escaped_text.split("\\: ", 1)
            if len(parts) == 2:
                line1 = parts[0] + "\\:"
                line2 = parts[1]
                font_size = "w/10"
                text_filter = f"drawtext=text='{line1}'{font_option}:fontcolor=white:fontsize={font_size}:x=(w-text_w)/2:y=h*0.4,drawtext=text='{line2}'{font_option}:fontcolor=white:fontsize={font_size}:x=(w-text_w)/2:y=h*0.5"
            else:
                font_size = "w/10"
                text_filter = f"drawtext=text='{escaped_text}'{font_option}:fontcolor=white:fontsize={font_size}:x=(w-text_w)/2:y=(h-text_h)/2"
        else:
            # 横屏：使用高度作为参考
            font_size = "h/15"
            text_filter = f"drawtext=text='{escaped_text}'{font_option}:fontcolor=white:fontsize={font_size}:x=(w-text_w)/2:y=(h-text_h)/2"

        logger.info(f"Generating matched intro: {width}x{height} @ {r_frame_rate}fps, {sample_rate}Hz {channel_layout}")

        from ...scripts.ffmpeg_install import get_ffmpeg_exe
        ffmpeg_exe = get_ffmpeg_exe()

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:d={duration}:r={r_frame_rate}",
            "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl={channel_layout}:d={duration}",
            "-filter_complex",
            f"[0:v]{text_filter},format={pix_fmt}[v_out];[1:a]aformat=sample_rates={sample_rate}:channel_layouts={channel_layout}[a_out]",
            "-map", "[v_out]",
            "-map", "[a_out]",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-c:a", "aac",
            "-video_track_timescale", "90000",
            output_path
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                startupinfo=self.app.subprocess_start_up_info
            )
            _, stderr = await process.communicate()

            if process.returncode != 0:
                logger.error(f"Failed to generate intro: {stderr.decode()}")
                return False
            return True
        except Exception as e:
            logger.error(f"Intro generation exception: {e}")
            return False

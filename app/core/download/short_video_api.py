"""
短视频专用 API 下载模块
支持抖音、快手短视频下载
"""

import re
import json
import httpx
import asyncio
import subprocess
from typing import Dict, Optional, Any
from urllib.parse import urljoin
from ...utils.logger import logger


class DouyinVideoAPI:
    """抖音短视频 API"""

    API_URL = "https://www.douyin.com/aweme/v1/web/aweme/detail/"
    WEB_URL = "https://www.douyin.com/video/"
    MOBILE_UA = (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
    )

    def __init__(self, proxy_addr: Optional[str] = None, cookie_header: Optional[str] = None):
        self.proxy_addr = proxy_addr
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.douyin.com/",
            "Accept": "application/json",
        }
        if cookie_header:
            self.headers["Cookie"] = cookie_header

    async def get_video_info(self, url: str) -> Dict[str, Any]:
        """获取短视频信息"""
        strategies = (
            self._extract_from_share_page,
            self._get_video_info_via_api,
            self._extract_with_local_browser_context,
        )
        last_error: Exception | None = None
        for strategy in strategies:
            try:
                info = await strategy(url)
                if info and info.get("video_url"):
                    return info
            except Exception as e:
                last_error = e
                logger.warning(f"Douyin strategy {strategy.__name__} failed: {e}")

        if last_error:
            raise last_error
        raise ValueError("抖音视频解析失败")

    async def _get_video_info_via_api(self, url: str) -> Dict[str, Any]:
        """通过网页接口获取视频信息。"""
        try:
            aweme_id = await self._extract_aweme_id(url)
            if not aweme_id:
                raise ValueError(f"无法从 URL 提取 aweme_id: {url}")

            logger.info(f"Douyin: extracted aweme_id = {aweme_id}")

            # 2. 构建请求参数
            params = {
                "aweme_id": aweme_id,
                "aid": "6383",
                "device_platform": "webapp",
                "os": "windows",
            }

            # 3. 生成 a_bogus 签名
            from .douyin_sign import generate_a_bogus
            url_params = "&".join(f"{k}={v}" for k, v in params.items())
            a_bogus = generate_a_bogus(url_params, self.headers["User-Agent"])
            params["a_bogus"] = a_bogus

            logger.debug(f"Douyin: generated a_bogus = {a_bogus[:20]}...")

            # 4. 发送请求
            async with httpx.AsyncClient(
                proxy=self.proxy_addr,
                headers=self.headers,
                timeout=30,
                follow_redirects=True
            ) as client:
                response = await client.get(self.API_URL, params=params)

                # 检查响应状态
                if response.status_code != 200:
                    raise ValueError(f"HTTP 错误: {response.status_code}")

                data = response.json()

            # 5. 解析响应
            if data.get("status_code") != 0:
                error_msg = data.get("status_msg", "Unknown error")
                raise ValueError(f"API 错误: {error_msg}")

            aweme_data = data.get("aweme_detail")
            if not aweme_data:
                raise ValueError("响应中缺少 aweme_detail 数据")

            return self._parse_video_data(aweme_data)

        except httpx.HTTPError as e:
            raise ValueError(f"网络请求失败: {e}")
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 解析失败: {e}")
        except Exception as e:
            logger.error(f"Douyin API error: {e}")
            raise

    @staticmethod
    def _decode_js_string(value: str) -> str:
        try:
            return json.loads(f'"{value}"')
        except Exception:
            return value.replace("\\/", "/").replace("\\u002F", "/")

    @staticmethod
    def _normalize_play_url(url: str) -> str:
        if not url:
            return url
        normalized = url.replace("/playwm/", "/play/")
        normalized = normalized.replace("playwm/?", "play/?")
        return normalized

    async def _fetch_share_page_html(self, url: str) -> str:
        headers = [
            "curl",
            "-L",
            "--max-redirs",
            "5",
            "-A",
            self.MOBILE_UA,
            "-e",
            "https://www.douyin.com/",
            url,
        ]
        process = await asyncio.create_subprocess_exec(
            *headers,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        if process.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="ignore") if stderr else "curl failed"
            raise ValueError(f"获取抖音分享页失败: {error_msg.strip()}")
        html = stdout.decode("utf-8", errors="ignore")
        if not html:
            raise ValueError("抖音分享页为空")
        return html

    def _parse_share_page_html(self, html: str) -> Dict[str, Any]:
        url_patterns = [
            r'"play_addr_h264":\{.*?"url_list":\["([^"]+)"',
            r'"play_addr":\{.*?"url_list":\["([^"]+)"',
        ]
        play_url = ""
        for pattern in url_patterns:
            match = re.search(pattern, html, re.S)
            if match:
                play_url = self._decode_js_string(match.group(1))
                break

        if not play_url:
            raise ValueError("分享页中未找到 play_addr")

        def extract(pattern: str, default: str = "") -> str:
            match = re.search(pattern, html, re.S)
            return self._decode_js_string(match.group(1)) if match else default

        statistics = {
            "digg_count": int(extract(r'"digg_count":(\d+)', "0") or 0),
            "comment_count": int(extract(r'"comment_count":(\d+)', "0") or 0),
            "share_count": int(extract(r'"share_count":(\d+)', "0") or 0),
            "play_count": int(extract(r'"play_count":(\d+)', "0") or 0),
        }

        return {
            "title": extract(r'"desc":"((?:\\.|[^"])*)"'),
            "video_url": self._normalize_play_url(play_url),
            "video_urls": [self._normalize_play_url(play_url)],
            "cover": extract(r'"cover":\{.*?"url_list":\["([^"]+)"', ""),
            "author": {
                "uid": extract(r'"uid":"([^"]+)"', ""),
                "unique_id": extract(r'"unique_id":"([^"]+)"', ""),
                "nickname": extract(r'"nickname":"((?:\\.|[^"])*)"', ""),
                "avatar": extract(r'"avatar_thumb":\{.*?"url_list":\["([^"]+)"', ""),
            },
            "aweme_id": extract(r'"aweme_id":"(\d+)"', ""),
            "duration": float(extract(r'"duration":(\d+)', "0") or 0) / 1000,
            "statistics": statistics,
        }

    async def _extract_from_share_page(self, url: str) -> Dict[str, Any]:
        resolved_url = await self._resolve_short_url(url) if "v.douyin.com" in url else url
        share_url = resolved_url
        if "www.douyin.com/video/" in resolved_url:
            aweme_match = re.search(r"/video/(\d+)", resolved_url)
            if aweme_match:
                share_url = f"https://www.iesdouyin.com/share/video/{aweme_match.group(1)}/"

        html = await self._fetch_share_page_html(share_url)
        return self._parse_share_page_html(html)

    async def _extract_with_local_browser_context(self, url: str) -> Dict[str, Any]:
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise ValueError(f"Playwright 未安装，无法使用本机浏览器上下文: {exc}") from exc

        media_urls: list[str] = []
        html = ""
        title = ""
        response_url = ""

        async with async_playwright() as playwright:
            launchers = [
                {"channel": "chrome"},
                {"channel": "msedge"},
                {},
            ]
            last_error = None
            for launch_kwargs in launchers:
                browser = None
                try:
                    browser = await playwright.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                            "--disable-gpu",
                        ],
                        **launch_kwargs,
                    )
                    context = await browser.new_context(
                        user_agent=self.MOBILE_UA,
                        viewport={"width": 430, "height": 932},
                    )
                    page = await context.new_page()
                    page.on(
                        "response",
                        lambda r: media_urls.append(r.url)
                        if (".mp4" in r.url or ".m3u8" in r.url or "playwm" in r.url or "/play/" in r.url)
                        else None,
                    )
                    await page.goto(url, wait_until="commit", timeout=30000)
                    await page.wait_for_timeout(5000)
                    response_url = page.url
                    title = await page.title()
                    html = await page.content()
                    video_count = await page.locator("video").count()
                    if video_count:
                        src = await page.locator("video").evaluate("el => el.currentSrc || el.src || ''")
                        if src:
                            media_urls.append(src)
                    await context.close()
                    await browser.close()
                    break
                except Exception as e:
                    last_error = e
                    if browser is not None:
                        await browser.close()
            else:
                raise ValueError(f"本机浏览器上下文解析失败: {last_error}")

        if html:
            try:
                return self._parse_share_page_html(html)
            except Exception:
                pass

        if not media_urls:
            raise ValueError("本机浏览器上下文未捕获到视频地址")

        media_url = self._normalize_play_url(media_urls[-1])
        aweme_match = re.search(r"/video/(\d+)", response_url or url)
        return {
            "title": title.replace("- 抖音", "").strip(),
            "video_url": media_url,
            "video_urls": [media_url],
            "cover": "",
            "author": {"uid": "", "unique_id": "", "nickname": "", "avatar": ""},
            "aweme_id": aweme_match.group(1) if aweme_match else "",
            "duration": 0,
            "statistics": {},
        }

    async def _extract_aweme_id(self, url: str) -> Optional[str]:
        """从 URL 提取 aweme_id"""
        try:
            # 处理短链接
            if "v.douyin.com" in url:
                logger.debug(f"Douyin: resolving short URL {url}")
                url = await self._resolve_short_url(url)
                logger.debug(f"Douyin: resolved to {url}")

            # 从 URL 中提取 ID
            # 支持格式：
            # - https://www.douyin.com/video/7123456789012345678
            # - https://www.douyin.com/aweme/7123456789012345678
            # - https://www.douyin.com/user/.../video/7123456789012345678
            patterns = [
                r"/video/(\d+)",
                r"/aweme/(\d+)",
                r"aweme_id=(\d+)",
            ]

            for pattern in patterns:
                match = re.search(pattern, url)
                if match:
                    return match.group(1)

            return None

        except Exception as e:
            logger.warning(f"Failed to extract aweme_id from {url}: {e}")
            return None

    async def _resolve_short_url(self, url: str) -> str:
        """解析短链接"""
        try:
            current_url = url
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
                for _ in range(5):
                    response = await client.get(current_url, headers=self.headers)
                    location = response.headers.get("location")
                    if not location:
                        final_url = str(response.url)
                        logger.debug(f"Short URL resolved: {url} -> {final_url}")
                        return final_url

                    current_url = urljoin(str(response.url), location)
                    if "/video/" in current_url or "/aweme/" in current_url:
                        logger.debug(f"Short URL resolved: {url} -> {current_url}")
                        return current_url

                logger.debug(f"Short URL resolved with redirect chain end: {url} -> {current_url}")
                return current_url
        except Exception as e:
            logger.warning(f"Failed to resolve short URL {url}: {type(e).__name__}: {e}")
            return url

    def _parse_video_data(self, aweme_data: Dict) -> Dict[str, Any]:
        """解析视频数据"""
        try:
            video_info = aweme_data.get("video", {})
            if not video_info:
                raise ValueError("缺少视频信息")

            # 获取视频 URL（优先无水印）
            play_addr = video_info.get("play_addr", {})
            video_urls = play_addr.get("url_list", [])

            # 获取下载地址（play_addr_h264）
            play_addr_h264 = video_info.get("play_addr_h264", {})
            if play_addr_h264.get("url_list"):
                video_urls = play_addr_h264["url_list"]

            if not video_urls:
                raise ValueError("无法获取视频下载链接")

            # 获取封面
            cover = video_info.get("cover", {}).get("url_list", [""])[0]
            origin_cover = video_info.get("origin_cover", {}).get("url_list", [""])[0]

            # 获取作者信息
            author = aweme_data.get("author", {})
            author_info = {
                "uid": author.get("uid"),
                "unique_id": author.get("unique_id"),
                "nickname": author.get("nickname"),
                "avatar": author.get("avatar_thumb", {}).get("url_list", [""])[0],
            }

            # 获取统计数据
            statistics = aweme_data.get("statistics", {})
            stats_info = {
                "digg_count": statistics.get("digg_count", 0),
                "comment_count": statistics.get("comment_count", 0),
                "share_count": statistics.get("share_count", 0),
                "play_count": statistics.get("play_count", 0),
            }

            return {
                "title": aweme_data.get("desc", ""),
                "video_url": video_urls[0] if video_urls else None,
                "video_urls": video_urls,  # 提供多个备用链接
                "cover": origin_cover or cover,
                "author": author_info,
                "aweme_id": aweme_data.get("aweme_id"),
                "duration": video_info.get("duration", 0) / 1000,  # 毫秒转秒
                "statistics": stats_info,
                "create_time": aweme_data.get("create_time"),
            }

        except KeyError as e:
            raise ValueError(f"数据解析错误: 缺少字段 {e}")


class KuaishouVideoAPI:
    """快手短视频 API"""

    def __init__(self, proxy_addr: Optional[str] = None, cookie_header: Optional[str] = None):
        self.proxy_addr = proxy_addr
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": "https://www.kuaishou.com/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Upgrade-Insecure-Requests": "1",
        }
        if cookie_header:
            self.headers["Cookie"] = cookie_header

    async def get_video_info(self, url: str) -> Dict[str, Any]:
        """获取短视频信息"""
        try:
            # 1. 请求页面 HTML
            async with httpx.AsyncClient(
                proxy=self.proxy_addr,
                headers=self.headers,
                timeout=30,
                follow_redirects=True
            ) as client:
                response = await client.get(url)

                if response.status_code != 200:
                    raise ValueError(f"HTTP 错误: {response.status_code}")

                html = response.text

            logger.info(f"Kuaishou: fetched page, length = {len(html)}")

            # 2. 提取 __INITIAL_STATE__ 数据
            # 快手使用多种可能的格式
            patterns = [
                r'<script>\s*window\.__INITIAL_STATE__\s*=\s*(\{.*?\});',
                r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\});',
                r'__INITIAL_STATE__\s*=\s*(\{.*?\});',
            ]

            data = None
            for pattern in patterns:
                match = re.search(pattern, html, re.DOTALL)
                if match:
                    json_str = match.group(1)
                    try:
                        data = json.loads(json_str)
                        logger.debug("Kuaishou: found __INITIAL_STATE__ data")
                        break
                    except json.JSONDecodeError:
                        continue

            if data:
                # 3. 提取视频信息
                return self._parse_video_data(data)

            logger.info("Kuaishou: __INITIAL_STATE__ missing, falling back to Playwright extraction")
            return await self._extract_video_with_playwright(url)

        except httpx.HTTPError as e:
            raise ValueError(f"网络请求失败: {e}")
        except Exception as e:
            logger.error(f"Kuaishou API error: {e}")
            raise

    @staticmethod
    def _extract_video_id_from_url(url: str) -> str:
        match = re.search(r"/short-video/([^/?]+)", url)
        return match.group(1) if match else ""

    async def _extract_video_with_playwright(self, url: str) -> Dict[str, Any]:
        """在快手新页面结构下，使用浏览器执行后的 video.src 作为兜底提取。"""
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise ValueError(f"Playwright 未安装，无法兜底提取快手视频: {exc}") from exc

        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            )
            try:
                context = await browser.new_context(
                    user_agent=self.headers["User-Agent"],
                    extra_http_headers={
                        "Accept": self.headers["Accept"],
                        "Accept-Language": self.headers["Accept-Language"],
                        "Referer": self.headers["Referer"],
                    },
                )
                page = await context.new_page()
                media_urls: list[str] = []

                def on_response(response) -> None:
                    response_url = response.url
                    if ".mp4" in response_url or "clientCacheKey=" in response_url:
                        media_urls.append(response_url)

                page.on("response", on_response)
                await page.goto(url, wait_until="commit", timeout=60000)

                video_src = ""
                poster = ""
                for wait_ms in (6000, 10000, 14000):
                    await page.wait_for_timeout(wait_ms)
                    if await page.query_selector("video"):
                        video_src = await page.eval_on_selector("video", "el => el.currentSrc || el.src || ''")
                        poster = await page.eval_on_selector("video", "el => el.poster || ''")
                        if video_src:
                            break
                    if media_urls:
                        break

                if not video_src and media_urls:
                    video_src = media_urls[-1]

                if not video_src:
                    raise ValueError("浏览器兜底未获取到 video.src")

                final_url = page.url
                title = (await page.title()).replace("-快手", "").strip()
                return {
                    "title": title,
                    "video_url": video_src,
                    "video_urls": [video_src],
                    "cover": poster,
                    "author": {
                        "uid": "",
                        "unique_id": "",
                        "nickname": "",
                        "avatar": "",
                    },
                    "video_id": self._extract_video_id_from_url(final_url),
                    "duration": 0,
                    "statistics": {},
                }
            finally:
                await browser.close()

    def _parse_video_data(self, data: Dict) -> Dict[str, Any]:
        """解析视频数据"""
        try:
            # 快手数据结构较深，需要逐层提取
            # 尝试多种可能的数据路径
            video_data = None

            # 路径1: photo -> photoInfo
            if "photo" in data:
                photo = data["photo"]
                if "photoInfo" in photo:
                    photo_info = photo["photoInfo"]
                    if isinstance(photo_info, dict) and photo_info:
                        # 获取第一个视频
                        for key, value in photo_info.items():
                            if isinstance(value, dict) and "playUrl" in value:
                                video_data = value
                                break

            # 路径2: 直接在 photo 下
            if not video_data and "photo" in data:
                photo = data["photo"]
                if isinstance(photo, dict):
                    for key, value in photo.items():
                        if isinstance(value, dict) and "playUrl" in value:
                            video_data = value
                            break

            if not video_data:
                raise ValueError("无法找到视频数据")

            # 获取视频 URL
            play_url = video_data.get("playUrl", "")
            if not play_url:
                # 尝试其他可能的字段
                play_url = video_data.get("photoUrl", "")

            # 获取备用视频 URL
            backup_urls = []
            if "photoUrlList" in video_data:
                for url_info in video_data["photoUrlList"]:
                    if isinstance(url_info, dict):
                        backup_urls.append(url_info.get("url", ""))

            # 获取封面
            cover = video_data.get("coverUrl", "")
            if not cover:
                cover = video_data.get("photoUrl", "")

            # 获取作者信息
            user_info = {}
            if "user" in video_data:
                user = video_data["user"]
                user_info = {
                    "uid": user.get("userId"),
                    "unique_id": user.get("eid"),
                    "nickname": user.get("userName"),
                    "avatar": user.get("headUrl"),
                }

            # 获取统计数据
            stats_info = {}
            if "likeCount" in video_data:
                stats_info["like_count"] = video_data.get("likeCount", 0)
            if "viewCount" in video_data:
                stats_info["view_count"] = video_data.get("viewCount", 0)
            if "commentCount" in video_data:
                stats_info["comment_count"] = video_data.get("commentCount", 0)

            return {
                "title": video_data.get("caption", ""),
                "video_url": play_url,
                "video_urls": [play_url] + backup_urls if play_url else backup_urls,
                "cover": cover,
                "author": user_info,
                "video_id": video_data.get("photoId", ""),
                "duration": video_data.get("duration", 0) / 1000 if video_data.get("duration") else 0,
                "statistics": stats_info,
            }

        except (KeyError, TypeError) as e:
            raise ValueError(f"数据解析错误: {e}")


async def test_douyin_api(url: str) -> None:
    """测试抖音 API"""
    api = DouyinVideoAPI()
    try:
        info = await api.get_video_info(url)
        print(f"标题: {info['title']}")
        print(f"作者: {info['author']['nickname']}")
        print(f"时长: {info['duration']}秒")
        print(f"视频链接: {info['video_url'][:50]}...")
        print(f"统计: 点赞 {info['statistics']['digg_count']}, 评论 {info['statistics']['comment_count']}")
    except Exception as e:
        print(f"错误: {e}")


async def test_kuaishou_api(url: str) -> None:
    """测试快手 API"""
    api = KuaishouVideoAPI()
    try:
        info = await api.get_video_info(url)
        print(f"标题: {info['title']}")
        print(f"作者: {info['author']['nickname']}")
        print(f"时长: {info['duration']}秒")
        print(f"视频链接: {info['video_url'][:50]}...")
    except Exception as e:
        print(f"错误: {e}")


if __name__ == "__main__":
    # 测试代码
    import sys

    async def main():
        if len(sys.argv) < 2:
            print("Usage: python short_video_api.py <url>")
            return

        url = sys.argv[1]

        if "douyin.com" in url:
            await test_douyin_api(url)
        elif "kuaishou.com" in url:
            await test_kuaishou_api(url)
        else:
            print("不支持的 URL")

    asyncio.run(main())

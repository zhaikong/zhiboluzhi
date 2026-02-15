"""
短视频专用 API 下载模块
支持抖音、快手短视频下载
"""

import re
import json
import httpx
import asyncio
from typing import Dict, Optional, Any, Tuple
from ...utils.logger import logger


class DouyinVideoAPI:
    """抖音短视频 API"""

    API_URL = "https://www.douyin.com/aweme/v1/web/aweme/detail/"
    WEB_URL = "https://www.douyin.com/video/"

    def __init__(self, proxy_addr: Optional[str] = None):
        self.proxy_addr = proxy_addr
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.douyin.com/",
            "Accept": "application/json",
        }

    async def get_video_info(self, url: str) -> Dict[str, Any]:
        """获取短视频信息"""
        try:
            # 1. 解析 aweme_id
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
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                response = await client.get(url, headers=self.headers)
                final_url = str(response.url)
                logger.debug(f"Short URL resolved: {url} -> {final_url}")
                return final_url
        except Exception as e:
            logger.warning(f"Failed to resolve short URL {url}: {e}")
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

    def __init__(self, proxy_addr: Optional[str] = None):
        self.proxy_addr = proxy_addr
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.kuaishou.com/",
        }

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

            if not data:
                raise ValueError("无法找到 __INITIAL_STATE__ 数据")

            # 3. 提取视频信息
            return self._parse_video_data(data)

        except httpx.HTTPError as e:
            raise ValueError(f"网络请求失败: {e}")
        except Exception as e:
            logger.error(f"Kuaishou API error: {e}")
            raise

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

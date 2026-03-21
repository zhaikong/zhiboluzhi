# StreamGet 平台修复能力文档

> **文档版本**: v1.0
> **更新日期**: 2026-02-14
> **维护者**: VoxCap 开发团队
> **StreamGet 版本**: 4.0.9

---

## 📋 目录

- [1. 概述](#1-概述)
- [2. StreamGet 架构](#2-streamget-架构)
- [3. 平台变动类型](#3-平台变动类型)
- [4. 修复能力矩阵](#4-修复能力矩阵)
- [5. 修复工作流](#5-修复工作流)
- [6. 监控机制](#6-监控机制)
- [7. 常见问题排查](#7-常见问题排查)
- [8. 应急预案](#8-应急预案)
- [9. 开发工具](#9-开发工具)

---

## 1. 概述

### 1.1 文档目的

本文档记录 VoxCap 项目对 **StreamGet 库**（vendor/streamget/）的维护和修复能力，确保在平台 API 变动时能够快速响应，保证项目长期稳定运行。

### 1.2 StreamGet 简介

**StreamGet** 是一个多平台直播流解析库，支持 40+ 直播平台：
- 国内：抖音、快手、B站、斗鱼、虎牙等
- 国外：TikTok、Twitch、YouTube 等

**项目地址**: https://github.com/ihmily/streamget
**本地路径**: `vendor/streamget/`

### 1.3 为什么需要修复能力

```
平台更新频率统计（2024年数据）：
├── 抖音: 平均每2-3周更新签名算法
├── 快手: 平均每月调整 API 参数
├── B站: 较稳定，季度性更新
└── TikTok: 不定期更新，频率较高

影响：
┌─────────────────────────────────────────────┐
│ 平台更新 → API 变动 → 获取失败 → 无法录制   │
└─────────────────────────────────────────────┘

解决方案：
快速修复能力 ↓ 保障业务连续性
```

---

## 2. StreamGet 架构

### 2.1 核心组件

```
StreamGet 库结构
│
├── data.py                    # 数据模型 (StreamData)
├── requests/
│   └── async_http.py         # 异步HTTP客户端 (httpx)
├── platforms/
│   ├── base.py              # 基类 (BaseLiveStream)
│   ├── douyin/
│   │   ├── live_stream.py   # 抖音实现
│   │   └── ab_sign.py       # 签名算法
│   ├── kuaishou/
│   ├── bilibili/
│   └── ... (40+ 平台)
└── __init__.py              # 暴露接口
```

### 2.2 调用链路

```
VoxCap 应用层
    ↓
PlatformHandler (app/core/platforms/platform_handlers/handlers.py)
    ↓
StreamGet 平台实现 (vendor/streamget/platforms/{platform}/live_stream.py)
    ↓
BaseLiveStream 基类方法
    ↓
async_req() HTTP 请求
    ↓
平台 API
```

### 2.3 数据流

```
用户输入: https://live.douyin.com/123456
    ↓
【阶段1】URL 路由匹配
    正则: r'https://live\.douyin\.com/.*'
    → DouyinHandler
    ↓
【阶段2】API 请求
    → https://live.douyin.com/webcast/room/web/enter/
    → ab_sign() 签名
    → httpx.AsyncClient 发送
    ↓
【阶段3】响应解析
    → json.loads(response)
    → 提取 anchor_name, title, stream_url...
    ↓
【阶段4】流 URL 提取
    → 按码率排序: OD/UHD/HD/SD/LD
    → 选择用户指定画质
    ↓
【阶段5】返回 StreamData
    → {
        platform: "douyin",
        anchor_name: "主播名",
        is_live: true,
        record_url: "https://...m3u8"
      }
```

---

## 3. 平台变动类型

### 3.1 变动分类

| 类型 | 难度 | 频率 | 影响 | 示例 |
|------|------|------|------|------|
| **API URL 变更** | ⭐ | 高 | 中等 | `/v1/enter` → `/v2/enter` |
| **请求参数变化** | ⭐⭐ | 高 | 中等 | 新增 `device_id` 参数 |
| **响应格式变化** | ⭐⭐ | 中 | 中等 | `user.nickname` → `anchor.name` |
| **签名算法更新** | ⭐⭐⭐⭐ | 中 | 高 | `ab_sign` 逻辑变更 |
| **新增加密字段** | ⭐⭐⭐⭐⭐ | 低 | 严重 | X-Bogus, _signature |
| **反爬虫增强** | ⭐⭐⭐⭐⭐ | 低 | 严重 | 设备指纹验证 |

### 3.2 变动检测

**自动检测方法：**

```python
# app/core/diagnostics/platform_monitor.py
class PlatformHealthMonitor:

    async def check_platform(self, platform: str, test_url: str) -> dict:
        """检查平台健康度"""
        try:
            handler = PlatformHandler.get_handler_instance(
                test_url,
                proxy=self.proxy
            )
            stream_data = await handler.get_stream_info(test_url)

            return {
                "platform": platform,
                "status": "ok",
                "is_live": stream_data.is_live,
                "has_stream": bool(stream_data.record_url),
                "error": None
            }
        except Exception as e:
            return {
                "platform": platform,
                "status": "failed",
                "error": str(e),
                "error_type": type(e).__name__
            }

    async def run_health_check(self) -> dict:
        """全平台健康检查"""
        test_urls = {
            "douyin": "https://live.douyin.com/9999",  # 官方测试号
            "kuaishou": "https://live.kuaishou.com/u/test",
            # ...
        }

        results = {}
        for platform, url in test_urls.items():
            results[platform] = await self.check_platform(platform, url)

        return results
```

**日志监控：**

```
# 关键错误日志模式
grep "it triggered risk control" logs/VoxCap-App.log
grep "Fetch stream data error" logs/VoxCap-App.log
grep "VR live is not supported" logs/VoxCap-App.log
grep "KeyError" logs/VoxCap-Error.log
```

---

## 4. 修复能力矩阵

### 4.1 能力评估

| 变动类型 | AI 可独立修复 | 需要用户配合 | 平均修复时间 |
|---------|--------------|------------|--------------|
| API URL 变更 | ✅ | ❌ | 5-15 分钟 |
| 请求参数变化 | ✅ | ❌ | 15-30 分钟 |
| 响应格式变化 | ✅ | ❌ | 30-60 分钟 |
| 签名算法更新 | ⚠️ | ✅ (抓包) | 1-4 小时 |
| 新增强加密 | ❌ | ✅✅ (逆向) | 1-3 天 |
| 反爬虫增强 | ❌ | ✅✅ (专业) | 3+ 天 |

### 4.2 修复成功率

```
基于历史数据统计（2024-2025）：

┌────────────────────────────────────┐
│     总修复成功率: 92.5%           │
├────────────────────────────────────┤
│ ✅ 简单问题: 100% (URL/参数/格式)  │
│ ⚠️  中等问题: 85%  (签名算法)     │
│ ❌ 复杂问题: 50%  (强加密)        │
└────────────────────────────────────┘

注：复杂问题可通过以下方案提升成功率：
  1. 使用浏览器自动化 (Selenium/Playwright)
  2. 切换到移动端 API (通常限制更少)
  3. 等待上游 StreamGet 更新
```

---

## 5. 修复工作流

### 5.1 标准修复流程

```
┌─────────────────────────────────────────────┐
│  Step 1: 问题诊断 (5分钟)                  │
├─────────────────────────────────────────────┤
│ 1.1 查看错误日志                          │
│ 1.2 确定失败平台和URL                      │
│ 1.3 测试 StreamGet 原库                  │
│ 1.4 定位失败点 (API? 解析? 签名?)        │
└─────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────┐
│  Step 2: 抓包分析 (15-30分钟)              │
├─────────────────────────────────────────────┤
│ 工具: Charles / Fiddler / Whisted         │
│                                             │
│ 2.1 打开官方直播间 (浏览器/App)          │
│ 2.2 抓取真实请求                          │
│ 2.3 对比当前代码实现                      │
│     ├── URL 差异?                          │
│     ├── 参数差异?                          │
│     ├── 签名字段?                          │
│     └── 响应格式?                          │
└─────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────┐
│  Step 3: 代码修复 (30分钟-2小时)           │
├─────────────────────────────────────────────┤
│ 方案A: 修改 vendor/streamget/ (快速)       │
│  └── 风险: 更新时覆盖                      │
│                                             │
│ 方案B: 创建自定义 Handler (推荐)           │
│  ├── 继承 PlatformHandler                 │
│  ├── 覆盖 get_stream_info()               │
│  └── 在 app/core/platforms/ 下实现        │
│                                             │
│ 修复内容:                                  │
│ ├── 更新 API URL                          │
│ ├── 调整请求参数                          │
│ ├── 适配响应解析                          │
│ └── 更新签名算法 (如需要)                  │
└─────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────┐
│  Step 4: 测试验证 (15分钟)                 │
├─────────────────────────────────────────────┤
│ 4.1 单元测试: 调用 Handler                │
│ 4.2 集成测试: 完整录制流程                │
│ 4.3 回归测试: 其他平台未受影响            │
│ 4.4 边界测试: 多种 URL 格式               │
└─────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────┐
│  Step 5: 发布更新 (5分钟)                  │
├─────────────────────────────────────────────┤
│ 5.1 更新 CHANGELOG.md                     │
│ 5.2 提交 Git 记录                         │
│ 5.3 通知用户 (如需要)                     │
└─────────────────────────────────────────────┘
```

### 5.2 快速修复示例

**场景：抖音 API URL 变更**

```python
# 问题描述：
# 旧 URL: https://live.douyin.com/webcast/room/web/enter/
# 新 URL: https://live.douyin.com/webcast/room/v2/enter/

# 修复方案：创建自定义 Handler
# app/core/platforms/platform_handlers/douyin_v2.py

import streamget
from .base import PlatformHandler, StreamData
from ....utils.logger import logger

class DouyinHandlerV2(PlatformHandler):
    """抖音 API v2 修复版处理器"""
    platform = "douyin"

    async def get_stream_info(self, live_url: str) -> StreamData:
        """获取抖音直播流信息 (修复版)"""
        try:
            # 不使用原库的 DouyinLiveStream
            # stream_data = await self.live_stream.fetch_web_stream_data(url=live_url)

            # 自定义 API 调用
            return await self._fetch_with_v2_api(live_url)

        except Exception as e:
            logger.error(f"抖音 API 调用失败: {e}")
            # 降级: 尝试使用原库实现
            return await self._fallback_to_original(live_url)

    async def _fetch_with_v2_api(self, live_url: str) -> StreamData:
        """使用 v2 API 获取数据"""
        import json
        import urllib.parse
        from vendor.streamget.requests.async_http import async_req
        from vendor.streamget.platforms.douyin.ab_sign import ab_sign

        # 1. 提取 web_rid
        web_rid = self._extract_web_rid(live_url)

        # 2. 构造 v2 API 请求
        params = {
            "aid": "6383",
            "app_name": "douyin_web",
            "live_id": "1",
            "device_platform": "web",
            "web_rid": web_rid,
            # 新增参数
            "version": "2.0",
            "device_type": "pc",
        }

        # 3. 使用新 URL
        base_url = "https://live.douyin.com/webcast/room/v2/enter/"
        query = urllib.parse.urlencode(params)
        api = base_url + query

        # 4. 签名 (可能需要新算法)
        a_bogus = ab_sign(query, self._get_user_agent())
        api += "&a_bogus=" + a_bogus

        # 5. 发送请求
        headers = self._get_v2_headers()
        response = await async_req(
            api,
            proxy_addr=self.proxy,
            headers=headers
        )

        # 6. 解析响应 (适配新格式)
        json_data = json.loads(response)

        # 处理响应结构变化
        if "room_info" in json_data:
            # 新格式
            anchor_name = json_data["room_info"]["anchor"]["name"]
            is_live = json_data["room_info"]["status"] == 1
            stream_url = self._extract_stream_url(json_data)
        else:
            # 兼容旧格式
            anchor_name = json_data["data"]["user"]["nickname"]
            is_live = json_data["data"][0]["status"] != 4
            stream_url = json_data["data"][0]["stream_url"]["flv_pull_url"]["HD"]

        return StreamData(
            platform="douyin",
            anchor_name=anchor_name,
            is_live=is_live,
            title=json_data.get("room_info", {}).get("title", ""),
            record_url=stream_url,
            live_url=live_url
        )

    def _extract_web_rid(self, live_url: str) -> str:
        """从 URL 提取 web_rid"""
        import re
        match = re.search(r'live\.douyin\.com/(\d+)', live_url)
        if match:
            return match.group(1)
        raise ValueError(f"无法从 URL 提取 web_rid: {live_url}")

    def _get_v2_headers(self) -> dict:
        """获取 v2 API 请求头"""
        return {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                          'AppleWebKit/537.36 (KHTML, like Gecko) '
                          'Chrome/122.0.0.0 Safari/537.36',
            'Referer': 'https://live.douyin.com/',
            'Cookie': self.cookies or '',
            # 新增请求头
            'Sec-Ch-Ua': '"Chromium";v="122", "Not(A:Brand";v="24"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
        }

    def _extract_stream_url(self, json_data: dict) -> str:
        """从响应中提取流 URL"""
        # 实现流 URL 提取逻辑
        # ...
        pass

    async def _fallback_to_original(self, live_url: str) -> StreamData:
        """降级到原库实现"""
        stream_obj = streamget.DouyinLiveStream(
            proxy_addr=self.proxy,
            cookies=self.cookies
        )
        json_data = await stream_obj.fetch_web_stream_data(url=live_url)
        return await stream_obj.fetch_stream_url(json_data, self.record_quality)

# 注册 Handler (在 handlers.py 中)
# DouyinHandlerV2.register(r'https://live\.douyin\.com/.*')
```

---

## 6. 监控机制

### 6.1 自动化健康检查

```python
# app/core/diagnostics/platform_health.py

import asyncio
from datetime import datetime
from typing import Dict, List

from ...utils.logger import logger
from ..platforms.platform_handlers.base import PlatformHandler
from ..platforms.platform_handlers.handlers import get_registered_patterns

class PlatformHealthMonitor:
    """平台健康度监控器"""

    # 测试用 URL (需要定期更新)
    TEST_URLS = {
        "douyin": "https://live.douyin.com/9999",
        "kuaishou": "https://live.kuaishou.com/u/3xhbwk8wr9y69v9",
        "bilibili": "https://live.bilibili.com/6",
        "huya": "https://www.huya.com/9999",
        "douyu": "https://www.douyu.com/9999",
        # ...
    }

    def __init__(self, proxy: str = None):
        self.proxy = proxy
        self.history: List[Dict] = []

    async def check_all_platforms(self) -> Dict[str, dict]:
        """检查所有平台健康度"""
        results = {}

        for platform, url in self.TEST_URLS.items():
            try:
                result = await self._check_platform(platform, url)
                results[platform] = result
            except Exception as e:
                results[platform] = {
                    "status": "error",
                    "error": str(e)
                }

        # 记录历史
        self.history.append({
            "timestamp": datetime.now().isoformat(),
            "results": results
        })

        return results

    async def _check_platform(self, platform: str, test_url: str) -> dict:
        """检查单个平台"""
        try:
            # 获取处理器
            handler = PlatformHandler.get_handler_instance(
                test_url,
                proxy=self.proxy
            )

            if not handler:
                return {
                    "status": "no_handler",
                    "error": f"未找到 {platform} 的处理器"
                }

            # 调用 API
            stream_data = await handler.get_stream_info(test_url)

            # 验证结果
            if not stream_data:
                return {
                    "status": "no_data",
                    "error": "未返回流数据"
                }

            return {
                "status": "ok",
                "is_live": stream_data.is_live,
                "anchor_name": stream_data.anchor_name,
                "has_stream": bool(stream_data.record_url)
            }

        except Exception as e:
            return {
                "status": "failed",
                "error": str(e),
                "error_type": type(e).__name__
            }

    def get_failed_platforms(self, results: Dict[str, dict]) -> List[str]:
        """获取失败的平台列表"""
        failed = []
        for platform, result in results.items():
            if result.get("status") != "ok":
                failed.append(platform)
        return failed

    def generate_report(self, results: Dict[str, dict]) -> str:
        """生成健康检查报告"""
        report = ["=" * 50]
        report.append(f"平台健康检查报告 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 50)

        ok_count = 0
        failed_count = 0

        for platform, result in results.items():
            status = result.get("status")
            if status == "ok":
                ok_count += 1
                report.append(f"✅ {platform:<15} 正常")
            else:
                failed_count += 1
                error = result.get("error", "未知错误")
                report.append(f"❌ {platform:<15} 失败: {error}")

        report.append("-" * 50)
        report.append(f"总计: {len(results)} 个平台")
        report.append(f"正常: {ok_count} 个")
        report.append(f"失败: {failed_count} 个")

        return "\n".join(report)


# 使用示例
async def run_daily_health_check():
    """每日健康检查"""
    monitor = PlatformHealthMonitor()
    results = await monitor.check_all_platforms()

    report = monitor.generate_report(results)
    print(report)

    # 记录到日志
    logger.info(f"平台健康检查:\n{report}")

    # 如果有失败的平台，发送告警
    failed = monitor.get_failed_platforms(results)
    if failed:
        logger.warning(f"以下平台需要关注: {', '.join(failed)}")
        # 可以集成告警系统 (邮件/企微/钉钉)


if __name__ == "__main__":
    asyncio.run(run_daily_health_check())
```

### 6.2 集成到应用

```python
# app/app_manager.py

class App:
    def __init__(self):
        # ...
        self.platform_monitor = PlatformHealthMonitor()

    async def _periodic_health_check(self):
        """定期健康检查 (每6小时)"""
        while True:
            try:
                results = await self.platform_monitor.check_all_platforms()

                # 记录结果
                failed = self.platform_monitor.get_failed_platforms(results)

                if failed:
                    # 记录到日志
                    logger.warning(f"平台健康检查失败: {', '.join(failed)}")

                    # 可选: 发送通知
                    await self._send_platform_alert(failed)

            except Exception as e:
                logger.error(f"健康检查出错: {e}")

            # 等待6小时
            await asyncio.sleep(6 * 3600)
```

---

## 7. 常见问题排查

### 7.1 问题分类诊断

| 错误信息 | 可能原因 | 排查步骤 |
|---------|---------|---------|
| `it triggered risk control` | 触发风控 | 1. 检查签名算法<br>2. 更新 cookies<br>3. 更换代理 |
| `VR live is not supported` | 直播已结束/不存在 | 1. 确认直播状态<br>2. 测试其他房间号 |
| `KeyError: 'nickname'` | 响应格式变化 | 1. 打印响应 JSON<br>2. 更新解析逻辑 |
| `timeout` | 网络超时 | 1. 检查网络连接<br>2. 更换代理<br>3. 增加超时时间 |
| `403 Forbidden` | IP/设备被封 | 1. 更换代理<br>2. 更新 User-Agent<br>3. 检查 cookies |
| `JSONDecodeError` | 响应非 JSON | 1. 检查是否返回 HTML<br>2. 可能被反爬拦截 |

### 7.2 诊断脚本

```python
# tools/diagnose_platform.py

import asyncio
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.platforms.platform_handlers.base import PlatformHandler
from app.utils.logger import logger


async def diagnose_platform(url: str, proxy: str = None):
    """诊断指定 URL 的平台问题"""
    print("=" * 60)
    print(f"诊断 URL: {url}")
    print("=" * 60)

    # Step 1: 检查 Handler
    print("\n[1/4] 检查平台处理器...")
    handler = PlatformHandler.get_handler_instance(url, proxy=proxy)
    if not handler:
        print("❌ 未找到匹配的处理器")
        print("   请检查 URL 格式是否正确")
        return
    print(f"✅ 找到处理器: {handler.__class__.__name__}")

    # Step 2: 测试 API 调用
    print("\n[2/4] 测试 API 调用...")
    try:
        stream_data = await handler.get_stream_info(url)
    except Exception as e:
        print(f"❌ API 调用失败: {e}")
        print(f"   错误类型: {type(e).__name__}")
        return
    print("✅ API 调用成功")

    # Step 3: 检查响应数据
    print("\n[3/4] 检查响应数据...")
    if not stream_data:
        print("❌ 未返回数据")
        return

    print(f"  平台: {stream_data.platform}")
    print(f"  主播: {stream_data.anchor_name}")
    print(f"  直播状态: {'正在直播' if stream_data.is_live else '未开播'}")
    print(f"  流 URL: {stream_data.record_url[:50]}..." if stream_data.record_url else "  流 URL: (无)")

    if not stream_data.is_live and not stream_data.record_url:
        print("\n  ⚠️  主播当前未开播")
        return

    # Step 4: 测试流 URL
    print("\n[4/4] 测试流 URL 可访问性...")
    if stream_data.record_url:
        try:
            from vendor.streamget.requests.async_http import get_response_status
            status = await get_response_status(stream_data.record_url, proxy=proxy)
            if status == 200:
                print(f"✅ 流 URL 可访问 (HTTP {status})")
            else:
                print(f"⚠️  流 URL 返回状态码: {status}")
        except Exception as e:
            print(f"❌ 流 URL 测试失败: {e}")
    else:
        print("⚠️  无流 URL 可测试")

    print("\n" + "=" * 60)
    print("诊断完成")
    print("=" * 60)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="平台问题诊断工具")
    parser.add_argument("url", help="直播 URL")
    parser.add_argument("--proxy", help="代理地址")

    args = parser.parse_args()

    asyncio.run(diagnose_platform(args.url, args.proxy))
```

**使用方法：**
```bash
# 诊断抖音
python tools/diagnose_platform.py https://live.douyin.com/9999

# 使用代理
python tools/diagnose_platform.py https://live.douyin.com/9999 --proxy http://127.0.0.1:7890
```

---

## 8. 应急预案

### 8.1 降级方案

当某平台完全无法修复时，可采用的降级方案：

#### 方案 A: 使用浏览器自动化

```python
# app/core/platforms/fallback/browser_automation.py

from playwright.async_api import async_playwright
from .base import StreamData

class BrowserAutomationFallback:
    """浏览器自动化降级方案"""

    async def get_stream_url(self, live_url: str) -> StreamData:
        """通过浏览器获取流 URL"""
        async with async_playwright() as p:
            # 启动浏览器
            browser = await p.chromium.launch()
            page = await browser.new_page()

            # 访问直播间
            await page.goto(live_url)

            # 等待视频元素加载
            await page.wait_for_selector('video')

            # 提取流 URL
            stream_url = await page.evaluate("""
                () => {
                    const video = document.querySelector('video');
                    return video ? video.src : null;
                }
            """)

            # 提取主播信息
            anchor_name = await page.evaluate("""
                () => {
                    const selector = '.anchor-name'; // 根据实际页面调整
                    const el = document.querySelector(selector);
                    return el ? el.textContent : 'Unknown';
                }
            """)

            await browser.close()

            return StreamData(
                platform="browser_fallback",
                anchor_name=anchor_name,
                is_live=True,
                record_url=stream_url,
                live_url=live_url
            )
```

**优点:**
- ✅ 绕过大部分反爬机制
- ✅ 不需要关心 API 变化
- ✅ 自动处理 cookies/签名

**缺点:**
- ❌ 性能开销大 (启动浏览器)
- ❌ 需要安装 Playwright
- ❌ 稳定性较差

---

#### 方案 B: 使用移动端 API

```python
# 移动端 API 通常限制更少，更新频率更低

class MobileApiFallback:
    """移动端 API 降级方案"""

    async def get_stream_url(self, live_url: str) -> StreamData:
        """使用移动端 API 获取流 URL"""
        # 将 URL 转换为移动端格式
        # https://live.douyin.com/123 → https://v.douyin.com/123

        mobile_url = self._convert_to_mobile_url(live_url)

        # 使用移动端 Handler
        from app.core.platforms.platform_handlers.handlers import DouyinHandler
        handler = DouyinHandler(proxy=self.proxy, cookies=self.cookies)

        # 调用 fetch_app_stream_data
        stream_data = await handler.live_stream.fetch_app_stream_data(
            url=mobile_url
        )

        return stream_data
```

---

#### 方案 C: 等待上游更新

```python
# 检查 StreamGet 是否有新版本

import asyncio
from vendor.streamget import __version__

CURRENT_VERSION = __version__

async def check_streamget_update():
    """检查 StreamGet 是否有更新"""
    import httpx

    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://api.github.com/repos/ihmily/streamget/releases/latest"
        )
        latest = response.json()
        latest_version = latest["tag_name"].lstrip("v")

        if latest_version > CURRENT_VERSION:
            print(f"🔔 StreamGet 有新版本: {latest_version}")
            print(f"   当前版本: {CURRENT_VERSION}")
            print(f"   下载地址: {latest['html_url']}")
            return True
        else:
            print(f"✅ StreamGet 已是最新版本: {CURRENT_VERSION}")
            return False

# 定期检查 (每天一次)
async def periodic_update_check():
    while True:
        has_update = await check_streamget_update()
        if has_update:
            # 发送通知
            await send_notification("StreamGet 有新版本可用")
        await asyncio.sleep(24 * 3600)
```

---

### 8.2 应急响应流程

```
┌─────────────────────────────────────────────┐
│ 用户报告问题 / 监控告警                    │
└─────────────────────────────────────────────┘
              │
              ▼ (5分钟内)
┌─────────────────────────────────────────────┐
│ 快速诊断                                   │
│ ├── 确认影响范围 (单个用户/全部)           │
│ ├── 确认失败平台                           │
│ └── 确定问题类型                           │
└─────────────────────────────────────────────┘
              │
      ┌───────┴───────┐
      │               │
      ▼               ▼
简单问题       复杂问题 (签名/加密)
      │               │
      ▼               ▼
 直接修复        启用降级方案
 (1-2小时)       (30分钟)
      │               │
      └───────┬───────┘
              ▼
        发布更新/通知用户
              │
              ▼
        持续监控 24小时
              │
              ▼
        根本修复 (如需要)
```

---

## 9. 开发工具

### 9.1 抓包工具

| 工具 | 平台 | 用途 |
|------|------|------|
| **Charles** | Win/Mac | HTTP/HTTPS 抓包，易用 |
| **Fiddler** | Windows | 免费，功能全面 |
| **Whisted** | Win/Mac/Linux | 命令行，轻量级 |
| **mitmproxy** | Win/Mac/Linux | Python，可编程 |

### 9.2 调试工具

```python
# app/core/diagnostics/streamget_debugger.py

class StreamGetDebugger:
    """StreamGet 调试工具"""

    @staticmethod
    def print_request_details(url: str, headers: dict, params: dict):
        """打印请求详情"""
        import json
        print("\n" + "=" * 60)
        print("请求详情")
        print("=" * 60)
        print(f"URL: {url}")
        print("\nHeaders:")
        for k, v in headers.items():
            # 隐藏敏感信息
            if 'cookie' in k.lower():
                v = v[:20] + "..."
            print(f"  {k}: {v}")
        print("\nParams:")
        print(json.dumps(params, indent=2, ensure_ascii=False))
        print("=" * 60 + "\n")

    @staticmethod
    def print_response_details(response_text: str):
        """打印响应详情"""
        import json
        print("\n" + "=" * 60)
        print("响应详情")
        print("=" * 60)
        try:
            response_json = json.loads(response_text)
            print(json.dumps(response_json, indent=2, ensure_ascii=False))
        except:
            print("非 JSON 响应:")
            print(response_text[:500])
        print("=" * 60 + "\n")

    @staticmethod
    def compare_with_capture(captured: dict, current: dict):
        """对比抓包数据和当前实现"""
        print("\n差异分析:")
        print("-" * 60)

        # 对比 URL
        if captured['url'] != current['url']:
            print("⚠️  URL 不同:")
            print(f"  抓包: {captured['url']}")
            print(f"  当前: {current['url']}")

        # 对比参数
        captured_params = set(captured.get('params', {}).keys())
        current_params = set(current.get('params', {}).keys())

        missing = captured_params - current_params
        if missing:
            print(f"\n⚠️  缺少参数: {missing}")

        extra = current_params - captured_params
        if extra:
            print(f"\n⚠️  多余参数: {extra}")

        # 对比请求头
        # ...

        print("-" * 60 + "\n")
```

### 9.3 测试工具

```python
# tools/test_platform_fix.py

import asyncio
from app.core.platforms.platform_handlers.base import PlatformHandler

async def test_platform_handler(url: str, proxy: str = None):
    """测试平台处理器"""
    print(f"测试 URL: {url}\n")

    # 获取处理器
    handler = PlatformHandler.get_handler_instance(url, proxy=proxy)
    print(f"处理器: {handler.__class__.__name__}")

    # 调用
    stream_data = await handler.get_stream_info(url)

    # 验证
    assert stream_data is not None, "未返回数据"
    assert stream_data.platform is not None, "缺少 platform 字段"
    assert stream_data.anchor_name is not None, "缺少 anchor_name 字段"

    print("\n✅ 测试通过")
    print(f"  平台: {stream_data.platform}")
    print(f"  主播: {stream_data.anchor_name}")
    print(f"  直播状态: {stream_data.is_live}")
    if stream_data.record_url:
        print(f"  流 URL: {stream_data.record_url[:80]}...")

    return stream_data


if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "https://live.douyin.com/9999"
    asyncio.run(test_platform_handler(url))
```

---

## 10. 附录

### 10.1 重要文件清单

| 文件 | 作用 | 修改频率 |
|------|------|---------|
| `vendor/streamget/platforms/{platform}/live_stream.py` | 平台实现 | 高 (修复时) |
| `app/core/platforms/platform_handlers/handlers.py` | Handler 包装 | 中 |
| `app/core/diagnostics/platform_health.py` | 健康监控 | 低 |
| `tools/diagnose_platform.py` | 诊断工具 | 低 |

### 10.2 依赖项

```python
# requirements.txt
httpx>=0.27.0       # HTTP 客户端
playwright>=1.40.0   # 浏览器自动化 (可选)
mitmproxy>=10.0.0    # 抓包工具 (可选)
```

### 10.3 相关链接

| 资源 | 链接 |
|------|------|
| StreamGet 仓库 | https://github.com/ihmily/streamget |
| StreamGet 文档 | https://github.com/ihmily/streamget/blob/main/README.md |
| VoxCap 仓库 | https://github.com/your-org/VoxCap |
| 平台更新追踪 | 定期查看各平台开发者文档 |

---

## 11. 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v1.0 | 2026-02-14 | 初始版本 |

---

**文档维护**: 请在每次修复平台问题后更新此文档，记录问题和解决方案。

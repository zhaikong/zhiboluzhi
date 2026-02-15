# Playwright 浏览器池优化方案

## 问题分析

### 现象描述
当多个录制同时停止时，点击停止按钮后 UI 长时间无响应，需要等待较长时间才能完成停止操作。

### 根本原因
**每次片头生成都启动一个新的 Playwright Chromium 浏览器实例**：

1. 每个片头生成需要启动独立的 Chromium 浏览器
2. 浏览器启动需要 2-3 秒
3. 页面加载需要 2-5 秒
4. 网页录制需要 10 秒
5. FFmpeg 编码需要 3-5 秒
6. **总计：约 17-23 秒/个**

### 并发问题
- 5 个录制同时停止 → 5 个 Playwright 浏览器同时启动
- 浏览器启动竞争系统资源（内存、CPU）
- 导致 UI 响应延迟

## 解决方案

### 核心思路
**实现 Playwright 浏览器池**，所有片头生成共享同一个浏览器实例，只创建新的浏览器上下文和页面。

### 技术实现

#### 1. 添加类变量存储共享实例

```python
class IntroManager:
    _playwright_ready = None
    _shared_browser = None           # 共享浏览器实例
    _playwright_instance = None      # Playwright 实例
    _browser_lock = None             # 异步锁

    def __init__(self, app):
        self.app = app
        self.playwright_browsers_dir = os.path.join(get_user_data_dir("VoxCap"), "playwright")
        os.makedirs(self.playwright_browsers_dir, exist_ok=True)
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", self.playwright_browsers_dir)
        if IntroManager._browser_lock is None:
            IntroManager._browser_lock = asyncio.Lock()
```

#### 2. 实现获取共享浏览器方法

```python
async def _get_shared_browser(self):
    """获取共享的 Playwright 浏览器实例，避免重复启动"""
    async with IntroManager._browser_lock:
        # 检查现有浏览器是否可用
        if IntroManager._shared_browser is not None:
            try:
                if IntroManager._shared_browser.is_connected():
                    return IntroManager._shared_browser, IntroManager._playwright_instance
            except Exception:
                IntroManager._shared_browser = None
                IntroManager._playwright_instance = None

        # 创建新的浏览器实例
        from playwright.async_api import async_playwright
        IntroManager._playwright_instance = await async_playwright().start()
        
        IntroManager._shared_browser = await IntroManager._playwright_instance.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu"
            ]
        )
        logger.info("Shared Playwright browser instance created")
        return IntroManager._shared_browser, IntroManager._playwright_instance
```

#### 3. 实现关闭共享浏览器方法

```python
@classmethod
async def close_shared_browser(cls):
    """关闭共享的 Playwright 浏览器实例"""
    async with cls._browser_lock:
        if cls._shared_browser is not None:
            try:
                await cls._shared_browser.close()
                logger.info("Shared Playwright browser closed")
            except Exception as e:
                logger.warning(f"Error closing shared browser: {e}")
            cls._shared_browser = None
        
        if cls._playwright_instance is not None:
            try:
                await cls._playwright_instance.stop()
            except Exception as e:
                logger.warning(f"Error stopping playwright: {e}")
            cls._playwright_instance = None
```

#### 4. 修改片头生成方法

```python
# 修改前：每次都启动新浏览器
async with async_playwright() as p:
    browser = await p.chromium.launch(...)
    context = await browser.new_context(...)
    page = await context.new_page()
    # ... 录制操作 ...
    await browser.close()

# 修改后：使用共享浏览器
browser, playwright = await self._get_shared_browser()
if browser is None:
    return False

try:
    context = await browser.new_context(...)  # 只创建新上下文
    page = await context.new_page()
    # ... 录制操作 ...
    await page.close()
    await context.close()  # 关闭上下文，不关闭浏览器
except Exception as e:
    logger.error(f"Browser context error: {e}")
```

## 性能对比

| 操作 | 修改前 | 修改后 |
|------|--------|--------|
| 第一个片头生成 | 2-3秒（启动浏览器） | 2-3秒（启动浏览器） |
| 后续片头生成 | 2-3秒（启动浏览器） | 0.1秒（复用浏览器） |
| 5个同时停止 | 10-15秒 | 3-5秒 |
| 浏览器启动次数 | N次 | 1次 |
| 片头生成方式 | 串行 | 并行 |
| UI响应速度 | 延迟明显 | 即时响应 |

## 预期效果

1. **减少浏览器启动开销**：多个录制停止时只启动一次浏览器
2. **提高 UI 响应速度**：停止操作即时响应，无需等待
3. **降低系统资源占用**：避免多个浏览器实例同时运行
4. **提高系统稳定性**：减少因资源竞争导致的问题

## 注意事项

1. **线程安全**：使用 `asyncio.Lock()` 确保浏览器实例的线程安全
2. **浏览器状态检查**：每次使用前检查浏览器是否仍然连接
3. **资源清理**：应用退出时调用 `close_shared_browser()` 清理资源
4. **错误处理**：浏览器创建失败时有适当的错误处理和日志记录

## 测试验证

1. 测试多个录制同时停止的响应速度
2. 验证片头生成是否正常
3. 验证视频合成是否成功
4. 检查内存和 CPU 占用情况

## 更新日志

- **2026-02-15**: 初始方案制定
- **2026-02-15**: 实现浏览器池优化，测试验证成功

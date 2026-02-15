# 录制合成稳定性和长时间录制问题分析文档

**文档版本**: 1.0
**创建日期**: 2026-02-11
**分析范围**: 视频合成逻辑、长时间录制机制、性能与稳定性问题

---

## 1. 概述

本文档分析了 VoxCap 直播录制系统中的视频合成/合并逻辑和长时间录制机制，识别潜在的性能和稳定性问题，并提出优化建议。

### 1.1 关键组件

| 组件 | 文件 | 功能描述 |
|--------|------|----------|
| 片头管理器 | `app/core/media/intro_manager.py` | 生成时间认证视频，处理片头合成 |
| 录制管理器 | `app/core/recording/record_manager.py` | 管理录制任务生命周期 |
| 流录制器 | `app/core/recording/stream_manager.py` | 核心录制逻辑，89KB |
| FFmpeg 构建器 | `app/core/media/ffmpeg_builders/` | FFmpeg 命令构建 |

---

## 2. 视频合成/合并逻辑分析

### 2.1 片头生成机制

#### 2.1.1 技术栈
- **Playwright**: 用于录制北京时间网页 (`bjtime.org.cn`)
- **FFmpeg**: 用于视频转码和合成

#### 2.1.2 片头生成流程

```mermaid
graph TD
    A[探测主视频参数] --> B{输出格式?}
    B -->|TS| C[生成片头TS]
    B -->|MP4| D[生成片头MP4]
    C --> E[使用concat合并]
    D --> F[TS中转方案]
    E --> G[输出最终视频]
    F --> G
```

**关键代码位置**: `app/core/recording/stream_manager.py:579-810`

#### 2.1.3 参数匹配策略

片头生成时会严格匹配主视频的以下参数：

| 参数 | 来源 | 说明 |
|------|------|------|
| width/height | `ffprobe` 探测 | 支持竖屏/横屏自适应 |
| pix_fmt | 视频流参数 | 像素格式 (yuv420p) |
| frame_rate | 视频流参数 | 通过 `fps=` 滤镜统一 |
| sample_rate | 音频流参数 | 采样率 (44100/48000) |
| channel_layout | 音频流参数 | 声道布局 (stereo/mono) |

**代码位置**: `app/core/recording/stream_manager.py:601-656`

### 2.2 合并策略

#### 2.2.1 TS 格式直接合并（推荐）

**优势**:
- 零重新编码 (`-c copy`)
- 处理速度快
- 质量无损失

**命令示例**:
```bash
ffmpeg -f concat -safe 0 -i concat_list.txt -c copy output.ts
```

**代码位置**: `app/core/recording/stream_manager.py:774-794`

#### 2.2.2 MP4 格式 TS 中转方案

当主视频为 MP4 时，采用以下流程：

1. 主视频 MP4 → TS (流复制)
2. 生成片头 TS (参数匹配)
3. 合并两个 TS 文件
4. TS → MP4 (流复制)

**代码位置**: `app/core/recording/stream_manager.py:937-1064`

#### 2.2.3 快手竖屏特殊处理

**问题**: 快手竖屏视频使用 HE-AAC 音频编码，与标准 AAC LC 不兼容。

**解决方案**:
```python
# 检测 HE-AAC 并转换为 AAC LC
if is_kuaishou_portrait and aac_profile == "aac_he":
    # 音频重编码，视频流复制
    ffmpeg -i input.ts -c:v copy -c:a aac -profile:a aac_low output.ts
```

**代码位置**: `app/core/recording/stream_manager.py:694-731`

---

## 3. 长时间录制机制分析

### 3.1 分段录制

#### 3.1.1 配置参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| segment_record | False | 是否启用分段 |
| segment_time | "1800" | 分段时长（秒）|

**代码位置**: `app/core/recording/stream_manager.py:34-35, 54-55`

#### 3.1.2 TS 分段命令

```bash
ffmpeg -i input.m3u8 \
  -map 0:v -map 0:a \
  -c:v copy -c:a copy \
  -f segment \
  -segment_time 1800 \
  -segment_format mpegts \
  -reset_timestamps 1 \
  output_%03d.ts
```

**代码位置**: `app/core/media/ffmpeg_builders/video/ts.py:7-21`

### 3.2 录制稳定性机制

#### 3.2.1 FFmpeg 重连配置

```python
DEFAULT_CONFIG = {
    "rw_timeout": "15000000",           # 15秒超时
    "analyzeduration": "20000000",       # 20秒分析时长
    "probesize": "10000000",            # 10MB探测大小
    "bufsize": "8000k",                 # 8MB缓冲区
    "max_muxing_queue_size": "1024",     # 复用队列
    "reconnect_delay_max": "60",         # 最大重连延迟
    "reconnect_streamed": True,           # 流式重连
    "reconnect_at_eof": True,             # EOF时重连
}
```

**代码位置**: `app/core/media/ffmpeg_builders/base.py:3-17, 63-95`

#### 3.2.2 进程监控

```python
# 录制状态监控循环
while True:
    if should_stop or force_stop:
        # 优雅停止
        process.stdin.write(b"q")
        await process.wait()
    if process.returncode is not None:
        # 进程意外退出
        break
    await asyncio.sleep(1)
```

**代码位置**: `app/core/recording/stream_manager.py:1317-1353`

### 3.3 资源管理

#### 3.3.1 电源管理

```python
# 防止系统休眠
prevent_sleep()
# ... 录制过程 ...
allow_sleep()  # 恢复电源管理
```

**代码位置**: `app/core/recording/stream_manager.py:1296, 1562`

#### 3.3.2 定期资源清理

```python
async def cleanup_resources(self):
    # 每30分钟清理一次
    # 1. 移除已结束的录制器
    # 2. 触发垃圾回收
    gc.collect()
```

**代码位置**: `app/core/recording/record_manager.py:580-611`

---

## 4. 潜在性能和稳定性问题

### 4.1 内存问题

#### 4.1.1 Playwright 浏览器内存泄漏

**问题描述**: Playwright Chromium 在长时间运行后可能占用大量内存。

**影响**:
- 片头生成失败
- 系统内存不足

**建议优化**:
```python
# 每次生成片头后强制清理
async with async_playwright() as p:
    browser = await p.chromium.launch(...)
    # ... 录制逻辑 ...
    await browser.close()
# 添加显式清理
import gc
gc.collect()
```

#### 4.1.2 大文件合并内存占用

**问题描述**: TS → MP4 转换时，FFmpeg 可能需要加载整个文件到内存。

**影响**:
- 长时间录制（>4小时）的视频转换可能 OOM

**建议优化**:
- 使用流式处理 (`-flush_packets 1`)
- 增加分段频率（如1800秒 → 900秒）

### 4.2 磁盘空间问题

#### 4.2.1 临时文件清理不及时

**问题描述**: 合并过程中的临时文件可能因异常未被清理。

**代码位置**: `app/core/recording/stream_manager.py:803-809`

**当前清理策略**:
```python
finally:
    for temp_file in temp_files:
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except Exception:
            pass  # 静默失败
```

**问题**: 异常被静默忽略，无法定位清理失败原因。

**建议优化**:
```python
finally:
    for temp_file in temp_files:
        max_retries = 3
        for attempt in range(max_retries):
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                    break
            except PermissionError:
                if attempt < max_retries - 1:
                    await asyncio.sleep(1)
                else:
                    logger.error(f"Failed to cleanup {temp_file}: Permission denied")
```

#### 4.2.2 分段录制磁盘空间

**问题描述**: 未转换的分段 TS 文件占用双倍空间（原始 + 转换后）。

**建议优化**:
- 添加 `delete_original` 配置项用于分段录制
- 或实现流式边录边转（复杂度高）

### 4.3 网络稳定性问题

#### 4.3.1 FFmpeg 连接超时

**配置分析**:
```python
# 默认配置
"rw_timeout": "15000000"  # 15秒

# 海外配置
"rw_timeout": "50000000"  # 50秒
```

**代码位置**: `app/core/media/ffmpeg_builders/base.py:4-17`

**问题**: 网络波动时，15秒超时可能过短。

**建议优化**:
- 根据实际网络环境动态调整
- 添加重试计数器

#### 4.3.2 直播流中断恢复

**当前机制**: FFmpeg 自动重连 (`-reconnect_streamed`)

**问题**: 重连后可能产生时间戳跳跃。

**建议优化**:
- 使用 `-fflags +discardcorrupt+igndts` 丢弃损坏数据
- 合并时检测并修复时间戳不连续

### 4.4 合成稳定性问题

#### 4.4.1 参数不匹配

**场景**:
- 片头帧率与主视频不一致
- 音频采样率不匹配
- HE-AAC 与 AAC LC 混用

**当前缓解措施**:
- `ffprobe` 探测原始参数
- 快手竖屏特殊处理（HE-AAC 转换）

**代码位置**: `app/core/recording/stream_manager.py:601-731`

#### 4.4.2 concat demuxer 限制

**限制**: 使用 `-f concat` 时，所有输入必须具有相同的:
- 编解码器
- 时间基准
- 分辨率

**当前处理**: 通过参数匹配确保一致性

**潜在问题**: 仍可能遇到编码参数不兼容。

**建议优化**:
- 添加 concat 前参数验证
- 失败时自动回退到 filter_complex 方案

### 4.5 并发问题

#### 4.5.1 active_recorders 竞态条件

**问题场景**:
```python
# 检查是否存在
if rec_id in self.active_recorders:
    # 此时可能被其他线程修改
    old_recorder = self.active_recorders[rec_id]
```

**代码位置**: `app/core/recording/stream_manager.py:281-286`

**建议优化**: 使用锁保护
```python
async with self.recorders_lock:
    if rec_id in self.active_recorders:
        old_recorder = self.active_recorders[rec_id]
        # ... 停止逻辑 ...
```

#### 4.5.2 平台并发限制

**当前实现**:
```python
max_concurrent = int(user_config.get("platform_max_concurrent_requests", 3))
self.platform_semaphores = defaultdict(lambda: asyncio.Semaphore(max_concurrent))
```

**代码位置**: `app/core/recording/record_manager.py:39-40`

**分析**: 使用信号量限制并发，设计合理。

---

## 5. 建议优化方向

### 5.1 高优先级

| 优化项 | 问题 | 建议 | 预期收益 |
|--------|------|------|----------|
| Playwright 内存泄漏 | 长时间运行后 OOM | 定期重启浏览器进程 | 稳定性 +20% |
| 临时文件清理 | 清理失败静默忽略 | 添加重试和详细日志 | 可维护性提升 |
| 网络超时配置 | 15秒可能过短 | 动态调整或配置化 | 网络容错性 +15% |

### 5.2 中优先级

| 优化项 | 建议 | 实现复杂度 |
|--------|------|------------|
| 分段自动转 MP4 | 录制完成后立即转换，节省空间 | 中 |
| 合并参数验证 | concat 前验证编码兼容性 | 低 |
| 并发锁保护 | active_recorders 访问加锁 | 低 |

### 5.3 低优先级

| 优化项 | 建议 |
|--------|------|
| 流式边录边转 | 实现 HLS 实时转 MP4（复杂） |
| 分布式录制 | 多节点协同录制（架构变更） |

---

## 6. 验证清单

### 6.1 功能验证

- [ ] 片头生成成功（横屏/竖屏）
- [ ] TS 格式直接合并
- [ ] MP4 格式 TS 中转合并
- [ ] 快手竖屏 HE-AAC 转换
- [ ] 分段录制完整转换

### 6.2 稳定性验证

- [ ] 4小时连续录制不崩溃
- [ ] 网络中断后自动恢复
- [ ] 临时文件正确清理
- [ ] 并发录制无竞态条件

### 6.3 性能验证

- [ ] 内存占用 < 2GB（单录制）
- [ ] CPU 占用 < 50%（单核心）
- [ ] 磁盘空间清理及时

---

## 7. 附录

### 7.1 关键配置项

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| segment_record | False | 启用分段录制 |
| segment_time | "1800" | 分段时长（秒）|
| time_proof_enabled | False | 启用时间证明 |
| convert_to_mp4 | False | 自动转 MP4 |
| delete_original | False | 删除原始文件 |
| platform_max_concurrent_requests | 3 | 平台并发限制 |

### 7.2 错误处理流程

```mermaid
graph TD
    A[录制失败] --> B{returncode}
    B -->|0/255| C[正常结束]
    B -->|其他| D[记录错误详情]
    D --> E{错误类型}
    E -->|FFmpeg未安装| F[提示安装FFmpeg]
    E -->|网络问题| G[建议检查代理]
    E -->|磁盘不足| H[禁用录制功能]
    E -->|未知| I[记录详细日志]
```

### 7.3 参考资料

- [FFmpeg concat demuxer 文档](https://ffmpeg.org/ffmpeg-formats.html#concat)
- [Playwright 最佳实践](https://playwright.dev/python/docs/browsers)
- [AAC 编码规范](https://en.wikipedia.org/wiki/Advanced_Audio_Coding)

---

**文档维护**: 本文档应随代码变更同步更新。
**反馈**: 发现问题请提交 Issue 至项目仓库。

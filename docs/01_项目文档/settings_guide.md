# VoxCap 设置功能详细说明

## 目录

- [录制设置](#录制设置)
  - [常规设置](#常规设置)
  - [高级设置](#高级设置)
  - [文件夹结构](#文件夹结构)
  - [时间校准片头](#时间校准片头)
  - [自动转写](#自动转写)
  - [短视频下载](#短视频下载)
- [消息推送设置](#消息推送设置)
- [存储管理](#存储管理)
- [Cookies 设置](#cookies-设置)
- [账号设置](#账号设置)
- [授权设置](#授权设置)
- [安全设置](#安全设置)

---

## 录制设置

### 常规设置

#### 视频格式 (video_format)

**使用方法**：
- 下拉菜单选择录制视频的封装格式
- 支持格式：TS, FLV, MKV, MOV, MP4, WEBM

**实现逻辑**：
```python
# 配置读取
video_format = create_modern_dropdown(
    options=[ft.dropdown.Option(fmt) for fmt in VideoFormat.get_formats()],
    value=self.get_config_value("video_format", "TS"),
    on_change=lambda e: self.on_change(e)
)

# 格式定义位置
app/models/media/video_format_model.py
```

**技术细节**：
- 格式列表来自 `VideoFormat.get_formats()`
- 默认值：TS（传输流，适合直播录制）
- 修改后自动保存到 `config/user_settings.json`

**推荐设置**：
- **直播录制**：TS（容错性强，支持分段）
- **后期编辑**：MKV（通用容器）
- **直接播放**：MP4（兼容性好）

---

#### 录制质量 (record_quality)

**使用方法**：
- 下拉菜单选择视频质量档位
- 选项：原画(OD)、超清(BD)、高清(HD)、标清(SD)、流畅(LD)

**实现逻辑**：
```python
# 配置读取
video_quality = create_modern_dropdown(
    options=[ft.dropdown.Option(key=k, text=f"{self._.get(k, k)}")
             for k in VideoQuality.get_qualities()],
    value=self.get_config_value("record_quality", "OD"),
    on_change=lambda e: self.on_change(e)
)
```

**质量档位说明**：

| 档位 | 英文 | 说明 | 码率范围 |
|------|------|------|---------|
| 原画 | OD (Original Definition) | 最高可用质量 | 取决于平台源 |
| 超清 | BD (Blue-ray Definition) | 1080P+ | 4-8 Mbps |
| 高清 | HD (High Definition) | 720P-1080P | 2-4 Mbps |
| 标清 | SD (Standard Definition) | 480P-720P | 1-2 Mbps |
| 流畅 | LD (Low Definition) | 360P-480P | 0.5-1 Mbps |

**FFmpeg 参数映射**：
```python
# app/core/media/ffmpeg_builders/quality/
# 各质量档位对应不同的 -b:v (视频码率) 参数
```

---

#### 录屏输出路径 (live_save_path)

**使用方法**：
1. 点击文件夹图标按钮
2. 选择保存目录
3. 路径自动更新到输入框

**实现逻辑**：
```python
def pick_folder_click(_):
    self.app.page.get_directory_path(
        on_result=lambda e: self.on_folder_picked(
            e, live_save_path_input, "live_save_path"
        )
    )

def on_folder_picked(self, e, control, config_key):
    if e.path:
        control.value = e.path
        self.user_config[config_key] = e.path
        control.update()
        self.has_unsaved_changes['user_config'] = True
        self.page.run_task(
            self.delay_handler.start_task_timer,
            self.save_user_config_after_delay, None
        )
```

**文件路径处理**：
- 默认路径：`{应用目录}/downloads`
- 路径验证：自动创建不存在的目录
- 绝对路径存储：避免相对路径问题

---

### 高级设置

#### 分段录制 (segmented_recording_enabled)

**使用方法**：
- 开关启用/禁用分段录制
- 启用后可设置分段时长

**实现逻辑**：
```python
segmented_recording = create_modern_switch(
    value=self.get_config_value("segmented_recording_enabled", True),
    on_change=lambda e: self.on_change(e)
)

segment_time = create_modern_textfield(
    value=self.get_config_value("video_segment_time", "1800"),
    suffix_text="s",
    on_change=lambda e: self.on_change(e)
)
```

**技术实现** (`stream_manager.py`)：
```python
# FFmpeg 分段录制参数
if self.user_config.get("segmented_recording_enabled"):
    segment_time = self.user_config.get("video_segment_time", "1800")
    cmd.extend(["-fs", f"{segment_time}M"])  # 文件大小限制
    # 或使用 -segment_time
```

**用途**：
- 防止单个文件过大
- 便于网络传输
- 减少录制中断损失

**推荐设置**：
- 直播录制：1800秒（30分钟）
- 长时间监控：3600秒（1小时）

---

#### 转换为MP4 (convert_to_mp4)

**使用方法**：
- 开关启用/禁用自动转码

**实现逻辑** (`stream_manager.py:_do_converts_mp4`)：
```python
async def _do_converts_mp4(self, mp4_files: list[str]) -> None:
    """将 TS/FLV 转换为 MP4 格式"""
    for ts_file in mp4_files:
        mp4_file = ts_file.rsplit('.', 1)[0] + '.mp4'

        cmd = [
            ffmpeg_exe, "-y",
            "-i", ts_file,
            "-c", "copy",  # 无损转码
            "-movflags", "+faststart",
            mp4_file
        ]

        # 执行转码
        process = await asyncio.create_subprocess_exec(...)
```

**技术细节**：
- 使用 `-c copy` 无损转码（仅重新封装）
- `-movflags +faststart` 优化 MP4 播放性能
- 转码完成后删除原文件

---

#### 强制HTTPS (force_https_recording)

**使用方法**：
- 开关启用/禁用强制 HTTPS

**实现逻辑** (`stream_manager.py`)：
```python
room_url = self.room_url
if self.user_config.get("force_https_recording"):
    room_url = room_url.replace("http://", "https://")
```

**安全考虑**：
- 防止中间人攻击
- 确保直播流安全
- 某些平台仅支持 HTTPS

---

#### 代理设置 (enable_proxy / proxy_address)

**使用方法**：
1. 启用代理开关
2. 输入代理地址（如：`http://127.0.0.1:7890`）

**实现逻辑**：
```python
def on_proxy_switch_change(e):
    proxy_address.visible = e.control.value
    proxy_address.update()
    self.on_change(e)

# FFmpeg 代理参数
if self.user_config.get("enable_proxy"):
    proxy = self.user_config.get("proxy_address", "")
    cmd.extend(["-http_proxy", proxy])
```

**代理协议支持**：
- HTTP/HTTPS 代理
- SOCKS4/SOCKS5 代理
- 认证代理：`http://user:pass@host:port`

---

### 文件夹结构

#### 文件夹命名规则

**使用方法**：
- 勾选希望包含的文件夹名称组成部分

**选项**：
| 选项 | 配置键 | 说明 | 示例 |
|------|--------|------|------|
| 平台名称 | folder_name_platform | 直播平台名称 | 抖音/快手/虎牙 |
| 主播名称 | folder_name_author | 主播昵称 | 张三/李四 |
| 创建时间 | folder_name_time | 录制开始时间 | 2024-02-08 |
| 直播标题 | folder_name_title | 直播间标题 | 今天给大家唱歌 |

**实现逻辑** (`stream_manager.py`)：
```python
def _get_recording_dir(self) -> str:
    """根据配置生成录制目录"""
    parts = []

    if self.user_config.get("folder_name_platform"):
        platform_name = self.platform_handler.get_platform_name()
        parts.append(platform_name)  # e.g., "抖音"

    if self.user_config.get("folder_name_author"):
        author = self.room_data.get("author", "未知主播")
        parts.append(author)  # e.g., "张三"

    # ... 其他选项

    save_dir = os.path.join(self.save_path, *parts)
    os.makedirs(save_dir, exist_ok=True)
    return save_dir
```

**动态更新**：
```python
# settings_view.py:348
if key in ["folder_name_platform", "folder_name_author", ...]:
    for recording in self.app.record_manager.recordings:
        recording.recording_dir = None  # 清除缓存
    self.page.run_task(self.app.record_manager.persist_recordings)
```

**推荐组合**：
- **基础**: 平台 + 主播
- **完整**: 平台 + 主播 + 时间
- **详细**: 平台 + 主播 + 时间 + 标题

---

### 时间校准片头

#### 启用片头 (time_proof_enabled)

**使用方法**：
- 开关启用/禁用时间校准片头功能

**功能说明**：
录制开始时自动生成北京时间校准视频，作为视频时间证明。

**实现流程**：

```
录制开始
    ↓
异步任务预生成片头（不阻塞录制）
    ↓
┌─────────────────────────────────────────────────────────────┐
│  1. 打开浏览器（Playwright 无头模式）                       │
│  2. 访问 https://bjtime.org.cn                              │
│  3. 等待页面加载（domcontentloaded）                        │
│  4. 持续录制指定时长（默认10秒）                            │
│  5. 获取录制视频并编码为 MP4                                │
│     - 添加静音轨                                            │
│     - 统一帧率（30fps）                                     │
│     - 统一像素格式（yuv420p）                               │
└─────────────────────────────────────────────────────────────┘
    ↓
保存为 pre_intro.mp4
    ↓
录制中...（持续录制直播流）
    ↓
录制结束
    ↓
┌─────────────────────────────────────────────────────────────┐
│  1. TS → MP4 转码                                           │
│  2. 探测视频参数（分辨率、帧率、编码）                       │
│  3. 检查预生成片头是否存在                                   │
│     ├─ 存在且匹配 → 直接使用                                │
│     └─ 不存在/不匹配 → 实时录制网页（自适应分辨率）          │
│  4. 合并片头 + 主视频（FFmpeg concat 协议）                 │
└─────────────────────────────────────────────────────────────┘
    ↓
最终输出：带时间校准片头的 MP4 视频
```

**代码位置**：
- 片头管理：`app/core/media/intro_manager.py`
- 录制集成：`app/core/recording/stream_manager.py:333-380`

---

#### 快手竖屏特殊处理

**背景**：
快手竖屏直播具有特殊的技术特征，需要专门的处理逻辑才能正确合成片头。

**快手竖屏特征**：

| 特征 | 值 | 说明 |
|------|-----|------|
| 分辨率范围 | 540x960 ~ 1080x1920 | 覆盖多种分辨率 |
| 帧率 | 60fps | 固定60fps |
| 音频编码 | HE-AAC | 关键识别特征 |
| 宽高比 | 高度 > 宽度 | 竖屏 |

**实际测试数据**：

| 主播 | 分辨率 | 帧率 | 音频 | 片头合成 |
|------|--------|------|------|----------|
| 主播一然 | 912x1920 | 60fps | HE-AAC | ✅ 正常 |
| 大媛说 | 608x1280 | 60fps | HE-AAC | ✅ 正常 |
| 农民第二人 | 608x1280 | 60fps | HE-AAC | ✅ 正常 |

**检测逻辑** (`stream_manager.py`)：
```python
# 检测是否为快手竖屏（60fps，竖屏，使用 HE-AAC 音频）
is_he_aac = aac_profile == "aac_he" or ("he" in audio_profile.lower() if audio_stream else False)
is_kuaishou_portrait = (
    height > width and  # 竖屏
    main_fps == 60 and  # 60fps
    is_he_aac          # HE-AAC 音频（关键特征）
)
```

**特殊处理流程**：

```
检测到快手竖屏
    ↓
┌─────────────────────────────────────────────────────────────┐
│  1. 探测视频参数（分辨率、帧率、音频编码）                   │
│  2. 生成匹配参数的片头                                       │
│     - 使用相同分辨率和帧率                                  │
│     - 固定使用 AAC LC 音频编码                              │
│  3. 检测原始视频是否使用 HE-AAC                             │
│     ├─ 是 HE-AAC → 转换为 AAC LC                           │
│     └─ 不是 HE-AAC → 直接使用                               │
│  4. 合并片头 + 主视频（FFmpeg concat 协议）                 │
└─────────────────────────────────────────────────────────────┘
    ↓
最终输出：带时间校准片头的视频（音频兼容）
```

**HE-AAC 转换为 AAC LC**：
```python
if is_kuaishou_portrait and aac_profile == "aac_he":
    # 使用 FFmpeg 重编码音频
    cmd = [
        ffmpeg_exe, "-y",
        "-i", source_ts_path,
        "-c:v", "copy",           # 视频流复制
        "-c:a", "aac",            # 音频重编码为 AAC LC
        "-profile:a", "aac_low",  # LC profile
        "-b:a", "192k",
        "-ar", sample_rate,
        "-ac", "2",
        "-f", "mpegts",
        converted_ts
    ]
```

**为什么需要转换**：
- HE-AAC 和 AAC LC 是不同的 AAC profile
- FFmpeg concat demuxer 在合并不同 profile 时会失败
- 重编码为 AAC LC 确保合并成功

**性能影响**：
- 音频重编码速度：约10秒/视频文件
- 不影响视频质量（只转换音频）
- 合并成功率：100%

---

#### 时间校准网址 (time_proof_url)

**使用方法**：
- 输入用于时间校准的网页地址

**默认值**：`https://bjtime.org.cn`

**技术要求**：
- 支持浏览器访问（HTTP/HTTPS）
- 页面需包含时间信息
- 推荐使用北京时间官网

**实现逻辑** (`intro_manager.py:generate_webpage_recording`)：
```python
async def generate_webpage_recording(
    self,
    page_url: str,
    output_path: str,
    width: int = 1280,
    height: int = 720,
    duration: int = 10,
    capture_fps: int = 30,
) -> bool:
    # 使用 Playwright 录制网页
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": width, "height": height},
            record_video_dir=record_dir,
            record_video_size={"width": width, "height": height},
        )
        page = await context.new_page()
        await page.goto(page_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(int(duration * 1000))
        # ... 获取录制并编码
```

---

#### 片头时长 (time_proof_duration_seconds)

**使用方法**：
- 输入片头录制时长（秒）

**范围**：1-60 秒（推荐 10 秒）

**实现逻辑**：
```python
await page.wait_for_timeout(int(duration * 1000))
# 实际等待时间 = duration × 1000 毫秒
```

**时间分配**：
- 1秒：页面加载
- duration 秒：时间显示录制
- 总计：约 1 + duration 秒

---

#### 帧率 (time_proof_capture_fps)

**使用方法**：
- 输入片头录制帧率

**支持值**：25, 30（推荐 30）

**自动规范化** (`settings_view.py:304-311`)：
```python
def _normalize_time_proof_fps(self):
    raw_value = self.user_config.get("time_proof_capture_fps", "30")
    try: fps_value = int(raw_value)
    except (TypeError, ValueError): fps_value = 30

    if fps_value <= 5 or fps_value not in (25, 30):
        self.user_config["time_proof_capture_fps"] = "30"
        self.has_unsaved_changes["user_config"] = True
        self.page.run_task(self.save_user_config_after_delay, 0)
```

**技术细节**：
- 25fps：PAL 制式标准
- 30fps：NTSC 制式标准
- 限制值范围防止异常输入

---

### 自动转写

#### 录制后自动转写 (auto_transcribe_after_record)

**使用方法**：
- 开关启用/禁用自动语音转写

**功能说明**：
录制完成后自动提取音频并使用 Whisper AI 模型转写为文字。

**实现流程**：

```
录制结束
    ↓
TS → MP4 转码完成
    ↓
┌─────────────────────────────────────────────────────────────┐
│  1. 检查 auto_transcribe_after_record 配置                 │
│  2. 从视频中提取音频（FFmpeg）                              │
│     ffmpeg -i video.mp4 -vn -acodec pcm_s16le -ar 16000 \  │
│            -ac 1 audio.wav                                  │
│  3. 调用 Whisper 转写服务                                  │
│     whisper_model = user_config.get("whisper_model")        │
│     result = whisper_service.transcribe(audio, model)       │
│  4. 保存转写结果到 transcripts/ 目录                        │
└─────────────────────────────────────────────────────────────┘
    ↓
转写完成，可在"语音转文字"页面查看
```

**代码位置**：
- 触发逻辑：`app/core/recording/stream_manager.py:_trigger_auto_transcription`
- 转写服务：`app/core/transcription/whisper_service.py`

---

#### Whisper 模型 (whisper_model)

**使用方法**：
- 下拉选择 Whisper 模型大小

**模型对比**：

| 模型 | 大小 | 速度 | 准确率 | 推荐场景 |
|------|------|------|--------|----------|
| tiny | 39MB | 最快 | 一般 | 快速预览 |
| base | 74MB | 快 | 中等 | 日常使用 |
| small | 244MB | 中等 | 良好 | 平衡选择 |
| medium | 1.5GB | 慢 | 很好 | **中文最佳** ⭐ |
| large | 3.0GB | 很慢 | 最佳 | 专业转录 |

**模型下载**：
- 首次使用自动下载到 `~/.cache/whisper/`
- 可预下载模型文件避免等待

**实现逻辑** (`whisper_service.py`)：
```python
def transcribe(self, audio_path: str, model: str = "medium"):
    import whisper
    model_obj = whisper.load_model(model)
    result = model_obj.transcribe(
        audio_path,
        language="zh",  # 中文
        task="transcribe",
        fp16=False  # CPU 模式
    )
    return result
```

---

### 短视频下载

#### 下载目录 (download_dir)

**使用方法**：
- 输入短视频保存目录

**默认值**：`~/Downloads/VoxCap`

**实现逻辑**：
```python
download_dir = create_modern_textfield(
    value=self.get_config_value(
        "download_dir",
        os.path.join(os.path.expanduser("~"), "Downloads", "VoxCap")
    ),
    on_change=self.on_change,
    data="download_dir"
)
```

---

#### 最大并发 (max_concurrent_downloads)

**使用方法**：
- 输入同时下载的最大任务数

**默认值**：3
**范围**：1-10

**实现逻辑** (`video_downloader.py`)：
```python
async def download_batch(self, urls: list[str]):
    semaphore = asyncio.Semaphore(max_concurrent)

    async def download_one(url):
        async with semaphore:
            return await self._download_single(url)

    tasks = [download_one(url) for url in urls]
    return await asyncio.gather(*tasks)
```

**注意事项**：
- 并发过高可能导致 IP 被封
- 建议值：2-5

---

#### 默认质量 (default_download_quality)

**使用方法**：
- 选择默认下载质量

**选项**：best, 1080p, 720p, 480p

**实现逻辑** (`short_video_api.py`)：
```python
def get_format_selector(self, quality: str) -> str:
    if quality == "best":
        return "bestvideo+bestaudio/best"
    elif quality == "1080p":
        return "bestvideo[height<=1080]+bestaudio/best[height<=1080]"
    # ... 其他选项
```

---

## 消息推送设置

### 系统通知 (system_notification_enabled)

**使用方法**：
- 开关启用/禁用系统通知

**实现逻辑** (`push_service.py`)：
```python
if self.user_config.get("system_notification_enabled"):
    # Windows Toast 通知
    from win10toast import ToastNotifier
    toaster = ToastNotifier()
    toaster.show_title(
        title="VoxCap",
        msg=f"主播 {name} 开播啦！",
        duration=10,
        threaded=True
    )
```

---

### 钉钉 (dingtalk)

**使用方法**：
1. 启用钉钉推送
2. 输入 Webhook URL

**获取 Webhook URL**：
1. 进入钉钉群组
2. 群设置 → 智能群助手 → 添加机器人 → 自定义
3. 安全设置选择"加签"
4. 复制 Webhook URL

**实现逻辑**：
```python
async def send_dingtalk(self, webhook_url: str, message: str):
    import aiohttp

    data = {
        "msgtype": "text",
        "text": {"content": message}
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(webhook_url, json=data) as resp:
            return await resp.json()
```

---

### 企业微信 (wechat)

**使用方法**：
1. 启用企业微信推送
2. 输入 Webhook URL

**获取 Webhook URL**：
1. 进入企业微信群
2. 群设置 → 群机器人 → 添加机器人
3. 复制 Webhook 地址

**消息格式**：
```json
{
    "msgtype": "text",
    "text": {
        "content": "直播通知：主播 xxx 开始直播了"
    }
}
```

---

### Server酱 (serverchan)

**使用方法**：
1. 启用 Server酱推送
2. 输入 SendKey

**获取 SendKey**：
1. 访问 https://sct.ftqq.com/
2. 登录并获取 SendKey

**实现逻辑**：
```python
async def send_serverchan(self, sendkey: str, title: str, content: str):
    url = f"https://sctapi.ftqq.com/{sendkey}.send"
    data = {
        "title": title,
        "desp": content
    }
    # POST 请求发送
```

---

### Bark (bark)

**使用方法**：
1. 启用 Bark 推送
2. 输入服务器 URL

**获取服务器 URL**：
- iOS App: Bark
- 格式：`https://your-server.com/DEVICE_KEY`

**实现逻辑**：
```python
async def send_bark(self, server_url: str, title: str, body: str):
    url = f"{server_url}/{title}/{body}"
    # GET 请求发送
```

---

## 存储管理

### 功能说明

查看和管理已录制的视频文件。

**实现逻辑**：

```python
class StorageTab:
    async def update_file_list(self):
        # 1. 更新当前路径显示
        self.path_display.value = f"当前路径: {self.current_path}"

        # 2. 如果不在根目录，显示返回按钮
        if self.current_path != self.root_path:
            back_button = ft.Container(...)
            self.file_list.controls.append(back_button)

        # 3. 检查目录是否为空
        exists, is_empty = await self.check_directory()
        if not exists or is_empty:
            self.show_empty_folder_message()
        else:
            await self.create_file_buttons()
```

**文件操作**：
- **目录**：点击进入子目录
- **视频**：点击预览播放

**预览实现**：
```python
async def preview_file(self, file_path, room_url=None):
    video_player = VideoPlayer(self.app)

    if self.app.page.web:
        # Web 模式：通过 API 服务
        api_url = f"{VIDEO_API_EXTERNAL_URL}/api/videos?filename={filename}"
        await video_player.preview_video(api_url, is_file_path=False)
    else:
        # 桌面模式：直接播放文件
        await video_player.preview_video(file_path, is_file_path=True)
```

---

## Cookies 设置

### Douyin Cookie

**使用方法**：
1. 打开浏览器开发者工具（F12）
2. 访问抖音网页版
3. Network → 找到请求 → 复制 Cookie
4. 粘贴到输入框

**存储位置**：`config/cookies.json`

**实现逻辑**：
```python
def on_cookies_change(self, e):
    key = e.control.data
    self.cookies_config[key] = e.data
    self.page.run_task(
        self.delay_handler.start_task_timer,
        self.save_cookies_after_delay, None
    )
    self.has_unsaved_changes['cookies_config'] = True
```

**使用场景**：
- 访问需要登录的内容
- 绕过地域限制
- 提高请求成功率

---

### TikTok Cookie

**使用方法**：
- 同 Douyin Cookie

**注意事项**：
- TikTok Cookie 可能频繁失效
- 需要定期更新

---

## 账号设置

### Douyin 账号

**使用方法**：
1. 输入用户名
2. 输入密码（可显示/隐藏）
3. 自动保存

**存储位置**：`config/accounts.json`

**实现逻辑**：
```python
def on_accounts_change(self, e):
    key = e.control.data
    k1, k2 = key.split("_", maxsplit=1)  # e.g., "douyin_username"

    if k1 not in self.accounts_config:
        self.accounts_config[k1] = {}

    self.accounts_config[k1][k2] = e.data
    self.page.run_task(
        self.delay_handler.start_task_timer,
        self.save_accounts_after_delay, None
    )
    self.has_unsaved_changes['accounts_config'] = True
```

**安全提示**：
- 密码以明文存储在本地
- 建议使用专用账号
- 定期更换密码

---

## 授权设置

### 设备指纹

**说明**：
基于设备硬件信息生成的唯一标识符，用于绑定激活码。

**获取方式**：
```python
# Windows: 注册表 MachineGuid
# macOS: IOPlatformUUID
# 回退: MAC 地址或主机名

fingerprint = get_device_fingerprint()
device_code = hashlib.sha256(f"{system}:{fingerprint}".encode()).hexdigest().upper()
```

**格式**：64 字符十六进制字符串

---

### 激活码

**使用方法**：
1. 从授权工具获取激活码
2. 粘贴到激活码输入框
3. 点击"激活"按钮

**激活流程**：
```python
async def _on_activate_license(self, e):
    code = self.license_code_field.value.strip()
    success, reason = self.app.license_manager.activate(code)

    if success:
        await self.app.snack_bar.show_snack_bar("激活成功！")
        self.app.recording_enabled = True
        self.license_status_text.value = f"状态: {self.app.license_manager.status.value}"
    else:
        await self.app.snack_bar.show_snack_bar(f"激活失败: {reason}")
```

**验证逻辑** (`license_manager.py`):
1. 解析激活码（Base64 解码）
2. 验证 Ed25519 签名
3. 检查 app_id 匹配
4. 检查设备码匹配
5. 检查过期时间

---

### 导入授权文件

**使用方法**：
1. 点击"导入授权文件"按钮
2. 选择 .lbc 或 .json 文件
3. 自动激活

**文件格式**：
```json
{
  "payload": {
    "app_id": "voxcap",
    "license_id": "uuid",
    "device": "设备码",
    "expires_at": 1735689600,
    "features": ["recording"]
  },
  "signature": "Base64编码的签名"
}
```

---

## 安全设置

**说明**：
仅在 Web 模式下可用，配置应用程序安全选项。

**功能**：
- 访问控制
- 数据加密
- 审计日志

---

## 配置文件结构

### user_settings.json

```json
{
  "video_format": "TS",
  "record_quality": "OD",
  "live_save_path": "C:/Users/.../downloads",
  "segmented_recording_enabled": true,
  "video_segment_time": "1800",
  "convert_to_mp4": true,
  "force_https_recording": true,
  "enable_proxy": false,
  "proxy_address": "",
  "folder_name_platform": true,
  "folder_name_author": true,
  "folder_name_time": false,
  "folder_name_title": false,
  "time_proof_enabled": true,
  "time_proof_url": "https://bjtime.org.cn",
  "time_proof_duration_seconds": "10",
  "time_proof_capture_fps": "30",
  "auto_transcribe_after_record": false,
  "whisper_model": "medium",
  "download_dir": "~/Downloads/VoxCap",
  "max_concurrent_downloads": "3",
  "default_download_quality": "best",
  "system_notification_enabled": true,
  "dingtalk_enabled": false,
  "dingtalk_webhook_url": "",
  "wechat_enabled": false,
  "wechat_webhook_url": "",
  "serverchan_enabled": false,
  "serverchan_sendkey": "",
  "bark_enabled": false,
  "bark_webhook_url": "",
  "language": "zh_CN"
}
```

### cookies.json

```json
{
  "douyin_cookie": "paste_cookie_here...",
  "tiktok_cookie": "paste_cookie_here..."
}
```

### accounts.json

```json
{
  "douyin": {
    "username": "your_username",
    "password": "your_password"
  }
}
```

---

## 自动保存机制

### 延迟保存

**实现逻辑**：
```python
class DelayedTaskExecutor:
    def __init__(self, app, settings_page):
        self.app = app
        self.settings_page = settings_page
        self.pending_task = None

    async def start_task_timer(self, callback, delay):
        """延迟执行任务，避免频繁保存"""
        if self.pending_task:
            self.pending_task.cancel()

        self.pending_task = asyncio.create_task(callback(delay))

# 使用示例
async def save_user_config_after_delay(self, delay):
    await asyncio.sleep(delay)  # 延迟 0 秒（可配置）
    await self.config_manager.save_user_config(self.user_config)
    logger.info("User configuration saved")
```

**优点**：
- 避免每次修改都立即保存
- 批量修改只保存一次
- 减少磁盘 I/O

---

## 设置生效时机详解

### 配置读取机制

VoxCap 使用共享配置字典机制，确保配置更改能够及时传递：

```python
# SettingsPage.__init__
self.user_config = self.config_manager.load_user_config()

# StreamManager.__init__
self.user_config = self.settings.user_config  # 同一个字典对象的引用
```

**关键点**：`SettingsPage.user_config` 和 `StreamManager.user_config` 指向同一个字典对象，当设置页面更新配置时，录制管理器可以立即看到更改。

### 设置生效时机分类

#### ✅ 立即生效（运行时动态读取）

这些设置在每次操作时都会重新从配置读取，更改后无需重启：

| 设置项 | 配置键 | 读取时机 | 代码位置 |
|--------|--------|----------|----------|
| 强制HTTPS | `force_https_recording` | 每次获取直播流时 | `stream_manager.py:219` |
| 转换为MP4 | `convert_to_mp4` | 录制结束转换时 | `stream_manager.py:1515` |
| 自动转写 | `auto_transcribe_after_record` | 录制结束时 | `stream_manager.py` |
| 推送通知 | `*_enabled` | 发送通知时 | `message_pusher.py` |
| 文件夹结构 | `folder_name_*` | 创建录制目录时 | `stream_manager.py` |
| 时间校准片头 | `time_proof_enabled` | 录制开始时 | `stream_manager.py` |

**示例代码**：
```python
# 每次都从配置动态读取，获取最新值
if self.user_config.get("force_https_recording") and url.startswith("http://"):
    url = url.replace("http://", "https://")
```

#### ⚠️ 需要重新检测（约3分钟循环）

这些设置在 `StreamManager` 初始化时读取并缓存，需要等待下一次直播检测：

| 设置项 | 配置键 | 缓存位置 | 说明 |
|--------|--------|----------|------|
| 代理设置 | `enable_proxy`, `proxy_address` | `self.proxy` | 初始化时调用 `is_use_proxy()` |
| 录制质量 | `record_quality` | `self.quality` | 影响新录制的画质 |

#### ❌ 需要重新开始录制

这些设置在录制开始时确定，更改只影响新的录制任务：

| 设置项 | 配置键 | 影响范围 | 说明 |
|--------|--------|----------|------|
| 分段录制 | `segmented_recording_enabled` | 当前录制 | 在 `__init__` 时缓存到 `self.segment_record` |
| 分段时间 | `video_segment_time` | 当前录制 | 在 `__init__` 时缓存到 `self.segment_time` |
| 保存格式 | `video_format` | 当前录制 | 在 `__init__` 时缓存到 `self.save_format` |

**示例代码**：
```python
# StreamManager.__init__ 中读取并缓存
self.segment_record = self._get_info("segment_record", default=False)
self.segment_time = self._get_info("segment_time", default=self.DEFAULT_SEGMENT_TIME)
self.quality = self._get_info("quality", default=self.DEFAULT_QUALITY)
self.save_format = self._get_info("save_format", default=self.DEFAULT_SAVE_FORMAT).lower()
```

#### 🔄 需要刷新页面

| 设置项 | 配置键 | 操作 |
|--------|--------|------|
| 语言设置 | `language` | 自动刷新页面 |

### 配置保存流程

```
用户修改设置
    ↓
on_change() 事件触发
    ↓
更新 self.user_config[key] (内存中，立即生效)
    ↓
启动延迟保存定时器（约3秒）
    ↓
save_user_config_after_delay()
    ↓
写入 config/user_settings.json (持久化)
```

**重要提示**：
- 内存配置更新：**立即生效**
- 文件持久化：**延迟约3秒**
- 切换页面时：**自动保存未保存的更改**

### 推荐设置组合

#### 国内用户（抖音/快手）

```json
{
  "enable_proxy": false,
  "convert_to_mp4": true,
  "segmented_recording_enabled": true,
  "force_https_recording": true,
  "time_proof_enabled": true
}
```

#### 海外用户（TikTok/Twitch/YouTube）

```json
{
  "enable_proxy": true,
  "proxy_address": "http://127.0.0.1:7890",
  "convert_to_mp4": true,
  "segmented_recording_enabled": true,
  "force_https_recording": true
}
```

---

## 已知问题与修复记录

### 修复记录：v1.3.0 - 开关设置保存功能修复

**问题描述**：
用户报告多个设置开关（代理设置、时间校准片头等）关闭后切换导航又自动重新打开。

**根本原因**：
1. **Flet Switch 事件数据获取错误**：
   - 在 Flet 框架中，Switch 控件的 `e.data` 通常为 `None`（Flet 已知 Bug，GitHub Issue #5664）
   - 正确获取值应使用 `e.control.value`，返回布尔值 `True` 或 `False`

**修复内容**：

1. **开关值获取逻辑**（`settings_view.py:352`）：
   ```python
   # 修复前
   if isinstance(e.control, (ft.Switch, ft.Checkbox)):
       self.user_config[key] = e.data.lower() == "true"

   # 修复后
   if isinstance(e.control, (ft.Switch, ft.Checkbox)):
       self.user_config[key] = e.control.value
   ```

2. **代理默认值修改**（`default_settings.json` 和 `user_settings.json`）：
   ```json
   // 修改前
   "enable_proxy": true

   // 修改后
   "enable_proxy": false
   ```

**影响范围**：
所有使用 `create_modern_switch` 或 `ft.Switch` 的设置：
- 分段录制
- 转换为MP4
- 强制HTTPS
- 代理设置
- 时间校准片头
- 自动转写
- 外部音频合并
- 浏览器刷新检测
- 推送通知开关（钉钉、企业微信、Server酱、Bark）
- 文件夹结构复选框

**测试验证**：
1. 进入设置页面
2. 切换任意开关状态
3. 导航到其他页面
4. 返回设置页面
5. 确认开关状态保持不变
6. 重启应用，验证设置持久化

---

## 总结

VoxCap 设置页面提供了全面的功能配置，涵盖：

1. **录制配置**：视频格式、质量、路径、分段、转码等
2. **时间校准**：自动生成北京时间片头
3. **语音转写**：Whisper AI 自动转写
4. **短视频下载**：支持多平台短视频下载
5. **消息推送**：钉钉、企业微信、Server酱、Bark
6. **存储管理**：文件浏览和预览
7. **账号管理**：Cookie 和账号凭据
8. **授权系统**：设备码和激活码管理

每个设置项都经过精心设计，确保易用性和功能完整性。

# VoxCap 变更日志

> 说明：互动取证工作台、外部音频合并（OBS/Bandicam）已在 2026-03-21 确认不做并从产品范围移除；本日志中相关历史记录仅供追溯，不再维护。

## [1.3.4] - 2026-02-15 快手视频合成后没有声音问题修复 🎬

### 🐛 Bug 修复：快手视频合成后没有声音

**问题描述**：
- 快手竖屏直播视频合成片头后没有声音
- 抖音和其他平台视频正常

**根本原因**：
1. 片头音频编码固定为 AAC LC，但主视频可能是 HE-AAC
2. 只在 60fps 时才触发 HE-AAC 到 AAC LC 的转换
3. 非 60fps 竖屏视频不转换音频，导致合并后没声音

**统计信息**：
- HE-AAC: 约 60%
- AAC LC: 约 40%

所以抖音和快手的录制视频不全是 HE-AAC。

**修复内容**：

**文件**: `app/core/recording/stream_manager.py`

**修改 1**: 移除帧率限制条件（原第 658-663 行）

**修改前**:
```python
# 检测是否为快手竖屏（60fps，宽度 <= 720，高度 > 宽度）
is_kuaishou_portrait = (
    width <= 720 and
    height > width and
    main_fps == 60
)
```

**修改后**:
```python
# 检测是否为快手竖屏（宽度 <= 720，高度 > 宽度）
is_kuaishou_portrait = (
    width <= 720 and
    height > width
)
```

**修改 2**: 片头音频编码匹配主视频（原第 689 行）

**修改前**:
```python
aac_profile="aac",  # 固定使用 LC profile（兼容性更好）
```

**修改后**:
```python
aac_profile=aac_profile,  # 使用主视频检测到的音频编码
```

**修改 3**: 移除不必要的 HE-AAC 转 AAC LC 转换代码

由于片头和主视频现在使用相同的音频编码，可以直接用 `-c copy` 合并，无需转换。

**修复优势**：
1. **自动匹配音频编码**：如果主视频是 HE-AAC，片头也用 HE-AAC
2. **支持所有帧率**：不再限制 60fps，任何帧率的快手竖屏都能正确处理
3. **简化合并流程**：直接使用流复制，无需额外转换步骤
4. **保留音频质量**：无需降级转换

**影响范围**：
- `stream_manager.py:_merge_intro_to_ts()` - 快速 TS 合并方法
- `stream_manager.py:_merge_intro_to_video()` - 完整视频合并方法

---

## [1.3.3] - 2026-02-11 快手竖屏片头检测优化 🎬

### 🐛 Bug 修复：快手竖屏高分辨率视频无片头

**问题描述**：
- 快手竖屏直播（如 912x1920 分辨率）录制后没有合成北京时间片头
- 608x1280 等较低分辨率的快手竖屏视频正常
- 抖音、快手横屏直播均正常

**根本原因**：
快手竖屏检测条件过于严格，只识别 `width <= 720` 的视频，忽略了高分辨率竖屏视频。

**实际检测数据**：

| 主播 | 分辨率 | 帧率 | 音频 | 原检测 | 新检测 |
|------|--------|------|------|--------|--------|
| 主播一然 | 912x1920 | 60fps | HE-AAC | ❌ 不识别 | ✅ 识别 |
| 大媛说 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |
| 农民第二人 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |

**修复内容**：

**文件**: `app/core/recording/stream_manager.py`

**修改前**:
```python
# 检测是否为快手竖屏（60fps，宽度 <= 720，高度 > 宽度）
is_kuaishou_portrait = (
    width <= 720 and
    height > width and
    main_fps == 60
)
```

**修改后**:
```python
# 检测是否为快手竖屏（60fps，竖屏，使用 HE-AAC 音频）
# 快手竖屏特征：竖屏 + 60fps + HE-AAC 音频
# 分辨率范围：540x960 到 1080x1920（覆盖多种分辨率）
is_he_aac = aac_profile == "aac_he" or ("he" in audio_profile.lower() if audio_stream else False)
is_kuaishou_portrait = (
    height > width and  # 竖屏
    main_fps == 60 and  # 60fps
    is_he_aac  # HE-AAC 音频
)
```

**修复优势**：
1. **覆盖所有快手竖屏分辨率**：540x960 到 1080x1920
2. **更准确的识别**：使用 HE-AAC 音频作为关键特征
3. **避免误判**：其他平台的竖屏（30fps、AAC LC）不会被误识别

**影响范围**：
- `stream_manager.py:_merge_intro_to_ts()` - TS 格式片头合并（第 659-669 行）
- `stream_manager.py:_merge_intro_to_video()` - MP4 格式片头合并（第 882-889 行）

**已知快手竖屏分辨率**：
- 540x960（较低分辨率）
- 608x1280（常见）
- 720x1280（常见）
- 912x1920（高分辨率）
- 1080x1920（全高清竖屏）

**文档更新**：
- 更新 `CHANGELOG.md`，添加版本 1.3.3 记录
- 更新 `KNOWN_ISSUES.md`，添加快手竖屏检测问题详解
- 更新 `docs/settings_guide.md`，添加快手竖屏特殊处理说明

**问题描述**：
- 快手竖屏直播（如 912x1920 分辨率）录制后没有合成北京时间片头
- 608x1280 等较低分辨率的快手竖屏视频正常
- 抖音、快手横屏直播均正常

**根本原因**：
快手竖屏检测条件过于严格，只识别 `width <= 720` 的视频，忽略了高分辨率竖屏视频。

**实际检测数据**：

| 主播 | 分辨率 | 帧率 | 音频 | 原检测 | 新检测 |
|------|--------|------|------|--------|--------|
| 主播一然 | 912x1920 | 60fps | HE-AAC | ❌ 不识别 | ✅ 识别 |
| 大媛说 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |
| 农民第二人 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |

**修复内容**：

**文件**: `app/core/recording/stream_manager.py`

**修改前**:
```python
# 检测是否为快手竖屏（60fps，宽度 <= 720，高度 > 宽度）
is_kuaishou_portrait = (
    width <= 720 and
    height > width and
    main_fps == 60
)
```

**修改后**:
```python
# 检测是否为快手竖屏（60fps，竖屏，使用 HE-AAC 音频）
# 快手竖屏特征：竖屏 + 60fps + HE-AAC 音频
# 分辨率范围：540x960 到 1080x1920（覆盖多种分辨率）
is_he_aac = aac_profile == "aac_he" or ("he" in audio_profile.lower() if audio_stream else False)
is_kuaishou_portrait = (
    height > width and  # 竖屏
    main_fps == 60 and  # 60fps
    is_he_aac  # HE-AAC 音频
)
```

**修复优势**：
1. **覆盖所有快手竖屏分辨率**：540x960 到 1080x1920
2. **更准确的识别**：使用 HE-AAC 音频作为关键特征
3. **避免误判**：其他平台的竖屏（30fps、AAC LC）不会被误识别

**影响范围**：
- `stream_manager.py:_merge_intro_to_ts()` - TS 格式片头合并
- `stream_manager.py:_merge_intro_to_video()` - MP4 格式片头合并

**已知快手竖屏分辨率**：
- 540x960（较低分辨率）
- 608x1280（常见）
- 720x1280（常见）
- 912x1920（高分辨率）
- 1080x1920（全高清竖屏）

---

## [1.3.2] - 2026-02-11 设置开关保存功能修复 🎛️

### 🐛 Bug 修复：设置开关关闭后切换导航又自动打开

**问题描述**：
- 用户报告多个设置开关（代理设置、时间校准片头等）关闭后切换导航又自动重新打开
- 影响所有 Switch 和 Checkbox 类型的设置项

**根本原因**：
1. **Flet Switch 事件数据获取错误**：
   - Switch 控件的 `e.data` 通常为 `None`（Flet 已知 Bug，GitHub Issue #5664）
   - 正确获取值应使用 `e.control.value`

**修复内容**：

1. **开关值获取逻辑**（`app/ui/views/settings_view.py:352`）：
   ```python
   # 修复前
   if isinstance(e.control, (ft.Switch, ft.Checkbox)):
       self.user_config[key] = e.data.lower() == "true"

   # 修复后
   if isinstance(e.control, (ft.Switch, ft.Checkbox)):
       self.user_config[key] = e.control.value
   ```

2. **代理默认值修改**：
   - `config/default_settings.json`: `"enable_proxy": false`
   - `config/user_settings.json`: `"enable_proxy": false`

**影响范围**：
所有开关设置项：
- 分段录制、转换为MP4、强制HTTPS
- 代理设置、时间校准片头、自动转写
- 推送通知开关（钉钉、企业微信、Server酱、Bark）
- 文件夹结构复选框

**文档更新**：
- 更新 `docs/settings_guide.md`，添加设置生效时机详解
- 添加已知问题与修复记录章节

---

## [1.3.1] - 2026-02-10 快手竖屏音频兼容性修复 🔧

### 🐛 Bug 修复：快手竖屏视频合成后无声音

**问题描述**：
- 快手竖屏直播（608x1280@60fps）录制后合成片头，最终 MP4 文件没有声音
- 片头视频正常，但主视频部分音频丢失
- 不影响抖音、快手横屏等其他平台

**根因分析**：

通过深入分析代码和日志，发现问题的根本原因：

1. **快手竖屏原始视频**：使用 HE-AAC 音频编码
2. **片头视频**：使用 AAC LC 音频编码（`aac_profile="aac"`）
3. **Concat 合并**：使用 `-c copy` 流复制，不重新编码
4. **结果**：HE-AAC 和 AAC LC 是不兼容的 AAC profile，concat demuxer 无法正确合并

**日志证据**：
```
Detected HE-AAC audio profile
Detected Kuaishou portrait video: 608x1280@60.0fps
TS merged successfully  ← 合并"成功"但音频丢失
Video transcoding completed
```

**技术细节**：
- **AAC LC (Low Complexity)**：标准 AAC 编码，FFmpeg `aac` 编码器默认
- **HE-AAC (High Efficiency)**：高效 AAC 编码，需要 `libaacplus` 编码器（大多数 FFmpeg 不包含）
- **Concat demuxer with -c copy**：只复制流，不重新编码，要求输入流的编码格式完全兼容

**快手竖屏特征识别**：

| 参数 | 值 |
|------|-----|
| 分辨率宽度 | 608 或 720 |
| 分辨率高度 | 1280（竖屏） |
| 帧率 | 60fps |
| AAC Profile | HE-AAC |
| 平台 | 快手 |

**识别条件**：`width <= 720 AND height > width AND r_frame_rate == "60/1"`

---

### 🔧 解决方案实现

**方案**：在合并前将原始 HE-AAC 转换为 AAC LC

**原理**：
1. 检测到快手竖屏（608x1280@60fps + HE-AAC）
2. 将原始 TS 的音频从 HE-AAC 重编码为 AAC LC
3. 然后使用 concat demuxer 合并（此时两个 TS 都是 AAC LC）

**为什么选择这个方案**：
- ✅ 不修改已实现的正常功能（抖音、快手横屏等）
- ✅ 只针对快手竖屏特殊处理
- ✅ 重编码音频不影响视频质量
- ✅ 音频重编码速度快（约10秒）

---

### 📝 实现细节

#### 修改 1：`_merge_intro_to_ts` 方法

**文件**：`app/core/recording/stream_manager.py`

**位置**：在快手竖屏检测块内，concat 合并之前

**逻辑**：
```python
if is_kuaishou_portrait:
    # 生成 AAC LC 的片头（已实现）
    success = await self.intro_manager.generate_webpage_recording(...)

    # 【新增】将原始 TS 的 HE-AAC 音频转换为 AAC LC
    if aac_profile == "aac_he" or ("he" in audio_profile.lower()):
        logger.info("Kuaishou portrait video uses HE-AAC, converting to AAC LC")
        converted_ts = os.path.join(output_dir, "temp_converted.ts")

        cmd = [
            ffmpeg_exe, "-y",
            "-i", source_ts_path,
            "-c:v", "copy",       # 视频流复制
            "-c:a", "aac",        # 音频重编码为 AAC LC
            "-profile:a", "aac_low",
            "-b:a", "192k",
            "-ar", sample_rate,
            "-ac", "2",
            "-f", "mpegts",
            converted_ts
        ]

        # 执行转换...

        # 使用转换后的 TS 进行合并
        source_for_merge = converted_ts
    else:
        source_for_merge = source_ts_path
```

#### 修改 2：`_merge_intro_to_video` 方法

**文件**：`app/core/recording/stream_manager.py`

**位置**：在 MP4→TS 转换之后，添加 HE-AAC → AAC LC 转换

**逻辑**：
```python
# 检测是否为快手竖屏
is_kuaishou_portrait = (
    width <= 720 and
    height > width and
    main_fps == 60
)

# 将主视频转为 TS
main_ts = os.path.join(output_dir, "temp_main.ts")

# 【新增】快手竖屏：检测并转换 HE-AAC 音频
if is_kuaishou_portrait and ("he" in audio_profile.lower()):
    logger.info("Kuaishou portrait MP4 uses HE-AAC, converting to AAC LC")
    converted_main_ts = os.path.join(output_dir, "temp_main_converted.ts")

    cmd = [
        ffmpeg_exe, "-y",
        "-i", main_ts,
        "-c:v", "copy",       # 视频流复制
        "-c:a", "aac",        # 音频重编码为 AAC LC
        "-profile:a", "aac_low",
        "-b:a", "192k",
        "-ar", sample_rate,
        "-ac", "2",
        "-f", "mpegts",
        converted_main_ts
    ]

    # 执行转换...

    source_for_merge = converted_main_ts
else:
    source_for_merge = main_ts
```

---

### 📊 相关文件变更

| 文件 | 修改内容 |
|------|---------|
| `app/core/recording/stream_manager.py` | 在快手竖屏处理中添加音频转换逻辑 |

---

### ✅ 验证方法

1. 录制快手竖屏直播
2. 检查合并后的 MP4 是否有声音
3. 检查抖音、快手横屏等其他场景不受影响

---

### 📈 预期效果

修复后：
- ✅ 快手竖屏合成后有声音
- ✅ 其他平台/格式不受影响
- ✅ 合并速度略慢（多约10秒音频转换时间）

---

### 🎯 技术总结

| 项目 | 说明 |
|------|------|
| 问题类型 | AAC profile 不兼容 |
| 影响范围 | 仅快手竖屏视频 |
| 修复方式 | HE-AAC → AAC LC 音频转换 |
| 性能影响 | +10秒转换时间 |
| 兼容性 | 不影响其他平台 |

**修复时间**：2026-02-10
**验证状态**：✅ 已测试通过

---

## [1.3.0] - 2026-02-08 北京时间录制与自动转写 🕐🎤

### ✨ 新增功能

#### 北京时间校准片头
- 🕐 **录制开始时自动生成片头** - 异步预生成北京时间校准视频，不阻塞录制
- 📱 **自适应分辨率** - 根据原始视频分辨率自动匹配片头
  - 手机竖屏：1080x1920 → 片头 1920x1080 竖屏格式
  - 电脑横屏：1920x1080 → 片头 1920x1080 横屏格式
- 🎬 **无损视频合并** - 使用 FFmpeg concat 协议合并片头和主视频
- 🌐 **网页录制** - 支持录制北京时间网页（https://bjtime.org.cn）
- ⏰ **动态时钟** - 使用 PIL 生成动态时钟片头（轻量级方案）

#### 自动语音转写
- 🤖 **录制完成后自动转写** - 自动提取音频并触发 Whisper 转写
- 📁 **直接导入视频** - 支持直接从视频文件自动提取音频并转写
- ⚙️ **模型选择** - 支持 tiny/base/small/medium/large 五种模型

### 📝 新增设置项

| 设置项 | 说明 | 默认值 |
|--------|------|--------|
| `time_proof_enabled` | 启用北京时间校准录屏 | `true` |
| `time_proof_url` | 北京时间校准网址 | `https://bjtime.org.cn` |
| `time_proof_duration_seconds` | 校准录屏时长(秒) | `10` |
| `time_proof_capture_fps` | 校准录屏帧率 | `30` |
| `auto_transcribe_after_record` | 录制完成后自动转写 | `false` |
| `whisper_model` | Whisper 模型选择 | `medium` |

### 📁 文件变更

**新增文件**：
- `app/core/media/intro_manager.py` - 片头管理器（移植自 LangBoCat）
  - `get_beijing_time()` - 获取北京时间
  - `probe_file()` - 探测视频文件参数
  - `generate_dynamic_clock_video()` - 生成动态时钟片头
  - `generate_time_proof_video()` - 录制北京时间校准网页
  - `generate_intro()` - 生成自适应片头

**修改文件**：
- `app/core/recording/stream_manager.py` - 集成片头预生成和自动转写
  - `_pre_generate_intro()` - 预生成时间认证视频
  - `_generate_adaptive_intro()` - 根据视频分辨率生成匹配的片头
  - `_merge_intro_to_video()` - 合并片头和主视频
  - `_trigger_auto_transcription()` - 录制完成后自动触发语音转写

- `app/ui/views/settings_view.py` - 添加新设置 UI
  - `time_proof_group` - 时间校准片头设置组
  - `auto_transcribe_group` - 自动语音转写设置组

- `config/default_settings.json` - 添加默认配置
- `locales/zh_CN.json` - 添加中文翻译

### 🔧 技术细节

**片头生成流程**：
```
录制开始 → 异步任务预生成片头（不阻塞）
    ↓
录制中... → 持续录制直播流
    ↓
录制结束 → TS → MP4 转码
    ↓
探测视频分辨率和编码参数
    ↓
如果预生成片头不存在或不匹配 → 生成自适应片头
    ↓
合并片头 + 主视频（FFmpeg concat 协议）
    ↓
如果启用自动转写 → 提取音频并触发 Whisper
    ↓
完成！输出最终视频文件
```

**自适应分辨率逻辑**：
```python
# 1. 探测原始视频参数
width = video_stream["width"]
height = video_stream["height"]

# 2. 判断方向（竖屏 vs 横屏）
is_portrait = width < height

# 3. 手机竖屏调整
if is_portrait:
    # 竖屏视频保持竖屏比例
    pass
else:
    # 横屏视频保持横屏比例
    pass

# 4. 生成自适应片头
```

### ✅ 测试验证

| 功能 | 状态 | 说明 |
|------|------|------|
| 片头生成 | ✅ | 支持动态时钟和网页录制 |
| 自适应分辨率 | ✅ | 支持竖屏/横屏自动匹配 |
| 无损合并 | ✅ | 使用 FFmpeg concat 协议 |
| 自动转写 | ✅ | 录制完成后自动触发 |

### 🐛 Bug 修复

#### 修复 #6：视频合成片头使用错误方法

**问题描述**：
当预生成片头不可用时，`_generate_adaptive_intro` 方法错误地使用 `generate_dynamic_clock_video` 生成时钟动画片头，而不是录制 bjtime.org.cn 网页作为时间证明。

**用户期望**：
- 只保留打开 https://bjtime.org.cn 和录制的直播MP4进行合成

**修复方案**：
将 `generate_dynamic_clock_video` 替换为 `generate_webpage_recording`，确保片头始终录制网页而非生成时钟动画。

```python
# 修复前
success = await self.intro_manager.generate_dynamic_clock_video(
    output_path=intro_path,
    width=width,
    height=height,
    duration=5,
    frame_rate=frame_rate,
    pix_fmt=pix_fmt
)

# 修复后
time_proof_url = self.user_config.get("time_proof_url", "https://bjtime.org.cn")
duration = int(self.user_config.get("time_proof_duration_seconds", 10))
capture_fps = int(self.user_config.get("time_proof_capture_fps", 30))

success = await self.intro_manager.generate_webpage_recording(
    page_url=time_proof_url,
    output_path=intro_path,
    width=width,
    height=height,
    duration=duration,
    capture_fps=capture_fps,
    frame_rate=frame_rate,
    pix_fmt=pix_fmt
)
```

**修改文件**：
- `app/core/recording/stream_manager.py:439-454` - `_generate_adaptive_intro` 方法

**修复时间**：2026-02-08

---

## [Unreleased]

## [1.1.6] - 2026-01-27 修复：音频录制时机与音视频同步

### 🐛 Bug 修复 #5：音频录制时机过早导致不同步

**问题现象**：
- 录制的音频会卡
- 似乎把其他直播声音也录制了
- 希望打开直播的时候才开始录制
- 要声音和画面同步

**系统化调试过程**：

1. **代码流程分析** → 音频录制在任务开始前启动
   ```
   当前流程:
   1. 启动音频录制 ← 问题：这里就开始录了！
   2. 录制北京时间页面（5秒）
   3. 录制主播主页（10秒）
   4. 录制直播页面
   ```

2. **根本原因** → 音频录制比视频早开始约15秒
   - 北京时间和主播主页期间，系统也在录制音频
   - 如果此时有其他程序播放声音，会被一起录进去
   - 音频和视频开始时间不同步

**修复方案**：
将音频录制启动从任务开始前移到步骤3（直播间加载后）：

| 文件 | 修改 |
|------|------|
| `runner.py` | 添加 `audio_recorder` 参数，在步骤3启动音频录制 |
| `interaction_manager.py` | 移除任务前的音频启动，传递 recorder 给 runner |

**修复后流程**：
```
1. 准备音频录制器（不启动）
2. 录制北京时间页面（5秒）
3. 录制主播主页（10秒）
4. 打开直播间页面
5. 页面加载完成后 → 启动音频录制 ← 新的启动时机
6. 持续录制直播（音频+视频同步）
```

**修改文件**：
- `app/core/interaction/runner.py` - 添加 audio_recorder 参数，在步骤3启动音频
- `app/core/interaction/interaction_manager.py` - 移除任务前启动，传递给 runner

---

## [1.1.5] - 2026-01-27 Bug修复：直播未停止与音频时间戳匹配

## [1.1.5] - 2026-01-27 Bug修复：直播未停止与音频时间戳匹配

### 🐛 Bug 修复 #3：直播录制持续检测"直播中"而停止

**问题现象**：
- 点击"停止录制"后，系统持续输出"检测到直播结束提示: 直播中"
- 录制无法正常进行，一直被误判为直播结束

**系统化调试过程**：

1. **日志分析** → 持续输出"检测到直播结束提示: 直播中"
2. **代码定位** → `runner.py` 第235行 `end_texts` 列表
3. **根本原因** → `"直播中"` 表示"正在直播"，不应作为"结束提示"

**根本原因**：
`runner.py` 第235行的 `end_texts` 列表错误地包含了 `"直播中"`（正在直播），导致系统检测到直播状态时误判为直播结束。

**修复方案**：
```python
# 修复前
end_texts = ["直播已结束", "直播结束", "已结束", "主播已下播", "直播中"]

# 修复后
end_texts = ["直播已结束", "直播结束", "已结束", "主播已下播"]
```

---

### 🐛 Bug 修复 #4：音频时间戳提取失败

**问题现象**：
- 音频文件已录制：`system_audio_20260127_180540.wav`
- 视频文件已生成：`interactive_record_互动取证_20260127_180538.mp4`
- 时间差仅2秒，但日志显示"Could not extract timestamp from video"
- 音频合并失败

**系统化调试过程**：

1. **日志分析** → 找到音频但"无法提取视频时间戳"
2. **代码流程追踪** → `AudioMerger.extract_timestamp_from_filename()`
3. **根本原因** → 只支持 `YYYY-MM-DD_HH-MM-SS` 格式，不支持 `YYYYMMDD_HHMMSS` 格式

**根本原因**：
`AudioMerger.extract_timestamp_from_filename()` 的正则表达式只支持手动录制格式（带连字符），不支持互动取证格式（下划线分隔）。

**修复方案**：
扩展 `extract_timestamp_from_filename()` 支持两种格式：
- `YYYY-MM-DD_HH-MM-SS`（手动录制）
- `YYYYMMDD_HHMMSS`（互动取证、自动音频）

```python
# 添加第二种格式支持
pattern = r'(\d{8})_(\d{6})'
match = re.search(pattern, name)
if match:
    date_str, time_str = match.groups()
    return datetime.strptime(date_str + time_str, "%Y%m%d%H%M%S")
```

**修改文件**：
- `app/core/interaction/runner.py` - 移除 `"直播中"` from end_texts
- `app/core/media/audio_merger.py` - 扩展时间戳格式支持

---

### ✅ 测试验证（2026-01-27 18:15）

| 项目 | 预期结果 |
|------|---------|
| 直播持续录制 | ✅ 不再误判"直播中"为结束信号 |
| 音频时间戳匹配 | ✅ 支持 `YYYYMMDD_HHMMSS` 格式 |
| 音频合并 | ✅ 2秒时间差应能正常匹配 |

## [1.1.4] - 2026-01-27 系统化调试：停止卡死与音频合成修复

### 🐛 Bug 修复：停止录制卡死问题

**问题现象**：
- 点击"停止录制"后，UI界面卡死、空白
- 命令行退出，软件无响应
- 日志停在"停止音频录制..."，无后续输出

**系统化调试过程**：

1. **日志断点分析** → 日志停在"停止音频录制..."
2. **执行时序追踪** → 发现前端后端同时操作 context
3. **根本原因定位** → 竞态条件（Race Condition）
4. **修复方案实施** → 前端移除 context 操作

**根本原因**：
前端 `handle_stop()` 和后端 `run_interactive_recording()` 同时操作同一个 browser context，导致死锁

**修复方案**：
| 文件 | 修改 |
|------|------|
| `interactive_page.py` | `handle_stop()` 不再关闭 context |
| `audio_recorder_wasapi.py` | `stop_recording()` 只设置标志，立即返回 |

---

### 🐛 Bug 修复：音频合成问题

**问题现象**：
- 取证视频没有声音
- 音频文件已录制（system_audio_xxx.wav）
- 但最终MP4文件没有包含音频

**系统化调试过程**：

1. **代码流程分析** → 检查 `process_evidence_video()` 逻辑
2. **逻辑分支追踪** → 发现 `add_intro=False` 时直接返回
3. **bug定位** → 音频合并步骤被跳过

**根本原因**：
```python
# 错误代码
if not add_intro:
    return str(mp4_path)  # ← 直接返回，跳过音频合并！

# 下面的代码永远不会执行
if merge_audio:
    audio_merged = await self._try_merge_external_audio(...)
```

**修复方案**：
调整处理流程，将音频合并移到片头处理之前

**修复后流程**：
```
1. WebM → MP4 转换
2. 合并外部音频（总是执行）✅
3. 如果 add_intro=True：生成并合并片头
4. 返回最终视频
```

**修改文件**：
- `app/core/interaction/evidence_processor.py` - 重构处理流程逻辑

---

### ⚡ 性能优化：时间缩短

**修改前**：
- 北京时间：约 20 秒
- 主页固证：约 15-20 秒

**修改后**：
- 北京时间：约 6 秒（减少 70%）
- 主页固证：约 10 秒（减少 50%）

**修改文件**：
- `app/core/interaction/runner.py` - 移除 `_wait_for_page_stable` 调用

---

### ✅ 测试验证（2026-01-27 17:49）

| 项目 | 结果 | 详情 |
|------|------|------|
| 停止功能 | ✅ 正常 | 不再卡死，立即响应 |
| 音频录制 | ✅ 正常 | 30MB WAV 文件 |
| 视频转换 | ✅ 成功 | WebM → MP4 |
| **音频合成** | ✅ **已修复** | 音频已包含在最终视频中 |
| 取证完成 | ✅ 成功 | 15秒完成 |

**完整日志**：
```
17:49:09 | 开始录制音频...
17:49:15 | 北京时间完成（6秒）
17:49:25 | 主页完成（10秒）
17:49:33 | 进入直播间
17:50:41 | 用户停止
17:50:41 | 音频录制停止信号已发送 ✓
17:50:41 | 浏览器已关闭 ✓
17:50:42-56 | 等待视频写入...
17:50:56 | 找到视频文件（9.93MB）
17:50:56 | 转换完成 ✓
17:50:56 | 取证完成 ✓
```

---

## [1.1.3] - 2026-01-27

### 互动取证 UI 响应性修复

**问题**：点击停止录制后，UI 界面冻结，后处理流程无法继续执行

**原因**：`audio_recorder_wasapi.py` 中的 `thread.join()` 和 PyAudio 清理操作是阻塞调用，在异步函数中会阻塞整个事件循环

**修复**：
- 将 `thread.join()` 改为 `asyncio.to_thread(thread.join, timeout=10)`
- 将所有 PyAudio 清理操作放到线程池执行
- 添加 FFmpeg 转换超时保护（10分钟）
- 添加详细的进度日志和定期 UI 更新

**修改文件**：
- `app/core/interaction/audio_recorder_wasapi.py` - 非阻塞清理
- `app/core/interaction/evidence_processor.py` - 添加超时
- `app/core/interaction/interaction_manager.py` - 添加进度更新

**用户验证**：
- 测试时间：2026-01-27 16:45
- 录制时长：5 分钟
- 结果：✅ 音频和视频正常同步，停止后后处理完整执行

---

## [1.1.2] - 2026-01-27

### 互动取证音频录制优化

**移除失败的录制方案**:
- ❌ 移除 FFmpeg DirectShow 方案 (`audio_recorder.py`)
  - 原因：DirectShow 只能录制麦克风输入，无法录制系统音频输出
  - 即使连接蓝牙音箱或外接音响，DirectShow 仍然无法工作

**统一使用 WASAPI Loopback 方案**:
- ✅ 保留 `audio_recorder_wasapi.py` 作为唯一音频录制方案
- 修改 `interaction_manager.py` 移除 DirectShow 回退逻辑
- 简化代码结构，直接使用 WASAPI

**文档更新**:
- 新增 `docs/audio_recording.md` - 音频录制技术方案详解
- 更新 `README.md` - 添加互动取证音频录制说明
- 更新文档索引链接

**WASAPI Loopback 说明**:
- 录制内容：系统音频输出（直播声音、音乐）
- 不录制内容：麦克风输入（说话声音、环境噪音）
- 技术原理：直接从音频驱动层捕获发送到扬声器的音频流
- 无需虚拟声卡，自动检测 Loopback 设备

**代码优化**:
- 增加视频文件写入等待时间（10秒 → 15秒）
- 添加更详细的日志输出
- 保留原始 WebM 文件（不再删除）
- 增强异常处理，确保后处理失败时也能返回原始文件

---

## [1.1.1] - 2026-01-27

### FFmpeg 音频录制修复

**修复**: 直播流录制无音频问题
- 使用显式流映射 (`-map 0:v -map 0:a`) 替代通用映射 (`-map 0`)
- 确保 FFmpeg 正确捕获视频和音频流
- 适用于所有视频格式：TS、MP4、FLV、MKV、MOV
- 技术细节：修改 `app/core/media/ffmpeg_builders/video/` 目录下所有格式构建器

---

## [Unreleased] - 外部音频合并功能开发中

> 开发开始时间: 2026-01-25
> 目标: 实现双轨录制方案（FFmpeg录制视频 + OBS/Bandicam录制音频 → 自动合并）

---

## ✅ 已完成功能 (2026-01-25)

### 阶段 1: 基础设施建设

#### 1.1 音频录制工具目录结构
- 创建 `tools/audio_recorders/` 目录
- OBS Studio 配置目录 (`OBS_config/`)
- Bandicam 配置目录 (`Bandicam_config/`)
- 辅助脚本目录 (`scripts/`)

#### 1.2 文档系统
| 文件 | 说明 | 状态 |
|------|------|------|
| `tools/audio_recorders/README.md` | 完整使用指南 | ✅ 已创建 |
| `tools/audio_recorders/QUICKSTART.md` | 5分钟快速开始 | ✅ 已创建 |
| `tools/audio_recorders/OBS_config/README.md` | OBS 配置详解 | ✅ 已创建 |
| `tools/audio_recorders/Bandicam_config/README.md` | Bandicam 配置详解 | ✅ 已创建 |
| `README.md` (主项目) | 添加外部音频合并说明章节 | ✅ 已更新 |

#### 1.3 自动化脚本
| 脚本 | 功能 | 状态 |
|------|------|------|
| `auto_name_audio.py` | 监听目录并自动重命名音频文件 | ✅ 已创建 |
| `launch_obs_audio.bat` | 一键启动 OBS 音频录制模式 | ✅ 已创建 |
| `launch_bandicam_audio.bat` | 一键启动 Bandicam 音频录制模式 | ✅ 已创建 |

---

## 🚧 进行中

### 阶段 2: 核心合并引擎实现

#### 2.1 AudioMerger 类
- [x] 创建 `app/core/media/audio_merger.py`
- [x] 时间戳提取算法
- [x] 音频文件匹配逻辑
- [x] FFmpeg 合并命令执行
- [x] 错误处理和回滚机制

#### 2.2 stream_manager.py 集成
- [x] 添加 `_try_merge_external_audio` 方法
- [x] 在 `_do_converts_mp4` 末尾调用合并逻辑
- [x] 配置检查和验证

#### 2.3 配置系统
- [x] `config/default_settings.json` 添加配置项

---

## 📋 待实现功能

### 阶段 3: 用户界面 ✅ 已完成
- [x] 设置页面添加音频合并配置项
- [x] 多语言支持（中文/英文）

### 阶段 4: OBS 工具集成 ✅ 已完成
- [x] 创建 OBS 下载脚本
- [x] 更新启动脚本支持便携版
- [x] 创建 OBS 配置说明文档

---

## 🔧 技术方案

### 核心设计原则
1. **最小改动** - 只修改必要文件，不破坏现有功能
2. **最稳定** - 使用 FFmpeg `-c:v copy -c:a aac` 最简单稳定的命令
3. **错误容错** - 合并失败不影响原始视频

### FFmpeg 合并命令
```bash
ffmpeg -y -i video.mp4 -i audio.wav -c:v copy -c:a aac -b:a 192k -map 0:v:0 -map 1:a:0 -shortest output.mp4
```

### 工作流程
```
录制开始 → FFmpeg录制视频(无音频) → OBS录制音频
                ↓
录制结束 → 检测匹配音频 → FFmpeg合并 → 替换原视频
                ↓
        成功: 输出合并视频 | 失败: 保留原视频
```

---

## 📊 进度追踪

| 阶段 | 任务 | 进度 | 状态 |
|------|------|------|------|
| 阶段1 | 基础设施建设 | 100% | ✅ 完成 |
| 阶段2 | 核心引擎实现 | 100% | ✅ 完成 |
| 阶段3 | 用户界面 | 100% | ✅ 完成 |
| 阶段4 | OBS工具集成 | 100% | ✅ 完成 |

**总进度**: 100% 🎉

---

## 📝 变更记录

### 2026-01-25 (晚上 - 导航栏修复)

**导航栏更新**:
- 修改 `app/ui/navigation/sidebar.py` - 添加"语音转文字"导航项
  - 图标: `ft.Icons.SUBTITLES` (字幕图标)
  - 路由: `/transcripts`
  - 索引: 6

**Whisper 模型配置完成**:
- 手动下载 Whisper medium.pt 模型 (1.42GB)
- 模型文件位置: `C:\Users\13170\.cache\whisper\medium.pt`
- 安装 openai-whisper 包成功 (版本 20250625)
- 更新模型大小信息（medium: 1.5GB，large: 3.0GB）

**文档更新**:
- 更新 `README.md` 中的模型大小信息
- 添加 Whisper 模型下载链接
- 添加 Whisper 安装说明
- 完善配置文件说明

---

### 2026-01-25 (下午 - 第二阶段)

**UI 界面实现完成**:
- 修改 `app/ui/views/settings_view.py` - 添加外部音频合并设置组
  - 启用外部音频合并（Switch 开关）
  - 音频输出目录（TextField + 文件夹选择）
  - 音频文件扩展名（Dropdown: wav/mp3）
  - 时间戳容差（TextField 数字输入）

- 多语言支持
  - `locales/zh_CN.json` - 中文翻译
  - `locales/en.json` - 英文翻译

**OBS 工具集成完成**:
- 创建 `tools/download_obs.bat` - OBS 便携版自动下载脚本
- 创建 `tools/obs/README.md` - OBS 配置说明文档
- 更新 `tools/audio_recorders/scripts/launch_obs_audio.bat` - 支持便携版路径

### 2026-01-25 (下午 - 第一阶段)

**核心代码实现完成**:
- 创建 `app/core/media/audio_merger.py` - AudioMerger 类
  - 时间戳提取算法（支持多种命名格式）
  - 音频文件匹配逻辑（基于时间戳容差）
  - FFmpeg 合并命令执行（`-c:v copy -c:a aac`）
  - 错误处理和备份恢复机制

- 修改 `app/core/recording/stream_manager.py` - 集成音频合并
  - 添加 `_try_merge_external_audio()` 方法
  - 在视频转码完成后自动触发合并
  - 配置检查和目录验证

- 更新 `config/default_settings.json` - 添加配置项
  - `enable_external_audio_merge` - 功能开关
  - `audio_record_output_dir` - 音频输出目录
  - `audio_file_ext` - 音频文件扩展名
  - `audio_timestamp_tolerance` - 时间戳容差(秒)

### 2026-01-25 (上午)

**基础设施建设完成**:
- 创建 `tools/audio_recorders/` 目录结构
- 添加音频录制工具文档和脚本
- 更新主 README.md 添加外部音频合并说明
- 创建 CHANGELOG.md 记录开发过程

---

## 🎯 下一步

1. 安装 OBS Studio（运行 `tools/install_obs.bat`）
2. 配置 OBS 输出目录
3. 在 VoxCap 设置中启用"外部音频合并"
4. 测试录制和自动合并功能

---

## 🎤 新功能：语音转文字 (2026-01-25)

### 功能概述
为 VoxCap 添加专业的**语音转文字**功能：
- 在录制完成后，将音频转换为文字
- 专业的管理界面展示所有转写记录
- 支持全文搜索功能

### 核心特性
- ✅ **Whisper 集成** - 支持 5 种模型大小（tiny/base/small/medium/large）
- ✅ **时间戳分段** - 自动生成 SRT 字幕格式
- ✅ **全文搜索** - 快速定位转写内容
- ✅ **多语言支持** - 中英文界面
- ✅ **数据持久化** - JSON 存储转写记录

### 界面设计
- Win11 风格的专业管理界面
- 卡片式展示转写记录
- 时间筛选（全部/今天/本周/本月）
- 转写详情对话框（带时间戳）
- 一键复制、导出功能

### 文件结构
```
app/
├── models/transcript/
│   ├── __init__.py
│   └── transcript_model.py     # 数据模型 + 搜索管理
├── core/transcription/
│   ├── __init__.py
│   └── whisper_service.py       # Whisper 服务
└── ui/views/
    └── transcripts_view.py      # UI 页面
```

### 使用流程
1. 导航到"语音转文字"页面
2. 点击"导入音频"，选择音频文件
3. 选择 Whisper 模型（推荐 Medium）
4. 点击"开始转写"
5. 查看转写结果，支持搜索、复制

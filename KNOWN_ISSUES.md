# VoxCap 已知问题与开发注意事项

本文档记录开发过程中遇到的已知问题和注意事项，避免将来重复踩坑。

---

## Flet 框架已知限制

### 1. TextField 组件不支持 hint_text_style 参数

**问题描述**：
```python
# ❌ 错误用法
ft.TextField(
    hint_text="请输入...",
    hint_text_style=ft.TextStyle(  # 不支持此参数
        size=14,
        color=Win11Colors.TEXT_TERTIARY,
    ),
)
```

**错误信息**：
```
TypeError: TextField.__init__() got an unexpected keyword argument 'hint_text_style'
```

**正确用法**：
```python
# ✅ 正确用法 - 移除 hint_text_style 参数
ft.TextField(
    hint_text="请输入...",
    text_style=ft.TextStyle(size=14),  # text_style 是支持的
)
```

**发生位置**：
- `app/ui/views/downloads_view.py` line 147-150

---

### 2. create_modern_textfield 函数不支持 expand 参数

**问题描述**：
```python
# ❌ 错误用法
download_dir = create_modern_textfield(
    value="...",
    hint_text="下载目录",
    expand=True,  # 不支持此参数
)
```

**错误信息**：
```
TypeError: create_modern_textfield() got an unexpected keyword argument 'expand'
```

**函数签名**：
```python
def create_modern_textfield(
    value,
    on_change=None,
    width=None,
    read_only=False,
    suffix_text=None,
    password=False,
    can_reveal_password=False,
    multiline=False,
    min_lines=None,
    max_lines=None,
    hint_text=None,
    label=None,
    data=None
):
    # 不包含 expand 参数
```

**正确用法**：
```python
# ✅ 方案 1: 不使用 expand
download_dir = create_modern_textfield(
    value="...",
    hint_text="下载目录",
)

# ✅ 方案 2: 如需要 expand，用 Container 包装
download_dir_container = ft.Container(
    content=create_modern_textfield(
        value="...",
        hint_text="下载目录",
    ),
    expand=True,
)
```

**发生位置**：
- `app/ui/views/settings_view.py` line 637-651

---

### 3. create_modern_dropdown 函数参数

**函数签名**（供参考）：
```python
def create_modern_dropdown(
    options,
    value=None,
    on_change=None,
    width=None,
    hint_text=None,
    data=None
):
```

**注意**：同样不支持 `expand` 参数。

---

### 4. Dropdown 组件不支持 height 参数

**问题描述**：
```python
# ❌ 错误用法
ft.Dropdown(
    options=[
        ft.dropdown.Option("best", "最佳质量"),
        ft.dropdown.Option("1080p", "1080P"),
    ],
    value="best",
    width=120,
    height=48,  # 不支持此参数
    border_radius=BorderRadius.MEDIUM,
)
```

**错误信息**：
```
TypeError: Dropdown.__init__() got an unexpected keyword argument 'height'
```

**正确用法**：
```python
# ✅ 正确用法 - 移除 height 参数
ft.Dropdown(
    options=[
        ft.dropdown.Option("best", "最佳质量"),
        ft.dropdown.Option("1080p", "1080P"),
    ],
    value="best",
    width=120,
    border_radius=BorderRadius.MEDIUM,
)
```

**发生位置**：
- `app/ui/views/downloads_view.py` line 150-162

---

### 6. Flet 没有 LinearProgressIndicator 组件

**问题描述**：
```python
# ❌ 错误用法
ft.LinearProgressIndicator(
    value=0.5,
    bgcolor=ft.colors.with_opacity(0.1, color),
    color=color,
    bar_height=4,  # 不支持此参数
)
```

**错误信息**：
```
AttributeError: module 'flet' has no attribute 'LinearProgressIndicator'
```

**正确用法**：
```python
# ✅ 正确用法 - 使用 ft.ProgressBar 替代
ft.ProgressBar(
    value=0.5,
    bgcolor=ft.colors.with_opacity(0.1, color),
    color=color,
)
# 注意：ProgressBar 不支持 bar_height 参数
```

**注意事项**：
- Flet 框架没有 `LinearProgressIndicator` 组件（Flutter Material 有此组件）
- 必须使用 `ft.ProgressBar` 替代
- `ft.ProgressBar` 不支持 `bar_height` 参数
- 进度值范围：0.0（无进度）到 1.0（完成）

**发生位置**：
- `app/ui/views/downloads_view.py` line ~480, ~577 (已修复)

---

### 7. Chip 组件 label 参数必须使用 Control 对象

**问题描述**：
```python
# ❌ 错误用法
ft.Chip(
    label="全部",  # 不能使用纯字符串
    selected=True,
    on_click=lambda e: self._filter_tasks("all"),
)
```

**错误信息**：
```
AttributeError: 'str' object has no attribute '_set_attr_internal'
```

**正确用法**：
```python
# ✅ 正确用法 - 使用 ft.Text() 包装
ft.Chip(
    label=ft.Text("全部"),  # 必须使用 Control 对象
    selected=True,
    on_click=lambda e: self._filter_tasks("all"),
)
```

**注意事项**：
- 当需要比较 chip.label 时，使用 `chip.label.value` 获取字符串值
- 例如：`chip.selected = (chip.label.value == "全部")`

**发生位置**：
- `app/ui/views/downloads_view.py` line 197-228

---

## Python 导入路径规范

### 相对导入层级计算

在 VoxCap 项目中：
```
app/
├── core/
│   ├── platforms/
│   │   └── platform_handlers/    # 从这里计算
│   └── download/                 # 目标模块
└── utils/                         # 目标模块
```

**从 `app/core/platforms/platform_handlers/` 导入**：
```python
# 当前位置: app/core/platforms/platform_handlers/

# 向上级目录
..                  # -> app/core/platforms/
...                 # -> app/core/
....                # -> app/

# 目标模块
....download/       # -> app/core/download/ (正确)
....utils/           # -> app/utils/ (正确)
```

**示例**：
```python
# ✅ 正确
from ....download.ytdlp_wrapper import YtdlpWrapper
from ....utils.logger import logger

# ❌ 错误
from ...download.ytdlp_wrapper import YtdlpWrapper  # 少了一个点
from ...utils.logger import logger                  # 少了一个点
```

**发生位置**：
- `app/core/platforms/platform_handlers/video_handler.py`

---

## 依赖管理

### 新增依赖

**yt-dlp** (2024.1.1+)
- **用途**: 短视频下载核心引擎
- **安装**: `pip install yt-dlp>=2024.1.1`
- **GitHub**: https://github.com/yt-dlp/yt-dlp
- **支持平台**: 抖音、快手、TikTok、B站、YouTube 等 1000+ 网站

---

## Flet 组件最佳实践

### TextField 组件

**支持的参数**：
```python
ft.TextField(
    value="",
    hint_text="",
    text_style=ft.TextStyle(...),  # ✅ 支持
    border_radius=...,
    height=...,
    expand=...,                        # ✅ 支持
    on_change=...,
    on_submit=...,
    # ...更多参数
)
```

**不支持的参数**：
```python
ft.TextField(
    hint_text_style=...,  # ❌ 不支持
    # ...其他不支持参数
)
```

### Dropdown 组件

**支持的参数**：
```python
ft.Dropdown(
    options=[...],
    value=...,
    width=...,
    border_radius=...,
    expand=...,                  # ✅ 支持
    on_change=...,
    # ...更多参数
)
```

**不支持的参数**：
```python
ft.Dropdown(
    height=...,                  # ❌ 不支持
    # ...其他不支持参数
)
```

---

## 开发工作流程

### 添加新 UI 组件前的检查清单

1. ✅ 查阅 Flet 官方文档确认组件支持哪些参数
2. ✅ 检查项目中是否已有类似的封装函数（如 `create_modern_*`）
3. ✅ 参考现有代码的实现方式
4. ✅ 测试新组件是否能正常工作
5. ✅ 确认导入路径正确（相对导入层级）

### 调试技巧

当遇到 `TypeError: got an unexpected keyword argument` 时：

1. **定位错误文件和行号** - 查看完整的错误堆栈
2. **确认组件类型** - 是原生 Flet 组件还是自定义封装
3. **检查函数签名** - 如果是封装函数，查看定义
4. **移除可疑参数** - 逐个测试确认哪个参数不被支持
5. **查阅文档** - Flet 官方文档: https://flet.dev/docs/

---

## 视频合成问题

### 片头生成使用错误方法

**问题描述**：
当预生成片头不可用时，`_generate_adaptive_intro` 方法使用 `generate_dynamic_clock_video` 生成时钟动画，而不是录制 bjtime.org.cn 网页作为时间证明。

**错误行为**：
- 用户期望：录制 https://bjtime.org.cn 网页作为片头
- 实际行为：只生成时钟动画片头

**修复方法**：
将 `generate_dynamic_clock_video` 替换为 `generate_webpage_recording`：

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

**发生位置**：
- `app/core/recording/stream_manager.py:439-454` - `_generate_adaptive_intro` 方法
- 修复日期：2026-02-08

---

## 版本信息

- **文档创建日期**: 2026-02-08
- **Flet 版本**: 0.27.6
- **Python 版本**: 3.12
- **最后更新**: 2026-02-11 (添加快手竖屏高分辨率片头问题记录)

---

## 相关文件

- `app/ui/views/downloads_view.py` - 下载管理页面
- `app/ui/views/settings_view.py` - 设置页面
- `app/ui/design/modern_settings.py` - UI 组件封装
- `app/core/platforms/platform_handlers/video_handler.py` - 短视频处理器

---

## Flet 框架已知限制（补充）

### 8. Switch 和 Checkbox 事件数据获取问题

**问题描述**：
```python
# ❌ 错误用法
async def on_change(self, e):
    if isinstance(e.control, (ft.Switch, ft.Checkbox)):
        self.user_config[key] = e.data.lower() == "true"
```

**问题原因**：
- 在 Flet 框架中，Switch 和 Checkbox 控件的 `e.data` 通常为 `None`
- 这是 Flet 的已知 Bug，参考 GitHub Issue #5664
- 使用 `e.data` 获取开关值会导致配置错误

**错误行为**：
- 用户切换开关后，内存中的配置可能没有正确更新
- 导航返回后，UI 从配置中读取错误值，导致开关状态不正确

**正确用法**：
```python
# ✅ 正确用法 - 使用 e.control.value 获取布尔值
async def on_change(self, e):
    key = e.control.data
    if isinstance(e.control, (ft.Switch, ft.Checkbox)):
        self.user_config[key] = e.control.value  # 返回 True 或 False
    else:
        self.user_config[key] = e.data
```

**修复位置**：
- `app/ui/views/settings_view.py:352`
- 修复日期：2026-02-11

**影响范围**：
所有使用 `ft.Switch` 和 `ft.Checkbox` 的设置项：
- 分段录制开关
- 转换为MP4开关
- 强制HTTPS开关
- 代理设置开关
- 时间校准片头开关
- 自动转写开关
- 推送通知开关（钉钉、企业微信、Server酱、Bark）
- 文件夹结构复选框

**验证方法**：
1. 进入设置页面
2. 切换任意开关状态
3. 导航到其他页面（如首页）
4. 返回设置页面
5. 确认开关状态保持不变
6. 关闭应用并重新打开
7. 确认所有设置持久化

---

## 快手竖屏录制问题

### 9. 快手竖屏高分辨率视频无片头

**问题描述**：
快手竖屏直播（如 912x1920 分辨率）录制后没有合成北京时间片头，而 608x1280 等较低分辨率的快手竖屏视频正常。

**根本原因**：
快手竖屏检测条件过于严格，只识别 `width <= 720` 的视频，忽略了高分辨率竖屏视频。

**实际检测数据**：

| 主播 | 分辨率 | 帧率 | 音频 | 原检测 | 新检测 |
|------|--------|------|------|--------|--------|
| 主播一然 | 912x1920 | 60fps | HE-AAC | ❌ 不识别 | ✅ 识别 |
| 大媛说 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |
| 农民第二人 | 608x1280 | 60fps | HE-AAC | ✅ 识别 | ✅ 识别 |

**快手竖屏特征分析**：
- **分辨率范围**：540x960 到 1080x1920
- **帧率**：固定 60fps
- **音频编码**：HE-AAC（关键识别特征）
- **宽高比**：高度 > 宽度（竖屏）

**修复方法**：

使用 **HE-AAC 音频编码** 作为关键识别特征，而不是依赖宽度限制。

```python
# ❌ 错误检测条件（过于严格）
is_kuaishou_portrait = (
    width <= 720 and      # 无法识别 912x1920 等高分辨率
    height > width and
    main_fps == 60
)

# ✅ 正确检测条件（使用 HE-AAC 特征）
is_he_aac = aac_profile == "aac_he" or ("he" in audio_profile.lower() if audio_stream else False)
is_kuaishou_portrait = (
    height > width and    # 竖屏
    main_fps == 60 and    # 60fps
    is_he_aac            # HE-AAC 音频（关键特征）
)
```

**修复位置**：
- `app/core/recording/stream_manager.py:659-669` - `_merge_intro_to_ts` 方法
- `app/core/recording/stream_manager.py:882-889` - `_merge_intro_to_video` 方法
- 修复日期：2026-02-11

**已知快手竖屏分辨率**：
- 540x960（较低分辨率）
- 608x1280（常见）
- 720x1280（常见）
- 912x1920（高分辨率）
- 1080x1920（全高清竖屏）

**验证方法**：
1. 录制不同分辨率的快手竖屏直播
2. 检查生成的视频开头是否有北京时间片头
3. 确认片头和主视频的音频都能正常播放
4. 验证 HE-AAC 到 AAC LC 的音频转换是否正确执行

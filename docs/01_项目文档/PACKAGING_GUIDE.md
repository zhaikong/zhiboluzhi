# VoxCap 打包完整指南

## 概述

本文档记录了 VoxCap 项目打包为 Windows 可执行文件过程中遇到的所有问题及其解决方案。

---

## 打包命令

### 使用 Flet CLI 打包

```bash
flet pack main.py \
  --distpath dist/Win版 \
  --product-name "VoxCap" \
  --debug-console "False" \
  --add-data "assets;assets" \
  --add-data "locales;locales" \
  --add-data "config;config" \
  --hidden-import "app.ui.views.login_view" \
  --hidden-import "app.ui.views.recordings_view" \
  --hidden-import "app.ui.views.transcripts_view" \
  --hidden-import "app.ui.views.downloads_view" \
  --hidden-import "app.ui.views.settings_view" \
  --hidden-import "app.ui.views.about_view" \
  --hidden-import "app.ui.components.common.save_progress_overlay" \
  --hidden-import "app.ui.layout.responsive_layout" \
  --hidden-import "app.app_manager" \
  --hidden-import "app.auth.auth_manager" \
  --hidden-import "app.lifecycle.app_close_handler" \
  --hidden-import "app.lifecycle.tray_manager" \
  -y
```

### 后处理步骤

```bash
# 1. 重命名 EXE
mv dist/Win版/main.exe dist/Win版/VoxCap.exe

# 2. 复制外部工具
cp -r tools dist/Win版/tools
cp -r assets dist/Win版/assets
cp -r locales dist/Win版/locales

# 3. 复制启动脚本
cp 启动.bat dist/Win版/

# 4. 净化发布目录（重要！）
python sanitize_release_package.py dist/Win版/VoxCap

# 5. 生成便携版 ZIP、校验文件和安装器脚本
python build_release.py --skip-pyinstaller

# 6. 在 Windows 上编译安装器
platforms\Win版\build_windows_installer.bat
```

---

## 配置文件路径问题

### 问题描述

打包后的应用发给客户时，配置文件中保存的是开发电脑的绝对路径，导致客户电脑上无法正常工作。

**受影响的配置**:
- `user_settings.json` 中的 `live_save_path`
- `recordings.json` 中的 `recording_dir`

### 解决方案

使用 `sanitize_release_package.py` 脚本净化发布目录：

```bash
python sanitize_release_package.py dist/Win版/VoxCap
```

**脚本功能**:
1. 清空配置中的开发机绝对路径和敏感字段
2. 清空 `recordings.json` 等运行态配置
3. 清空 `logs/`、`tools/logs/`、`downloads/` 等发布残留目录

### 一体化发布产物

运行 `python build_release.py` 后，会在 `release/Win版/` 目录生成：

1. `release/Win版/VoxCap-Windows-v<version>-portable.zip` 便携版客户包
2. `release/Win版/VoxCap-Windows-v<version>-checksums.sha256` 校验文件
3. `release/Win版/VoxCap-Windows-v<version>-release.json` 发布元数据
4. `release/Win版/VoxCap-Windows-Installer.iss` Inno Setup 安装器脚本

在 Windows 上安装 Inno Setup 6 后，可直接运行 `platforms\Win版\build_windows_installer.bat` 或 `tools\build_installer.bat` 编译安装器。

### 应用启动时的路径处理

应用启动时会自动检测并设置正确的路径：

```python
# app/app_manager.py - ensure_safe_save_path()
if not live_save_path:
    needs_override = True
# ...
if needs_override:
    recommended_path = os.path.join(get_app_base_dir(), "downloads")
    self.settings.user_config["live_save_path"] = recommended_path
```

**`get_app_base_dir()` 函数**:
- Windows 打包后：返回可执行文件所在目录
- macOS 打包后：返回用户数据目录
- 开发模式：返回项目根目录

---

## 遇到的问题及解决方案

### 问题 1: list index out of range - 屏幕信息获取

**错误信息**:
```
IndexError: list index out of range
```

**发生位置**: `main.py:50`, `main.py:187`

**根因**:
```python
# 不安全的代码
screen = get_monitors()[0]  # 如果 get_monitors() 返回空列表会报错
```

**解决方案**:
```python
# 修复后的代码
monitors = get_monitors()
if not monitors:
    logger.warning("No monitors detected, using default window size")
    target_width = 1280
    target_height = 800
else:
    screen = monitors[0]
    target_width = min(int(screen.width * 0.7), 1600)
    target_height = min(int(screen.height * 0.7), 1000)
```

**影响文件**: `main.py`

---

### 问题 2: list index out of range - 语言配置

**错误信息**:
```
IndexError: list index out of range
File "app/ui/views/settings_view.py", line 317, in load_language
```

**根因**:
```python
# 不安全的代码
self.default_language, default_language_code = list(self.language_option.items())[0]
```

`language.json` 没有被初始化，导致 `language_option` 为空字典。

**解决方案**:

1. 在 `ConfigManager` 中添加初始化方法：
```python
# app/core/config/config_manager.py
def init_language_config(self):
    language_config = {"Chinese": "zh_CN", "English": "en"}
    self._init_config(self.language_config_path, language_config)

def init(self):
    self.init_default_config()
    self.init_language_config()  # 添加这行
    self.init_user_config()
    # ...
```

2. 在 `settings_view.py` 中添加防御性检查：
```python
def load_language(self):
    if not self.language_option:
        logger.warning("Language option is empty, using default language")
        self.default_language = "Chinese"
        self.language_code = "zh_CN"
        self.app.language_code = self.language_code
        return

    self.default_language, default_language_code = list(self.language_option.items())[0]
    # ...
```

**影响文件**:
- `app/core/config/config_manager.py`
- `app/ui/views/settings_view.py`

---

### 问题 3: 配置文件持久化 - 临时目录问题

**错误信息**:
```
Initialized configuration file: C:\Users\13170\AppData\Local\Temp\_MEI300282\config\default_settings.json
```

配置文件被写入临时目录，每次程序退出后都会被删除。

**根因**:
```python
# app/__init__.py (修复前)
if getattr(sys, 'frozen', False):
    if hasattr(sys, '_MEIPASS'):
        # OneFile
        execute_dir = sys._MEIPASS  # 临时目录！
```

**解决方案**:
```python
# app/__init__.py (修复后)
if getattr(sys, 'frozen', False):
    # 对于打包应用，使用 EXE 所在目录作为执行目录
    # 这样配置文件可以持久化保存
    execute_dir = os.path.dirname(sys.executable)
    # Handle PyInstaller >= 6.0 _internal structure
    internal_dir = os.path.join(execute_dir, "_internal")
    if os.path.exists(internal_dir):
        execute_dir = internal_dir
```

**影响文件**: `app/__init__.py`

---

### 问题 4: KeyError: 'language' - 字典键访问

**错误信息**:
```
KeyError: 'language'
File "app/core/recording/record_manager.py", line 300, in check_if_live
```

**根因**:
```python
# 不安全的代码
if self.settings.user_config["language"] != "zh_CN":
    platform = platform_key
```

**解决方案**:
```python
# 修复后的代码
if self.settings.user_config.get("language", "zh_CN") != "zh_CN":
    platform = platform_key
```

**影响文件**:
- `app/core/recording/record_manager.py`
- `app/ui/views/settings_view.py`

---

### 问题 5: 快手竖屏北京时间缺失

**现象**: 快手竖屏视频合成后没有北京时间片头

**根因**: 配置文件在临时目录中，每次启动都会重新创建，导致 `time_proof_enabled` 设置丢失

**解决方案**: 通过修复问题 3 解决

---

## 打包文件结构

### 最终目录结构

```
VoxCap-Client-v1.0.0/
├── VoxCap.exe           # 主程序 (163 MB)
├── 启动.bat             # 智能启动脚本
├── 使用说明.txt         # 用户说明
├── assets/              # 资源文件
│   └── icon.ico         # 程序图标
├── config/              # 配置文件 (运行时生成)
│   ├── default_settings.json
│   ├── language.json
│   ├── cookies.json
│   ├── accounts.json
│   ├── recordings.json
│   ├── user_settings.json
│   ├── version.json
│   └── web_auth.json
├── locales/             # 语言文件
│   ├── zh_CN.json
│   └── en.json
├── tools/               # 外部工具
│   ├── ffmpeg/
│   │   └── bin/
│   │       └── ffmpeg.exe
│   └── node/
│       └── node.exe
└── _internal/           # PyInstaller 内部依赖
    └── (Python 运行时和依赖库)
```

---

## 关键修复总结

| 问题 | 文件 | 修复方式 |
|------|------|----------|
| 屏幕信息获取错误 | main.py | 添加空列表检查 |
| 语言配置未初始化 | config_manager.py | 添加 init_language_config() |
| 语言选项为空错误 | settings_view.py | 添加防御性检查 |
| 配置文件临时目录 | app/__init__.py | 使用 EXE 所在目录 |
| 字典键访问错误 | record_manager.py | 使用 .get() 方法 |
| 快手竖屏北京时间 | 上述修复综合 | 配置持久化 |

---

## 验证方法

### 1. 启动验证
```
双击 VoxCap.exe，应该正常启动，不报错
```

### 2. 配置持久化验证
```
1. 启动程序
2. 修改设置（如语言）
3. 关闭程序
4. 检查 config/user_settings.json 是否存在
5. 重新启动，设置应该保留
```

### 3. 功能验证
```
1. 录制快手竖屏直播
2. 检查生成的视频开头是否有北京时间
3. 检查音频是否正常
```

---

## 打包参数说明

| 参数 | 值 | 说明 |
|------|-----|------|
| --distpath | dist | 输出目录 |
| --product-name | VoxCap | 产品名称 |
| --debug-console | False | 不显示调试控制台 |
| --add-data | assets;assets | 打包资源目录 |
| --add-data | locales;locales | 打包语言目录 |
| --add-data | config;config | 打包配置目录 |
| --hidden-import | ... | 隐式导入模块 |

---

## 常见问题

### Q1: 为什么使用 --add-data "config;config"？
A: 确保 config 目录的默认文件被打包，这样首次启动时可以初始化配置。

### Q2: 为什么需要这么多 hidden-import？
A: Flet/PyInstaller 无法自动检测动态导入的模块，需要显式声明。

### Q3: 打包后体积这么大？
A: 因为包含了完整的 Python 运行时、FFmpeg、Node.js 和所有依赖库。

### Q4: 如何减小体积？
A: 可以考虑：
- 使用 UPX 压缩
- 排除不需要的模块
- 使用虚拟环境减少依赖

---

## 版本历史

### v1.0.0 (2026-02-10)
- 初始打包版本
- 修复所有运行时错误
- 配置文件持久化
- 快手竖屏北京时间支持

---

**最后更新**: 2026-02-10
**维护者**: VoxCap Team

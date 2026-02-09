# VoxCap - 直播监控取证系统 (Windows 版本)

> 基于 FFmpeg 和 StreamGet 的多平台直播流录制客户端，支持 40+ 国内外主流直播平台

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-Apache%202.0-yellow.svg)](./LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows-success.svg)](https://www.microsoft.com/windows)

---

## 📋 目录

- [系统要求](#系统要求)
- [功能特性](#功能特性)
- [快速开始](#快速开始)
- [核心功能](#核心功能)
  - [录制管理](#1-录制管理)
  - [外部音频合并](#2-外部音频合并)
  - [语音转文字](#3-语音转文字)
  - [互动取证](#4-互动取证)
- [项目结构](#项目结构)
- [技术栈](#技术栈)
- [支持的平台](#支持的平台)
- [配置说明](#配置说明)
- [更新日志](#更新日志)

---

## 系统要求

| 组件 | 要求 |
|------|------|
| **操作系统** | Windows 10/11 |
| **Python** | 3.10 或更高版本 |
| **FFmpeg** | 需要安装并配置环境变量 |
| **可选组件** | OBS Studio / Bandicam（音频录制）、Node.js（互动取证） |
| **语音转文字** | openai-whisper（首次使用自动安装，约 1.5GB 模型文件） |

---

## 功能特性

### 核心功能

- 🎥 **循环监控** - 实时监控直播间状态，开播即录
- ⏰ **定时任务** - 根据设定时间范围检查直播间状态
- 🎬 **多种输出格式** - 支持 ts、flv、mkv、mov、mp4、webm、mp3、m4a 等格式
- 🔄 **自动转码** - 录制完成后自动转码为 mp4 格式
- 🔔 **消息推送** - 支持直播状态推送，及时获取开播通知

### 高级功能

- 🔊 **外部音频合并** - 使用 OBS/Bandicam 录制高质量音频，自动合并到视频
- 🎤 **语音转文字** - 基于 Whisper AI 模型的音频转文字功能，支持全文搜索
- 🕵️ **互动取证** - 浏览器自动化录屏取证功能

---

## 快速开始

### 安装依赖

确保已安装 **Python 3.10** 或更高版本。

```bash
# 安装基础依赖
pip install -r requirements.txt

# 安装 Whisper（语音转文字功能）
pip install openai-whisper
```

**注意**：首次使用语音转文字功能时，程序会自动安装 Whisper。也可以预先手动安装。

### 配置环境

将 `.env.example` 复制并重命名为 `.env`：

```bash
copy .env.example .env
```

### 运行程序

```bash
python main.py
```

### FFmpeg 配置

如果程序提示缺少 FFmpeg，请访问 [FFmpeg 官方下载页面](https://ffmpeg.org/download.html)，下载预编译的 FFmpeg 可执行文件，并配置环境变量。

---

## 核心功能

### 1. 录制管理

```
┌─────────────────────────────────────────────────────────────────┐
│  📝 录制管理                                                    │
│                                                                 │
│  [搜索______________] [全部▼] [平台▼]      [+ 新增] [批量操作]   │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │ 📹 抖音A - 抖音中 (01:23:45)                               │ │
│  │    https://live.douyin.com/745964462470                   │ │
│  │    [▶] 停止] [🗑️删除] [⚙️编辑]                              │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │ 📹 主播B - 离线                                             │ │
│  │    https://www.huya.com/52333                               │ │
│  │    [▶] 启动监控 [🗑️删除] [⚙️编辑]                           │ │
│  └──────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

**特性**：
- ✅ 支持 40+ 直播平台
- ✅ 实时监控开播状态
- ✅ 批量启动/停止操作
- ✅ 分段录制防止文件过大
- ✅ 自定义录制质量和格式
- ✅ **音频自动录制** - FFmpeg 直接捕获直播流音频，无需额外配置

---

### 2. 外部音频合并（可选功能）

> **注意**：自 v1.1.1 起，FFmpeg 已支持直接录制直播流音频。此功能仅用于需要更高质量音频的场景。

#### 工作原理

```
┌─────────────────────┐         ┌─────────────────────┐
│   VoxCap            │         │   音频录制工具       │
│   (FFmpeg)          │         │   (OBS/Bandicam)    │
├─────────────────────┤         ├─────────────────────┤
│ 录制视频流           │         │ 录制系统音频         │
│ (含直播流音频)       │   +     │ (更高质量的系统音频)  │
│                     │         │                     │
│ 输出: 视频文件        │         │ 输出: 音频文件        │
│ (ts/mp4 - 含音频)    │         │ (wav/mp3)           │
└─────────────────────┘         └─────────────────────┘
            │                              │
            └──────────┬───────────────────┘
                       ▼
              ┌─────────────────┐
              │  自动合并引擎    │
              ├─────────────────┤
              │ FFmpeg 合并     │
              │ 视频 + 音频     │
              └─────────────────┘
                       │
                       ▼
              ┌─────────────────┐
              │ 最终输出文件     │
              │ (高质量音视频)   │
              └─────────────────┘
```

#### 配置步骤

1. **选择音频录制工具**
   - **OBS Studio**: 免费开源，推荐使用
   - **Bandicam**: 商业软件，音质优秀

2. **配置音频输出目录**

   在 `.env` 文件中设置：
   ```env
   # 音频录制工具的输出目录
   AUDIO_RECORD_OUTPUT_DIR=C:/Users/13170/Desktop/直播监控/audio_recordings
   ```

3. **启用自动合并**

   在 `.env` 文件中设置：
   ```env
   # 启用外部音频合并功能
   external_audio_merge_enabled=true
   ```

#### 使用流程

```
1. 启动 VoxCap，添加直播录制任务
2. 启动音频录制工具（OBS/Bandicam），配置为只录制音频
3. 两个工具同时录制：
   - VoxCap 录制视频流
   - 音频工具录制系统音频
4. 直播结束后，VoxCap 自动合并视频和音频
```

#### 工具脚本

| 脚本 | 功能 |
|------|------|
| `tools/audio_recorders/scripts/launch_obs_audio.bat` | 快速启动 OBS 音频录制模式 |
| `tools/audio_recorders/scripts/auto_name_audio.py` | 自动重命名音频文件匹配视频时间戳 |
| `tools/install_obs.bat` | OBS 安装助手 |

详细说明请参阅：`tools/audio_recorders/README.md`

---

### 3. 语音转文字

#### 功能概述

基于 OpenAI Whisper 模型的音频转文字功能，支持：
- 🎯 5 种模型大小选择（39MB - 3.0GB）
- 📝 自动生成 SRT 字幕格式
- 🔍 全文搜索功能
- 💾 多种导出格式（TXT、SRT）
- 🌍 多语言识别（支持中文、英文等 99 种语言）

#### 界面预览

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🎤 语音转文字                                       [导入音频] [刷新]  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  🔍 [搜索框________________] [筛选▼] [排序▼]        统计: 23 条记录   │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ 📄 抖音主播A_2026-01-25_16-30-45.mp4                         │ │
│  │    ✅ 已转写 | 01:23:45 | 1.2GB | Medium                      │ │
│  │    [👁️ 查看] [📋 复制] [🗑️ 删除]                               │ │
│  │    "今天给大家介绍一款非常好用的产品..."                      │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │ 📄 快手主播B_2026-01-25_14-15-30.mp4                         │ │
│  │    ✅ 已转写 | 00:45:12 | 850MB | Medium                       │ │
│  │    [👁️ 查看] [📋 复制] [🗑️ 删除]                               │ │
│  │    "欢迎来到我的直播间，今天要分享的是..."                      │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### Whisper 模型对比

| 模型 | 大小 | 速度 | 准确率 | 推荐场景 |
|------|------|------|--------|----------|
| **tiny** | 39MB | 最快 | 一般 | 快速预览 |
| **base** | 74MB | 快 | 中等 | 日常使用 |
| **small** | 244MB | 中等 | 良好 | 平衡选择 |
| **medium** | 1.5GB | 慢 | 很好 | **中文最佳** ⭐ |
| **large** | 3.0GB | 很慢 | 最佳 | 专业转录 |

#### 模型下载

Whisper 模型会在首次使用时自动下载到 `~/.cache/whisper/` 目录。

**手动下载（推荐）**：

如果网络环境不佳，可以预先下载模型文件：

| 模型 | 下载链接 |
|------|----------|
| **medium** | https://openaipublic.azureedge.net/main/whisper/models/345ae4da62f9b3d59415adc60127b97c714f32e89e936602e85993674d08dcb1/medium.pt |
| **large** | https://openaipublic.azureedge.net/main/whisper/models/81f7c96c852ee8fc832187b0132e569d6c3065a3252ed18e56effd0b6a13cedaf/large.pt |

下载后将文件放到 `C:\Users\你的用户名\.cache\whisper\` 目录即可。

#### 使用流程

```
1. 导航到"语音转文字"页面
2. 点击"导入音频"，选择音频文件
3. 选择 Whisper 模型（推荐 Medium）
4. 点击"开始转写"
5. 等待完成，查看结果！
```

---

### 4. 互动取证

#### 工作流程

```
1. 时间校准 → 录制北京时间 5 秒
2. 主体固证 → 跳转主播主页，录制账号信息 10 秒
3. 直播录制 → 进入直播间，持续录制直到下播
```

#### 音频录制方案

互动取证使用 **WASAPI Loopback** 技术录制系统音频：

| 特性 | 说明 |
|------|------|
| **录制内容** | ✅ 系统音频输出（直播声音、音乐）<br>❌ 不会录制麦克风输入（你说话的声音） |
| **技术原理** | 直接录制发送到扬声器的音频流 |
| **优势** | 无需虚拟声卡，自动检测 Loopback 设备 |
| **依赖** | PyAudioWPatch（自动安装） |

**注意**：此方案只录制直播平台播放的声音，不会录制你说话的声音或环境噪音。

#### 界面布局

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🕵️ 互动取证工作台                                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  【步骤1：扫码登录】                              【执行状态】 │
│  ┌────────────────────────────────────────┐  ┌──────────┐  │
│  │ 选择平台: ○抖音 ○快手                 │  │ □ 时间校准│  │
│  │  [启动扫码登录]  [退出登录]          │  │ □ 主页固证│  │
│  │  状态: 未登录/等待登录/已登录          │  │ □ 直播录制│  │
│  └────────────────────────────────────────┘  └──────────┘  │
│                                                                          │
│  【步骤2：配置信息】                              【实时日志】 │
│  ┌────────────────────────────────────────┐  ┌──────────┐  │
│  │ 直播间链接: [____________] *必填        │  │ [日志...] │  │
│  │ 主播主页:   [____________] 选填         │  │          │  │
│  └────────────────────────────────────────┘  └──────────┘  │
│                                                                          │
│  【步骤3：执行取证】                              【操作】    │
│  ┌────────────────────────────────────────┐  ┌──────────┐  │
│  │  [开始持续取证]  [停止录制]             │  │ [打开文件夹]│  │
│  └────────────────────────────────────────┘  └──────────┘  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

> 全程单一浏览器窗口、全屏录制、自动化执行

---

## 项目结构

```
VoxCap/
├── main.py                      # 程序入口，窗口初始化
├── app/
│   ├── app_manager.py           # 核心应用管理器
│   ├── core/
│   │   ├── config/              # 配置和语言管理
│   │   ├── media/               # FFmpeg 构建器（视频/音频格式）
│   │   ├── platforms/           # 直播平台处理器
│   │   ├── recording/           # 录制核心逻辑
│   │   │   ├── record_manager.py    # 录制任务管理
│   │   │   └── stream_manager.py    # 直播流处理
│   │   ├── transcription/       # 语音转文字模块 ✨
│   │   │   └── whisper_service.py    # Whisper 服务
│   │   └── interaction/         # 互动取证模块
│   ├── models/                  # 数据模型
│   │   ├── transcript/          # 转写记录模型 ✨
│   │   └── recording/           # 录制任务模型
│   ├── ui/
│   │   ├── views/               # 页面视图
│   │   │   ├── transcripts_view.py  # 语音转文字页面 ✨
│   │   │   ├── recordings_view.py  # 录制列表
│   │   │   ├── settings_view.py     # 设置页面
│   │   │   ├── home_view.py        # 主页
│   │   │   └── interaction/        # 互动取证
│   │   └── components/          # UI 组件
│   └── utils/                   # 工具函数
├── config/                      # 配置文件目录
├── locales/                     # 国际化语言文件
├── tools/                       # 外部工具和脚本
│   ├── audio_recorders/         # 音频录制工具配置 ✨
│   │   ├── scripts/
│   │   │   ├── launch_obs_audio.bat
│   │   │   ├── launch_bandicam_audio.bat
│   │   │   └── auto_name_audio.py
│   │   ├── OBS_config/           # OBS 配置说明
│   │   └── Bandicam_config/      # Bandicam 配置说明
│   ├── ffmpeg/                  # FFmpeg 可执行文件
│   └── node/                    # Node.js 运行时
├── downloads/                   # 默认录制文件保存目录
├── logs/                        # 日志文件目录
├── vendor/                      # 第三方依赖
├── .env                         # 环境配置文件
├── requirements.txt             # Python 依赖
├── LICENSE                      # Apache 2.0 许可证
└── README.md                    # 项目说明（本文件）
```

---

## 技术栈

| 组件 | 技术选型 | 说明 |
|------|----------|------|
| **前端框架** | Flet 0.27.6 | 基于 Flutter 的 Python UI 框架 |
| **核心依赖** | streamget >= 4.0.8 | 流媒体获取库 |
| **视频处理** | FFmpeg | 视频录制、转码、音视频合并 |
| **音频转文字** | OpenAI Whisper | 开源语音识别模型 |
| **音频录制** | OBS Studio / Bandicam | 高质量音频录制 |
| **浏览器自动化** | Playwright | 互动取证功能 |
| **Python 版本** | >= 3.10 | 运行环境 |
| **运行模式** | Windows 桌面端 | 目标平台 |
| **许可证** | Apache-2.0 | 开源许可证 |

---

## 支持的平台

### 国内平台（30+）

抖音、快手、虎牙、斗鱼、B站、小红书、YY、映客、Acfun、Blued、京东、淘宝、网易CC、千度热播、猫耳FM、Look直播、音播直播、酷狗直播、百度直播、微博直播、花椒直播、知乎直播、嗨秀直播、VV星球直播、17Live、浪Live、畅聊直播、飘飘直播、六间房直播、乐嗨直播、花猫直播、连接直播、咪咕直播、来秀直播

### 海外平台（10+）

TikTok、Twitch、PandaTV、Soop、Twitcasting、CHZZK、Shopee、Youtube、LiveMe、FlexTV(TTingLive)、PopkonTV、Bigo、WinkTV、Picarto、Faceit、ShowRoom

### 示例地址

```
抖音:
https://live.douyin.com/745964462470
https://live.douyin.com/yall1102

TikTok:
https://www.tiktok.com/@pearlgaga88/live

快手:
https://live.kuaishou.com/u/yall1102

虎牙:
https://www.huya.com/52333

斗鱼:
https://www.douyu.com/3637778

YY:
https://www.yy.com/22490906/22490906

B站:
https://live.bilibili.com/320
```

---

## 配置文件

### 环境配置 (`.env`)

| 配置项 | 说明 |
|--------|------|
| `platform` | 默认直播平台选择 |
| `port` | Web 服务端口 |
| `username` | 登录用户名 |
| `password` | 登录密码 |
| `audio_record_output_dir` | 音频录制输出目录 |
| `external_audio_merge_enabled` | 启用外部音频合并 |
| `whisper_model` | Whisper 模型选择（tiny/base/small/medium/large） |

### Whisper 配置

Whisper 模型文件存储位置：
- **Windows**: `C:\Users\你的用户名\.cache\whisper\`
- **环境变量**: `USERPROFILE\.cache\whisper`

首次使用时，Whisper 会自动下载模型。如需离线使用：
1. 从官方链接下载模型文件（见上方"模型下载"）
2. 将 `.pt` 文件放入缓存目录
3. 重启程序即可使用

### 用户配置 (`config/user_settings.json`)

| 配置项 | 说明 |
|--------|------|
| `save_path` | 录制文件保存路径 |
| `video_format` | 默认视频格式 |
| `record_quality` | 录制质量选择 |
| `convert_to_mp4` | 自动转 MP4 格式 |
| `time_proof_enabled` | 时间认证功能 |
| `forensic_mode` | 取证模式开关 |

---

## 主要类说明

| 类 | 文件位置 | 说明 |
|------|----------|------|
| **App** | `app/app_manager.py` | 应用主控制器，初始化所有管理器 |
| **RecordingManager** | `core/recording/record_manager.py` | 录制任务的核心管理器 |
| **LiveStreamRecorder** | `core/recording/stream_manager.py` | 单个直播流的录制器 |
| **WhisperService** | `core/transcription/whisper_service.py` | 语音转文字服务 ✨ |
| **TranscriptManager** | `models/transcript/transcript_model.py` | 转写记录管理器 ✨ |
| **InteractionManager** | `core/interaction/interaction_manager.py` | 浏览器会话和取证流程管理 |

---

## 更新日志

### v1.3.0 (2026-02-08) - 北京时间录制与自动转写 🕐🎤

**✨ 新增功能**：
- 🕐 **北京时间校准片头** - 录制开始时自动生成北京时间校准视频
- 📱 **自适应分辨率** - 根据原始视频分辨率自动匹配片头（手机竖屏/电脑横屏）
- 🎬 **无损视频合并** - 使用 FFmpeg concat 协议合并片头和主视频
- 🤖 **自动语音转写** - 录制完成后自动提取音频并触发 Whisper 转写
- ⚙️ **UI 设置优化** - 新增时间校准和自动转写设置组

**📝 新增设置**：
- `time_proof_enabled` - 启用北京时间校准录屏
- `time_proof_url` - 北京时间校准网址（默认：https://bjtime.org.cn）
- `time_proof_duration_seconds` - 校准录屏时长（默认：10秒）
- `time_proof_capture_fps` - 校准录屏帧率（默认：30）
- `auto_transcribe_after_record` - 录制完成后自动转写
- `whisper_model` - Whisper 模型选择（默认：medium）

**📁 文件变更**：
- 新增：`app/core/media/intro_manager.py` - 片头管理器
- 修改：`app/core/recording/stream_manager.py` - 集成片头预生成和自动转写
- 修改：`app/ui/views/settings_view.py` - 添加新设置 UI
- 修改：`config/default_settings.json` - 添加默认配置
- 修改：`locales/zh_CN.json` - 添加中文翻译

---

### v1.2.0 (2026-01-30) - 屏幕录制与音视频同步优化 🎥

**✨ 新增功能**：
- 🖥️ **屏幕录制功能** - 支持显示器/窗口/区域三种录制模式
- 🎬 **取证录制模式** - 自动时间证明片头 + 主录制 + 取证元数据
- ⌨️ **全局快捷键** - `Ctrl+Shift+R` 开始/停止、`Ctrl+Shift+S` 停止、`Ctrl+Shift+M` 标记直播开始
- 🔔 **系统通知** - Windows Toast 通知录制状态

**🐛 Bug 修复**：
- 🔧 **音视频同步优化** - 修复直播取证音频启动时机问题
  - 检测视频播放器加载状态
  - 额外等待 3-5 秒确保音频流开始
  - 避免录制页面跳转时的无关声音
- 🔧 **竖屏视频合并** - 修复手机竖屏直播录制合成问题
  - 添加显式流映射 (`-map 0:v:0 -map 1:a:0?`)
  - 添加元数据保护 (`-movflags +faststart`)
  - 支持横屏和竖屏视频正确合并

**📝 文件变更**：
- 新增：`app/core/screen_recorder.py` - 屏幕录制核心模块
- 新增：`app/ui/views/screen_recording_view.py` - 屏幕录制UI
- 修改：`app/core/interaction/runner.py` - 优化音频启动时机
- 修改：`app/core/media/audio_merger.py` - 改进音视频合并逻辑
- 修改：`app/core/window_recorder.py` - 改进音视频合并逻辑
- 修改：`app/core/wgc_recorder.py` - 改进音视频合并逻辑

**快捷键说明**：
- `Ctrl+Shift+R` - 开始/停止屏幕录制
- `Ctrl+Shift+S` - 停止录制
- `Ctrl+Shift+M` - 标记直播开始（取证录制，音频从此时开始同步）

---

### v1.1.4 (2026-01-27) - 系统化调试修复

**改进**：
- 🎨 优化 UI 设计，采用 Win11 风格
- 🌍 完善多语言支持（中文/英文）
- 📝 完善 OBS 音频录制工具配置
- 🔧 修复音频合并配置字段名不一致问题

**文件变更**：
- 新增：`app/core/transcription/` - 语音转文字模块
- 新增：`app/models/transcript/` - 转写数据模型
- 新增：`app/ui/views/transcripts_view.py` - 转文字理页面
- 新增：`tools/audio_recorders/` - 音频录制工具目录
- 更新：`main.py` - 添加 `/transcripts` 路由
- 更新：`config/default_settings.json` - 添加相关配置项
- 更新：`locales/zh_CN.json` 和 `locales/en.json` - 添加翻译

---

### v1.1.1 (2026-01-27)

**修复**：
- 🔧 **FFmpeg 音频录制修复** - 修复直播流录制无音频问题
  - 使用显式流映射 (`-map 0:v -map 0:a`) 替代通用映射 (`-map 0`)
  - 确保 FFmpeg 正确捕获视频和音频流
  - 适用于所有视频格式：TS、MP4、FLV、MKV、MOV
  - **技术细节**：修改了 `app/core/media/ffmpeg_builders/video/` 目录下所有格式构建器

### v1.1.0 (2026-01-25)

**新增功能**：
- ✨ **语音转文字** - 集成 OpenAI Whisper 模型，支持音频转文字和全文搜索
- ✨ **外部音频合并** - 支持 OBS/Bandicam 录制音频，自动合并到视频

**改进**：
- 🎨 优化 UI 设计，采用 Win11 风格
- 🌍 完善多语言支持（中文/英文）
- 📝 完善 OBS 音频录制工具配置
- 🔧 修复音频合并配置字段名不一致问题

**文件变更**：
- 新增：`app/core/transcription/` - 语音转文字模块
- 新增：`app/models/transcript/` - 转写数据模型
- 新增：`app/ui/views/transcripts_view.py` - 转文字理页面
- 新增：`tools/audio_recorders/` - 音频录制工具目录
- 更新：`main.py` - 添加 `/transcripts` 路由
- 更新：`config/default_settings.json` - 添加相关配置项
- 更新：`locales/zh_CN.json` 和 `locales/en.json` - 添加翻译

---

### v1.0.0 (Windows 版)

- 清理项目，移除 Mac 和 Linux 相关文件
- 专注于 Windows 桌面端运行
- 保留核心录制和互动取证功能

---

## 许可证

本项目在 Apache License 2.0 下发布。有关详情，请参阅 [LICENSE](./LICENSE) 文件。

---

## 特别感谢

特别感谢以下开源项目和技术的支持：

- [flet](https://github.com/flet-dev/flet) - Python UI 框架
- [FFmpeg](https://ffmpeg.org) - 视频处理工具
- [streamget](https://github.com/ihmily/streamget) - 流媒体获取库
- [openai/whisper](https://github.com/openai/whisper) - 语音识别模型

---

## 授权系统说明

### 设备码和激活码机制

VoxCap 使用基于 Ed25519 数字签名的授权系统，确保软件只能在授权设备上使用。

#### 设备码生成

设备码是根据设备硬件信息生成的唯一标识符：

```python
def get_device_code() -> str:
    system = platform.system().lower()      # 获取操作系统类型
    fingerprint = get_device_fingerprint()  # 获取设备指纹
    raw = f"{system}:{fingerprint}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest().upper()
```

**设备指纹来源**：
- **Windows**: 读取注册表 `HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Cryptography` 中的 `MachineGuid`
- **macOS**: 使用 `ioreg` 获取 `IOPlatformUUID`
- **回退方案**: 使用 MAC 地址或主机名

**最终设备码**: 64 字符的十六进制 SHA256 哈希值（大写）

#### 激活码生成流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                     授权服务器（工具）                                │
├─────────────────────────────────────────────────────────────────────┤
│  1. 用户提供设备码（从 VoxCap 设置页面复制）                          │
│  2. 选择有效期（30天/90天/365天/永久）                               │
│  3. 使用私钥签名                                                     │
│     - payload = {                                                   │
│         "app_id": "voxcap",                                         │
│         "license_id": UUID,                                         │
│         "device": "设备码（SHA256哈希）",                            │
│         "expires_at": 过期时间戳,                                    │
│         "features": ["recording"]                                   │
│       }                                                             │
│     - signature = Ed25519.sign(canonical_json(payload))             │
│  4. Base64 编码生成激活码                                            │
│     激活码 = Base64(JSON {payload, signature})                      │
└─────────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│                     VoxCap 客户端                                    │
├─────────────────────────────────────────────────────────────────────┤
│  1. 用户粘贴激活码                                                   │
│  2. 解析激活码获取 payload 和 signature                              │
│  3. 验证签名                                                         │
│     - 使用内置公钥验证 Ed25519 签名                                  │
│     - 检查 app_id == "voxcap"                                       │
│     - 检查 device == 本地设备码                                      │
│     - 检查 expires_at > 当前时间                                     │
│  4. 验证通过 → 保存到 ~/.voxcap/license.json                         │
└─────────────────────────────────────────────────────────────────────┘
```

#### 授权状态

| 状态 | 说明 | 可以录制 |
|------|------|---------|
| `ACTIVE` | 激活码有效且未过期 | ✅ |
| `TRIAL` | 试用期内（需要设置环境变量 `VOXCAP_TRIAL_DAYS`） | ✅ |
| `EXPIRED` | 激活码已过期 | ❌ |
| `INVALID` | 激活码无效或签名错误 | ❌ |
| `CLOCK_TAMPER` | 系统时间被倒拨 | ❌ |
| `NONE` | 未激活 | ❌ |

#### 各状态详细说明

**ACTIVE - 已激活**
- 激活码有效且未过期
- 所有功能正常可用
- 显示过期日期

**TRIAL - 试用模式**
- 通过设置环境变量 `VOXCAP_TRIAL_DAYS` 启用
- 例如：`set VOXCAP_TRIAL_DAYS=7` 启用 7 天试用期
- 首次启动时自动开始计时
- 试用结束后需要激活

**EXPIRED - 已过期**
- 激活码的有效期已过
- 解决方法：联系管理员获取新的激活码

**INVALID - 无效激活码**
- 激活码签名验证失败（可能被篡改）
- 激活码格式错误
- 解决方法：重新复制激活码或联系管理员

**CLOCK_TAMPER - 时间异常**
- 检测到系统时间被倒拨
- 系统容忍 24 小时时差（防止时区变更误判）
- 解决方法：校准系统时间

**NONE - 未激活**
- 尚未输入激活码
- 解决方法：在设置页面输入激活码

#### 密钥管理

**密钥对生成**：
- 使用 Ed25519 算法生成密钥对
- 私钥用于签发授权，公钥嵌入客户端验证

**私钥加密存储**：
- 使用 Fernet 对称加密（AES-128-CBC）
- 密码派生使用 PBKDF2-HMAC-SHA256（100,000 次迭代）
- 配置存储在 `~/.voxcap_license_generator.json`
- 支持密码保护私钥访问

#### 安全特性

1. **Ed25519 签名**: 防止激活码被篡改
2. **设备绑定**: 激活码只能在特定设备使用
3. **时间验证**: 防止时间倒拨攻击（容忍 24 小时时差）
4. **私钥加密**: 使用 Fernet + PBKDF2 保护私钥
5. **公钥嵌入**: 客户端只包含公钥，无法伪造激活码

#### 相关文件

| 文件 | 作用 |
|------|------|
| `app/licensing/device_fingerprint.py` | 设备码生成 |
| `app/licensing/license_manager.py` | 授权验证管理器 |
| `tools/license_core.py` | 授权核心逻辑 |
| `tools/key_storage.py` | 私钥加密存储 |
| `tools/license_generator.py` | Win11 风格授权码生成器 GUI |

#### 使用授权码生成工具

```bash
# 启动授权码生成器
python tools/license_generator.py
```

功能：
- 生成新的 Ed25519 密钥对
- 加密存储私钥（密码保护）
- 输入设备码生成激活码
- 一键复制或保存激活码

---

## 文档索引

- [OBS 音频录制工具说明](tools/audio_recorders/README.md)
- [音频录制技术方案](docs/audio_recording.md) - 互动取证音频录制原理
- [互动取证操作指南](docs/interaction_recording_guide.md) - 互动取证使用说明
- [授权系统技术文档](docs/license_system.md) - 设备码和激活码详细说明
- [设置功能详细说明](docs/settings_guide.md) - 每个设置项的使用方法和实现逻辑
- [更新日志](CHANGELOG.md)

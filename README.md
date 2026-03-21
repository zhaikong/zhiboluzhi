# VoxCap

VoxCap 是一个桌面端直播录制客户端，核心能力是稳定录制直播视频（重点抖音、快手），并在录制开始时可选生成“北京时间校准片头”，方便后续对齐取证时间。

说明：

- Windows 10/11 为主交付平台
- macOS 当前用于联调与排障（已提供可运行版本）
- 互动取证工作台、外部音频合并（OBS/Bandicam）已在 2026-03-21 确认不做，并从文档/配置中移除

## 系统要求

- Python 3.10+
- FFmpeg
- Node.js: 用于 JS 运行时（`PyExecJS` / `streamget` 相关签名能力）
  - Windows 版在 `tools/node/` 内置便携 Node
  - macOS 可使用系统 Node（或自行放置到可执行目录旁的 `tools/node/`）
- 可选：Playwright（仅用于“北京时间校准片头”录制网页）
- 可选：Whisper（本地语音转写）

## Win/Mac 文件夹区分

项目已按平台目录分开，便于管理与后续升级：

- `platforms/Win版/`: Windows 构建与验包入口
- `platforms/Mac版/`: macOS 环境准备、运行与打包入口
- `dist/Mac版/`: 当前 macOS 构建产物目录
- `release/Mac版/`: 当前 macOS 发布产物目录
- `release/VoxCap_v1.3.1_Windows_20260215_221040/`: 历史 Windows 交付包（保留）

## 本地开发启动

```bash
pip install -r requirements.txt
python main.py
```

macOS 推荐使用脚本：

```bash
./platforms/Mac版/setup_macos_dev.sh
./platforms/Mac版/run_macos_dev.sh
```

## 授权码生成器（核心工具子项目）

授权码生成器目录为 `授权码生成器/`，用于签发软件激活码与授权文件；客户端侧授权逻辑在 `app/licensing/`。

常用入口：

- `授权码生成器/`: 独立工具项目（建议长期保留）
- `tools/license_generator.py`: 主仓库内的授权码生成 GUI（若你当前交付流程使用它）

## 文档索引

- `docs/00_文档目录.md`
- `docs/01_项目文档/项目目录说明.md`
- `docs/01_项目文档/PACKAGING_GUIDE.md`
- `docs/01_项目文档/MAC_DEV_GUIDE.md`
- `docs/01_项目文档/MAC_BUILD_GUIDE.md`
- `docs/01_项目文档/settings_guide.md`
- `docs/02_技术指南/recording_core_flow_baseline.md`
- `docs/02_技术指南/日志设计说明.md`
- `docs/03_问题排查/RECORDING_ERROR_GUIDE.md`

## 更新日志

详见：`CHANGELOG更新日志.md`


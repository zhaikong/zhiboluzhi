# macOS 本地运行指南

## 适用场景

这份指南用于在 macOS 上启动 VoxCap 的开发/排障版本，方便直接复现启动问题、查看日志并做本机调试。

当前定位不是“完整替代 Windows 生产版”，而是：

- 在 Mac 上直接启动桌面版
- 验证启动链路是否正常
- 复现首页、配置、录制链路中的报错
- 为后续跨平台解耦和稳定性改造提供本机调试入口

## 已处理的兼容点

- `requirements.txt` 已改为可跨平台安装，Windows 专属依赖只会在 Windows 安装
- 增加了 `platforms/Mac版/setup_macos_dev.sh`
- 增加了 `platforms/Mac版/run_macos_dev.sh`
- 增加了可双击启动的 `启动.command`

## 推荐启动方式

### 一次性准备环境

```bash
./platforms/Mac版/setup_macos_dev.sh
```

脚本会自动完成：

- 选择本机可用的 Python 3.10+
- 创建 `.venv-mac`
- 安装 `requirements.txt`
- 尝试安装 Playwright Chromium

### 日常启动

```bash
./platforms/Mac版/run_macos_dev.sh
```

或者直接双击根目录的：

```text
启动.command
```

## 当前验证结果

在当前开发机上，以下启动链路已经通过：

- `Python 3.11` 虚拟环境创建成功
- 依赖安装成功
- `python -c 'import main'` 通过
- `python main.py` 桌面模式可启动
- 启动阶段能正确识别本地 `FFmpeg` 和 `Node.js`（用于 `PyExecJS/streamget` 的 JS 签名能力）

## 注意事项

### 1. 当前仍然是 Windows-first 项目

以下能力在 macOS 上仍需继续验证或后续补强：

- 长时间录制稳定性
- 抖音/快手专项兼容性
- 录制完成后的转码、脚本、转写链路
- 打包为正式 macOS 安装包

### 2. 北京时间校准片头依赖 Playwright（可选）

如果 Chromium 浏览器安装失败，应用仍可启动，但“北京时间校准片头”相关功能可能不可用。

## 后续建议

为了让 macOS 调试更稳定，后续建议继续推进：

1. 进一步收窄 `App` 注入到录制核心的依赖面
2. 将录制后处理拆成独立服务
3. 为录制主链路增加更清晰的错误中心和恢复机制

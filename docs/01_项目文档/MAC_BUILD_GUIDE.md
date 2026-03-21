# macOS 打包指南

## 目标

生成一个可直接在 macOS 上测试的 VoxCap 桌面应用包，用于功能联调、启动排障和录制链路验证。

当前产物定位是：

- `测试版 macOS App`
- 优先保证功能联调
- 不等同于正式签名发布版

## 构建前提

- macOS
- 已准备 Python 3.11 虚拟环境
- 已执行过 `./platforms/Mac版/setup_macos_dev.sh`

## 构建命令

```bash
./platforms/Mac版/build_macos_app.sh
```

## 产物位置

- App: `dist/Mac版/VoxCap-macOS.app`
- 压缩包: `release/Mac版/VoxCap-macOS-dev.zip`

## 当前设计说明

- 使用 `voxcap_macos.spec` 单独打包，不影响 Windows 的 `voxcap.spec`
- 使用项目内已有的 `Appicon.icns`
- 保留 `assets / config / locales / vendor`
- 录制、转写、平台处理等核心代码与 Windows 版本保持同源

## 注意事项

### 1. 这是测试版应用

当前默认用于本机测试和兼容性验证，不包含正式签名与 notarization。

### 2. FFmpeg / Node.js

现阶段 macOS 版本优先使用系统可用的 `ffmpeg` 和 `node`。

### 3. 配置迁移

如果原配置中存在 Windows 风格路径，应用启动时会尝试自动迁移到当前平台可写目录，避免录制保存路径失效。

# 平台分层说明

VoxCap 采用“共享核心代码 + 平台独立入口”的目录策略：

- `app/`、`main.py`：Win/Mac 共用核心代码
- `platforms/Win版/`：Windows 构建与发布入口
- `platforms/Mac版/`：macOS 开发、构建与测试入口
- `dist/Win版/`、`release/Win版/`：Windows 产物
- `dist/Mac版/`、`release/Mac版/`：macOS 产物

这样可以做到：

- 平台文件分开管理
- 共享录制/转写/平台适配核心逻辑
- 后续 Win 和 Mac 可独立构建、独立排障、独立发版

当前命名约定：

- Windows 发布文件统一使用 `VoxCap-Windows-*`
- macOS 应用与压缩包统一使用 `VoxCap-macOS*`

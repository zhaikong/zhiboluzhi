# LangBoCat Windows 打包工具目录

此目录用于存放 Windows 打包所需的外部工具。

## 目录结构

```
tools/
├── ffmpeg/          # FFmpeg 视频处理工具
│   ├── ffmpeg.exe
│   ├── ffprobe.exe
│   └── ffplay.exe
├── node/            # Node.js 运行时
│   ├── node.exe
│   └── ...
└── playwright/      # Playwright Chromium 浏览器 (可选)
    └── chromium-xxx/
```

## 下载地址

### FFmpeg
- 下载: https://github.com/BtbN/FFmpeg-Builds/releases
- 选择: `ffmpeg-master-latest-win64-gpl.zip`
- 解压后将 `bin` 目录下的文件复制到 `tools/ffmpeg/`

### Node.js
- 下载: https://nodejs.org/en/download/
- 选择: Windows Binary (.zip) 64-bit
- 解压后将所有文件复制到 `tools/node/`

### Playwright 浏览器 (可选，用于时间证明功能)
```powershell
pip install playwright
playwright install chromium
xcopy /E /I "%LOCALAPPDATA%\ms-playwright" "tools\playwright"
```

## 注意事项

- 这些工具仅在 Windows 打包时需要
- macOS 版本通过 Homebrew 安装 FFmpeg
- 请确保下载的是 Windows 64-bit 版本

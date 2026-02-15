# 录制错误分析指南

## 泻统概述

本系统为 VoxCap 直播录制应用提供了详细的错误诊断和故障排除功能。当录制过程中出现错误时，系统会捕获并存储详细的错误信息，帮助用户快速定位和解决问题。

---

## 错误类型

系统将录制错误分为以下几大类：

### 1. 直播流检测错误 (100-199)
这些错误发生在尝试获取直播流信息时。

| 错误代码 | 错误类型 | 描述 |
|---------|---------|------|
| `STREAM_FETCH_FAILED` | 无法获取直播流信息 | 系统无法从平台获取直播流数据 |
| `STREAM_OFFLINE` | 主播未开播 | 直播流当前不可用 |
| `STREAM_URL_INVALID` | URL格式无效 | 直播间地址格式不正确 |
| `STREAM_NOT_SUPPORTED` | 平台不支持 | 当前不支持该平台的录制 |
| `STREAM_API_ERROR` | 平台API错误 | 平台接口返回错误 |
| `STREAM_RATE_LIMITED` | 请求被限流 | 平台限制了请求频率 |
| `STREAM_AUTH_REQUIRED` | 需要认证 | 需要登录或Cookie才能访问 |
| `STREAM_GEO_BLOCKED` | 地区限制 | 直播间有地区访问限制 |

### 2. FFmpeg错误 (200-299)
这些错误与FFmpeg录制进程相关。

| 错误代码 | 错误类型 | 描述 |
|---------|---------|------|
| `FFMPEG_NOT_INSTALLED` | FFmpeg未安装 | 系统找不到FFmpeg |
| `FFMPEG_START_FAILED` | FFmpeg启动失败 | FFmpeg无法启动 |
| `FFMPEG_PROCESS_ERROR` | FFmpeg进程错误 | FFmpeg运行过程中出错 |
| `FFMPEG_INVALID_PARAMS` | FFmpeg参数无效 | 命令参数配置错误 |
| `FFMPEG_CODEC_ERROR` | 编解码器错误 | 不支持的编解码格式 |
| `FFMPEG_NETWORK_ERROR` | FFmpeg网络错误 | FFmpeg无法连接到流服务器 |

### 3. 直接下载错误 (300-399)
这些错误发生在直接下载FLV流时。

| 错误代码 | 错误类型 | 描述 |
|---------|---------|------|
| `DIRECT_DOWNLOAD_FAILED` | 直接下载失败 | FLV流下载失败 |
| `DIRECT_DOWNLOAD_HTTP_ERROR` | HTTP错误 | 服务器返回HTTP错误 |
| `DIRECT_DOWNLOAD_TIMEOUT` | 下载超时 | 连接超时 |

### 4. 快速录制错误 (400-499)
这些错误发生在录制启动后快速失败时。

| 错误代码 | 错误类型 | 描述 |
|---------|---------|------|
| `QUICK_RECORDING_FAILED` | 快速录制失败 | 录制在25秒内失败 |
| `QUICK_RECORDING_INTERRUPTED` | 录制被中断 | 启动过程被中断 |

### 5. 系统错误 (500-599)
这些错误与系统环境相关。

| 错误代码 | 错误类型 | 描述 |
|---------|---------|------|
| `DISK_SPACE_INSUFFICIENT` | 磁盘空间不足 | 没有足够的存储空间 |
| `OUTPUT_DIRECTORY_ERROR` | 输出目录错误 | 无法写入输出目录 |
| `PERMISSION_DENIED` | 权限不足 | 缺少必要的文件权限 |
| `NETWORK_CONNECTION_ERROR` | 网络连接错误 | 无法建立网络连接 |
| `PROXY_ERROR` | 代理错误 | 代理配置问题 |

---

## 错误信息结构

每个错误都包含以下详细信息：

```python
{
    "error_type": "STREAM_FETCH_FAILED",    # 错误类型
    "message": "无法获取直播流信息",          # 用户友好的错误消息
    "technical_details": "...",              # 技术详情
    "troubleshooting_hint": "请检查...",     # 故障排除建议
    "context": {                             # 上下文信息
        "url": "https://...",
        "platform": "douyin"
    },
    "timestamp": "2024-01-01T12:00:00"      # 错误时间
}
```

---

## 故障排除流程

当遇到"录制错误"时，请按以下步骤排查：

### 第一步：查看错误详情

1. 点击录制卡片上的信息按钮
2. 在弹出的对话框中查看详细的错误信息
3. 注意错误类型和故障排除建议

### 第二步：根据错误类型处理

#### 直播流检测错误

**STREAM_FETCH_FAILED** (无法获取直播流信息)
- 检查直播间地址是否正确
- 确认主播是否正在开播
- 尝试在浏览器中打开直播间
- 检查网络连接

**STREAM_OFFLINE** (主播未开播)
- 确认主播是否正在直播
- 等待主播开播后重试

**STREAM_URL_INVALID** (URL格式无效)
- 检查URL格式是否完整（包含 https://）
- 从直播间页面复制完整链接

**STREAM_NOT_SUPPORTED** (平台不支持)
- 当前版本不支持该平台
- 联系开发者添加支持

**STREAM_API_ERROR** (平台API错误)
- 可能是平台限流或维护
- 稍后重试

**STREAM_RATE_LIMITED** (请求被限流)
- 减少检测频率
- 增加循环时间间隔

**STREAM_AUTH_REQUIRED** (需要认证)
- 在设置中配置平台Cookie
- 确保Cookie有效

**STREAM_GEO_BLOCKED** (地区限制)
- 该直播间可能在您的地区无法访问
- 尝试配置代理

#### FFmpeg错误

**FFMPEG_NOT_INSTALLED** (FFmpeg未安装)
- 下载并安装FFmpeg
- 确保FFmpeg在系统PATH中
- 运行 `ffmpeg -version` 验证

**FFMPEG_START_FAILED** (FFmpeg启动失败)
- 检查FFmpeg安装
- 验证命令参数
- 检查输出目录权限

**FFMPEG_PROCESS_ERROR** (FFmpeg进程错误)
- 流地址可能失效
- 检查网络连接
- 尝试重新开始录制

#### 系统错误

**DISK_SPACE_INSUFFICIENT** (磁盘空间不足)
- 清理磁盘空间
- 更改录制保存路径
- 删除不需要的文件

**OUTPUT_DIRECTORY_ERROR** (输出目录错误)
- 检查目录是否存在
- 验证写入权限
- 尝试使用默认路径

**PERMISSION_DENIED** (权限不足)
- 以管理员身份运行
- 检查文件夹权限
- 更改保存路径

---

## 错误日志位置

详细的错误日志位于：
- **Windows**: `工具/日志` 目录
- **默认路径**: 应用目录下的 `logs` 文件夹

在日志中搜索以下关键字可以快速定位问题：
- `Recording error`
- `Failed to start FFmpeg`
- `Fetch stream data failed`
- `FFmpeg Stderr Output`

---

## 系统检查工具

系统提供了自动检查功能：

### FFmpeg检查
- 自动检测FFmpeg是否安装
- 显示FFmpeg版本和路径
- 提供安装建议

### 磁盘空间检查
- 检测可用磁盘空间
- 显示剩余空间（GB）
- 在空间不足时发出警告

---

## 常见问题解答

**Q: 为什么一直显示"录制错误"？**

A: 最常见的原因是：
1. 直播未开播或URL错误
2. FFmpeg未安装
3. 网络连接问题

请查看详细错误信息以确定具体原因。

**Q: 错误详情中显示"平台接口错误"，怎么办？**

A: 这通常是暂时的：
1. 等待几分钟后重试
2. 检查平台是否有访问限制
3. 如果持续出现，可能需要配置Cookie

**Q: 录制刚开始就失败，显示"快速录制失败"？**

A: 可能原因：
1. 流地址在检测后很快失效
2. 网络不稳定
3. 直播间实际上未开播

**Q: 如何查看详细的技术日志？**

A:
1. 打开日志目录
2. 找到最新的日志文件
3. 搜索错误时间戳或录制任务ID

---

## 开发者参考

### 添加新的错误类型

在 `recording_error_model.py` 中添加新的错误类型：

```python
class RecordingErrorType(Enum):
    YOUR_NEW_ERROR = "YOUR_NEW_ERROR"
```

然后添加对应的工厂方法：

```python
@classmethod
def create_your_new_error(cls, context: str) -> "RecordingErrorDetail":
    return cls(
        error_type=RecordingErrorType.YOUR_NEW_ERROR,
        message="错误描述",
        technical_details=f"Details: {context}",
        troubleshooting_hint="解决建议",
        context={"context": context}
    )
```

### 设置录制错误

在代码中使用：

```python
from ...models.recording.recording_error_model import RecordingErrorDetail

# 设置错误
error_detail = RecordingErrorDetail.create_stream_fetch_failed(
    url=self.live_url,
    platform=self.platform_key
)
self.set_recording_error(error_detail)
```

---

## 版本历史

- **v1.0** - 初始版本
  - 添加了详细的错误类型分类
  - 实现了错误详情存储和显示
  - 添加了故障排除建议
  - 实现了系统自动检查功能

---

## 联系支持

如果问题持续存在：
1. 收集详细的错误信息
2. 复制技术日志
3. 通过GitHub Issues报告问题

---

*最后更新: 2024*

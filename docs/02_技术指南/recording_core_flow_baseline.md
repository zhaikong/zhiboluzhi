# 录制核心流程基线

## 目的

这份文档用于固定 VoxCap 当前录制主链路的稳定基线，避免后续在做抖音/快手专项治理、断电恢复、存储治理、本地 ASR 接入时，把已经完成的解耦成果再次打散。

这不是理想化设计稿，而是基于当前代码的实际实现整理出的维护基线。后续只要录制核心发生结构性变化，都应该先更新这份文档，再改实现。

## 当前边界

第二阶段已经完成第一步解耦：

- `RecordingManager` 负责录制任务集合、监控调度、状态切换、持久化入口。
- `LiveStreamRecorder` 负责单任务录制执行、FFmpeg/直下、转码、片头合成、自定义脚本和转写触发。
- `RecordingRuntime` 负责把录制核心动作映射到桌面 UI 或 headless 环境。
- `Flet` 现在是壳层，不再是录制核心直接依赖的运行时。

对应实现位置：

- `app/core/recording/record_manager.py`
- `app/core/recording/stream_manager.py`
- `app/core/recording/recording_runtime.py`
- `app/models/recording/recording_model.py`
- `app/models/recording/recording_status_model.py`

## 核心组件职责

### 1. RecordingManager

负责“任务级调度”，不负责具体录制进程细节。

关键职责：

- 加载、保存、删除录制任务
- 启停单个或批量监控
- 周期性检查直播状态
- 根据调度条件决定是否进入录制
- 管理 `active_recorders`
- 统一更新任务状态并触发 runtime 同步
- 做磁盘空间检查和基础资源清理

它应该继续保留为“编排器”，不要再回退成 UI 控制器。

### 2. LiveStreamRecorder

负责“单任务执行链路”，当前包含：

- 拉取平台直播流信息
- 构造输出目录和文件名
- 选择 FFmpeg 录制或 FLV 直接下载
- 管理录制停止与回收
- 录制完成后的转码、片头合成、脚本执行、自动转写

后续这部分还会继续拆分，但在当前阶段，它仍然是单任务录制的总协调者。

### 3. RecordingRuntime

这是录制核心和外层宿主之间的唯一桥接层。

- `NullRecordingRuntime`：无界面、安全 no-op、支持后台调度
- `FletRecordingRuntime`：桥接 `page.run_task`、录制卡片、通知、筛选区刷新

后续如果要接本地常驻服务、CLI 或云控 agent，优先新增 runtime 或 service adapter，不要把 Flet 调用重新写回 `record_manager.py` / `stream_manager.py`。

### 4. BackgroundService

负责应用退出或前台不可继续持有事件循环时的后台收尾任务，目前主要承担：

- 转码
- 同步脚本执行
- 消息推送同步版本

它是“兜底后台执行器”，不是主调度中心。

## 录制主流程

```mermaid
flowchart TD
    A["用户启用监控"] --> B["RecordingManager.start_monitor_recording"]
    B --> C["状态置为 STATUS_CHECKING"]
    C --> D["check_if_live"]
    D --> E{"是否在计划时间内"}
    E -- 否 --> F["NOT_IN_SCHEDULED_CHECK"]
    E -- 是 --> G["fetch_stream"]
    G --> H{"stream_info.is_live"}
    H -- 否 --> I["MONITORING / 更新标题"]
    H -- 是 --> J["PREPARING_RECORDING"]
    J --> K["start_update 标记 is_recording"]
    K --> L["LiveStreamRecorder.start_recording"]
    L --> M{"直下还是 FFmpeg"}
    M -- 直下 --> N["start_direct_download"]
    M -- FFmpeg --> O["start_ffmpeg"]
    N --> P["录制结束/停止"]
    O --> P
    P --> Q["recheck_live_status"]
    Q --> R["转码 / 片头 / 脚本 / 自动转写"]
    R --> S["回到 MONITORING 或 STOPPED_MONITORING"]
```

## 关键状态流转

当前以 `RecordingStatus` 为准，建议按下面的业务语义理解：

| 状态 | 含义 | 触发点 |
| --- | --- | --- |
| `STATUS_CHECKING` | 正在检测直播状态 | 启动监控、周期检查 |
| `NOT_IN_SCHEDULED_CHECK` | 不在计划检测时间窗内 | 定时录制不满足时间条件 |
| `MONITORING` | 正常监控中，当前未录制 | 未开播、录制结束后继续监控 |
| `PREPARING_RECORDING` | 已确认开播，准备启动录制 | `check_if_live` 确认直播中 |
| `RECORDING` | 正在录制 | FFmpeg 或直下成功进入执行循环 |
| `RECORDING_ERROR` | 录制失败 | FFmpeg 启动/执行失败、快速失败且复检仍判定异常 |
| `LIVE_STATUS_CHECK_ERROR` | 检查直播状态失败 | 拉流信息失败 |
| `STOPPED_MONITORING` | 已停止监控 | 用户手动停监控或停录制且不再监控 |
| `NOT_RECORDING_SPACE` | 因磁盘阈值禁录 | 磁盘剩余空间低于阈值 |
| `LIVE_BROADCASTING` | 只通知不录制的直播中状态 | `only_notify_no_record=True` |

### 当前稳定约束

- `recording.is_recording=True` 只能由 `start_update()` 设置。
- 停止录制统一走 `RecordingManager.stop_recording()` 或录制器内部收尾，不要直接改 `is_recording=False` 后跳过回收。
- `recording.monitor_status` 决定收尾后是回到 `MONITORING` 还是 `STOPPED_MONITORING`。
- `active_recorders` 是判断任务是否仍被执行器持有的事实来源之一，录制器退出时必须清理。

## 主链路拆解

### A. 监控启动

入口：

- `start_monitor_recording()`
- `start_monitor_recordings()`

主要动作：

- 设置 `monitor_status=True`
- 状态切换到 `STATUS_CHECKING`
- 触发 `check_if_live()`
- 异步持久化任务列表

### B. 周期检查

入口：

- `setup_periodic_live_check()`
- `check_all_live_status()`

主要动作：

- 按检测间隔轮询可监控任务
- 过滤正在录制、正在停止、未到时间窗的任务
- 周期性做磁盘检查和资源清理

这是后续做“断电恢复后自动恢复巡检”的主入口，不建议分散到 UI 页面生命周期中。

### C. 直播状态检测

入口：

- `check_if_live()`

主要动作：

- 清理上一轮错误详情
- 校验监控状态、停止态、计划时间窗
- 推导平台信息并补全 `platform/platform_key`
- 检查磁盘空间
- 通过 `LiveStreamRecorder.fetch_stream()` 拉取实际直播流信息

这里是抖音/快手专项稳定性最重要的切入点。平台差异、Cookie 失效、限流、链接变种，都应该优先在“拉流检测层”收敛，而不是分散到 UI 或收尾逻辑。

### D. 录制启动

入口：

- `LiveStreamRecorder.start_recording()`

主要动作：

- 生成安全文件名
- 决定输出目录
- 根据平台和格式选择 FFmpeg 或直接下载
- 将当前 recorder 注册进 `active_recorders`
- 真正启动 `start_ffmpeg()` 或 `start_direct_download()`

### E. 录制执行

FFmpeg 路径：

- `start_ffmpeg()`
- 负责子进程创建、停止信号发送、stderr 判断、成功/失败收尾

直下路径：

- `start_direct_download()`
- 负责直连下载器生命周期和收尾

两条路径都必须保证：

- 结束时清理 `active_recorders`
- 归还 `record_url`
- 根据 `monitor_status` 恢复正确状态
- 触发 UI/runtime 同步

### F. 收尾后处理

录制正常结束后，当前后处理顺序是：

1. `recheck_live_status()` 复判本次结束是“真正异常”还是“主播已下播”
2. 可选 TS 转 MP4
3. 可选时间校准片头合成
4. 可选自定义脚本执行
5. 可选自动转写

这是后续最值得拆服务的区域，因为它天然适合从“录制主进程”旁路出去。

## 异常与回退路径

### 1. 拉流失败

当前归类：

- `STREAM_NOT_SUPPORTED`
- `STREAM_FETCH_FAILED`
- `LIVE_STATUS_CHECK_ERROR`

基线要求：

- 必须回落到“仍可继续监控”的状态，而不是卡死在 checking
- 必须保留结构化 `error_details`

### 2. FFmpeg 启动失败或运行失败

当前归类：

- `FFMPEG_NOT_INSTALLED`
- `FFMPEG_START_FAILED`
- `FFMPEG_PROCESS_ERROR`

基线要求：

- 必须停止当前录制态
- 必须清理 `active_recorders`
- 必须通过 runtime 同步错误状态

### 3. 快速失败

当前通过 `recheck_live_status()` 区分：

- 直播仍在，判定为真实录制失败
- 直播已结束，回到监控状态

这条规则对抖音/快手很关键，不能简单把 25 秒内失败都算成录制错误。

### 4. 磁盘空间不足

当前通过 `check_free_space()`：

- 关闭录制能力
- 保留应用继续运行
- 设置 `NOT_RECORDING_SPACE`
- 通过 runtime 发出长时提醒

后续存储治理要在这个点继续增强，而不是另起一套磁盘判定。

## 后续改造的红线

以下规则建议作为第二阶段后的硬约束：

1. `app/core/recording` 内部不得直接调用 Flet 页面对象。
2. 新增的桌面提示、卡片刷新、页面局部更新，都必须先扩展 `RecordingRuntime`。
3. 平台适配逻辑优先下沉到平台处理器或检测层，不要散落到 UI 事件里。
4. 转码、脚本、转写是录制后处理，不得阻塞“录制已完成”状态恢复。
5. 任何未来的断电恢复、任务恢复，都应基于持久化任务状态和 `active_recorders` 重建，而不是依赖内存 UI 状态。

## 建议的后续记录节奏

后面每推进一个阶段，建议同步更新这份文档的对应章节：

- 抖音/快手专项稳定性：更新“直播状态检测”和“异常与回退路径”
- 断电恢复：新增“恢复流程”和“任务重建约束”
- 存储治理：扩展“磁盘空间不足”和“收尾后处理”
- FunASR/FastAPI：扩展“收尾后处理”为独立 ASR 服务链路

## 关联文档

- `docs/plans/2026-03-21-recording-runtime-decoupling-design.md`
- `docs/03_问题排查/RECORDING_ERROR_GUIDE.md`
- `docs/03_问题排查/recording_stability_analysis.md`

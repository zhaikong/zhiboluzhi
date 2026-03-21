# 录制 Runtime 解耦设计

## 目标

第二阶段的首要目标不是一次性把 Flet 全部移除，而是先把录制核心从 `page.run_task`、`pubsub`、卡片更新和 Snackbar 这些桌面 UI 细节里抽离出来。这样后续无论是接本地常驻服务、云端控制，还是做 CLI/服务端壳层，核心录制逻辑都不需要再次重写。

## 本次落地

本次实现引入了 `RecordingRuntime` 适配层：

- `NullRecordingRuntime`
  作为无界面环境的默认实现，负责调度异步任务，并对 UI 行为做安全 no-op。
- `FletRecordingRuntime`
  作为桌面壳层实现，负责桥接：
  - `page.run_task`
  - `pubsub update/delete`
  - 录制卡片更新/删除
  - Snackbar
  - 权限提示弹窗
  - 录制页筛选区刷新

`RecordingManager` 和 `LiveStreamRecorder` 不再直接访问 Flet API，而是统一依赖 `app.record_runtime`。

## 数据流

现在录制流程的数据流变成：

1. `App` 初始化时创建 `FletRecordingRuntime`
2. `RecordingManager` / `LiveStreamRecorder` 只调用 runtime 的抽象方法
3. 桌面模式下由 `FletRecordingRuntime` 负责把这些动作映射回 Flet UI
4. 未来 headless 模式只需替换 runtime，不必继续改录制核心

这一步把“录制业务状态变化”和“桌面界面如何呈现”正式分成了两层。

## 下一步建议

基于这次 runtime 解耦，下一轮建议继续做两件事：

1. 把 `record_manager` 中依赖 `app/settings/page` 的聚合上下文收敛成一个 `RecordingServiceContext`
2. 把 `LiveStreamRecorder` 的后处理链路拆成独立服务：
   - 录制执行
   - 转码
   - 自定义脚本
   - 转写触发

这样第三阶段做抖音/快手专项稳定性时，就能直接围绕录制服务本身加固，而不是继续在 UI 代码里打补丁。

## 验证

本次完成后已执行：

- `python3 -m compileall -q app/app_manager.py app/core/recording`

并确认 `app/core/recording` 中的 Flet 直接调用已收敛到 `recording_runtime.py`。

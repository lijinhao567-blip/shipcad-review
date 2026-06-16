# DDL MVP 演示速查

本文件用于最后 1-2 天演示收口。当前目标不是继续扩展功能，而是稳定展示一条可讲清楚、可本地验收的 MVP 主链路。

## 演示定位

一句话介绍：

> 本系统当前 MVP 已实现 CAD 图纸上传、结构化解析、规则审查、证据链追踪、正式图纸预览定位、问题整改闭环、报告生成和版本对比。YOLO、OCR、知识图谱已预留接入边界，但当前不把真实模型准确率作为 MVP 交付目标。

演示时强调：

- 当前主线是 CAD 结构化解析 + 确定性规则审查 + 可追踪证据链。
- 规则结果来自解析实体、图层、文字、尺寸、块参照和规则计算，不是按文件名返回固定结果。
- AI/YOLO/OCR/知识图谱是后续增强证据来源，不替代当前可审计规则。

## 最低验收命令

DDL 前最重要的命令：

```powershell
.\deploy\run-mvp-acceptance.ps1
```

通过标准：

```text
MVP acceptance status: PASS
```

该命令会覆盖：

- 启动核心开发栈
- golden 规则审查
- 复杂 DXF 联合场景
- 双版本业务走查
- 正式 dxf-viewer 预览
- 问题定位高亮
- 失败任务重试
- release preflight 和验收工件检查

## 现场演示顺序

推荐使用“统计看板 -> 一键演示样例导入”起步。该按钮会真实调用后端上传与审查链路，自动创建演示项目、图纸、V1 缺陷样例、V2 正常样例和两个审查任务，不是硬编码问题结果。

1. 启动系统并展示系统状态。
2. 登录管理员账号。
3. 在统计看板点击“一键演示样例导入”。
4. 说明系统已自动创建项目、图纸、两个版本并提交审查任务。
5. 查看审查任务状态和步骤。
6. 查看问题列表，说明规则代码、风险、状态和证据来源。
7. 点击问题，展示 dxf-viewer 正式预览和红色定位高亮。
8. 执行开始整改、提交复核、关闭问题。
9. 生成并下载审查报告。
10. 切换到“报告与对比”，执行 V1/V2 版本对比。
11. 切换到“知识图谱”，展示规则、条款、问题和证据类型之间的轻量关系图谱。
12. 如需要讲企业架构大块能力，在统计看板对当前版本点击“发起多模态审查”，观察任务步骤中的 RENDER、VISION、OCR、RULES 状态。
13. 最后讲后续路线：YOLO 识别符号、OCR 识别文字、知识图谱映射标准条款并逐步提升真实准确率。

如果一键导入不可用，再按手工兜底流程操作：创建项目 -> 创建图纸 -> 上传 DXF -> 发起审查 -> 查看问题 -> 预览定位 -> 整改 -> 报告 -> 上传第二版本 -> 版本对比。

## 可承诺范围

- 本地 DXF 主链路可以演示和复验。
- 当前规则审查结果可追踪到规则、CAD 解析证据和知识条款证据。
- dxf-viewer 是正式预览路径，Canvas 仅作为人工诊断视图。
- 报告、整改、审计、版本对比已经形成业务闭环。

## 不要承诺

- 不说已经能高精度审查真实船舶图纸。
- 不说已经完整覆盖船级社规范。
- 不说 YOLOv8 模型已经成熟可用。
- 不说 OCR 和知识图谱已经完成复杂推理。
- 不说生产级高并发、百兆图纸、备份恢复已经全部验证。

## 备用命令

如果总门禁失败，按下面顺序单项排查：

```powershell
.\deploy\test-health.ps1
.\deploy\run-demo.ps1
.\deploy\run-demo-walkthrough.ps1
.\deploy\run-dxf-viewer-smoke.ps1
.\deploy\run-dxf-issue-focus-smoke.ps1
```

企业架构能力补充检查：

```powershell
.\deploy\run-real-yolo-smoke.ps1
.\deploy\run-real-ocr-smoke.ps1
.\deploy\run-multimodal-demo-smoke.ps1
```

其中 `run-real-yolo-smoke.ps1` 只证明真实 YOLOv8 Worker 与当前模型权重可接入；`run-real-ocr-smoke.ps1` 依赖本机已安装 Tesseract，未安装时应明确失败；`run-multimodal-demo-smoke.ps1` 默认使用 mock Vision/OCR 验证自动证据编排，可加 `-NoMockWorkers` 连接真实 Worker。

如果需要演示后保留服务供手动查看：

```powershell
.\deploy\run-mvp-acceptance.ps1 -KeepRunning
```

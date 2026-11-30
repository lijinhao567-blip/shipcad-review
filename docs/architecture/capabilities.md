# 当前能力与后续边界

## 当前已实现能力

- DXF 上传、异步解析和实体几何提取
- DWG 上传入口和 LibreDWG 转 DXF 解析适配，需要本机安装 `dwg2dxf`
- CAD Worker 图纸渲染：支持将 DXF/DWG 版本渲染为 PNG，并缓存到 `data/rendered/{versionId}`；复杂合成 DXF parser/render 基线已覆盖块参照、属性、尺寸、文字、多图层、HATCH 填充和密集实体
- 参数化 dataset factory：支持用受控 JSON 场景确定性生成 V1/V2 DXF、manifest 和版本期望，并通过静态校验与 live E2E 验证修订记录追溯规则
- 对象存储边界：原始图纸、渲染图、Vision/OCR 输入图片和报告 Markdown 通过统一接口保存；默认本地文件系统，S3 兼容模式可接 MinIO，并保留 Worker/下载本地缓存
- 审查任务队列：支持 PENDING、RUNNING、FINISHED、FAILED 状态、阶段/步骤进度、失败重试和可选自动 Vision/OCR 证据采集；默认本地内存队列，Redis 协议模式已抽象为可部署队列适配
- 系统状态页和审查任务详情页：支持查看组件健康、必需/可选 Worker 状态、任务步骤时间线和失败细节
- 审图流程工作台：显示系统、登录、项目图纸、版本、审查、问题、报告的当前进度，并可在项目、图纸、版本列表中设置当前上下文
- 当前任务问题工作台：问题列表严格限定在当前审查任务，支持按风险、状态、规则、证据来源和关键字筛选，并显示正式预览的当前定位问题与证据来源
- dxf-viewer DXF正式预览，支持图层查看、问题聚焦和 CAD 范围高亮；Canvas仅用于人工诊断解析实体；复杂 DXF 样例已纳入 `dxf-viewer` parser 兼容门禁
- 问题定位高亮：优先按 `ReviewEvidence.location` 的 CAD 范围定位，缺少证据范围时按解析图元或图层范围辅助定位
- YOLOv8 Vision Worker 骨架：支持使用版本渲染图或手动上传图像生成符号检测框，需配置模型权重
- OCR Worker 骨架：支持使用版本渲染图或手动上传图像生成文字区域；当前 Gateway 支持 PaddleOCR 与 Tesseract。Windows CPU 可运行基线为 PaddleOCR 2.10.0 / PaddlePaddle 2.6.2，使用 `.\deploy\run-paddleocr-smoke.ps1` 验证；Tesseract 仍保留为轻量兜底。
- 轻量知识图谱：后端 `GET /api/knowledge-clauses/graph` 返回规则、条款、问题和证据类型关系，前端“知识图谱”页可展示企业架构中的知识依据链路
- Easy Rules 规则审查：图层命名、空图层、标题栏、版次格式、占位文本、实体数量、尺寸、开孔补强、修订记录追溯、OCR占位文本、YOLO/CAD标题栏交叉校验
- 带时间线的整改闭环、按问题状态约束的整改/复核动作、按来源分组的证据链展示、当前任务报告生成/下载入口、统计看板和结构化版本对比
- 四角色操作级权限控制：管理员、审图专家、设计工程师、只读访客；管理员可筛选查看关键操作与越权拒绝审计日志
- 持久化可撤销会话、登录/注销审计、密码修改，以及管理员用户创建、角色调整、停用和密码重置
- 项目级数据隔离：管理员分配项目成员，非管理员只能访问已加入项目的图纸、版本、任务、问题、证据、报告和统计数据
- 数据库结构版本化：H2 启动时由 Flyway 自动迁移并由 JPA 校验；DM8 使用与代码版本同步的 DIsql 脚本和版本记录表


## 下一阶段重点

- MVP 收口计划：`docs/history/mvp-completion-plan.md`
- MVP 本地验收记录：`docs/quality/mvp-acceptance.md`
- 演示主链路验收：`.\deploy\run-mvp-acceptance.ps1`；单项排查可使用 `.\deploy\run-demo.ps1`、`.\deploy\run-demo-walkthrough.ps1`
- 正式预览验收：`.\deploy\run-dxf-viewer-smoke.ps1`、`.\deploy\run-dxf-issue-focus-smoke.ps1`
- 企业架构能力 smoke：`.\deploy\run-real-yolo-smoke.ps1`、`.\deploy\run-real-ocr-smoke.ps1`、`.\deploy\run-paddleocr-smoke.ps1`、`.\deploy\run-multimodal-demo-smoke.ps1`、`.\deploy\run-real-multimodal-worker-smoke.ps1`
- 质量门禁复核：CAD Worker 测试、后端测试、前端构建、规则 golden、复杂 DXF、release preflight 和 `tools\checks\check_mvp_acceptance.py`
- Vision/OCR 数据缺口补齐：`datasets/vision/`、`docs/datasets/symbol-taxonomy.md`、后续 OCR regression dataset
- 开源发布准备后置：主链路和本地验收稳定后，再回到 `docs/development/github-desktop.md`

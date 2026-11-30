# MVP 收口计划

本文档用于把当前项目从“持续加功能”切换到“可演示、可验收、可继续演进”的收口状态。它不替代 `ROADMAP.md`，而是定义接下来一周内的执行优先级和验收边界。

## 当前定位

当前 MVP 的主链路是：

```text
上传 DXF/DWG
  -> 保存图纸版本
  -> CAD Worker 结构化解析
  -> 审查任务队列
  -> Easy Rules 确定性规则审查
  -> ReviewIssue + ReviewEvidence
  -> dxf-viewer 正式预览定位
  -> 整改闭环 / 报告 / 统计 / 版本对比
```

AI、YOLOv8、OCR 和知识图谱在当前阶段的定位是“证据来源和解释增强”，不是替代规则审查的黑盒裁决器。

## 已具备的交付能力

- 前端工作台：项目、图纸、版本、审查任务、问题闭环、证据链、报告、统计看板、用户和审计管理。
- 后端服务：鉴权、角色权限、项目成员隔离、上传、审查任务、问题、整改、报告、版本对比、健康检查和 OpenAPI。
- CAD Worker：DXF 结构化解析、DXF 渲染 PNG、DWG 经 LibreDWG `dwg2dxf` 转换后的复用解析链路。
- 正式预览：`dxf-viewer` WebGL 作为正式 DXF 预览路径，支持图层展示、问题聚焦和 CAD 范围高亮；Canvas 仅保留为人工诊断视图。
- 规则审查：已覆盖图层命名、空图层、标题栏、标题栏属性、版本号、占位文字、尺寸、开孔补强、实体密度、OCR 占位文本、YOLO/CAD 标题栏冲突等默认规则。
- 证据模型：规则、CAD 图元、CAD 图层、知识条款、YOLO 符号、OCR 文字统一进入 `ReviewEvidence`，问题和报告引用证据链。
- 部署边界：本地开发脚本、Docker Compose 骨架、Redis/Valkey 队列适配、MinIO/S3 对象存储适配、DM8 脚本和验证记录。
- 验证资产：规则 golden dataset、复杂 DXF parser/render 基线、外部 DXF manifest-only 候选、正式预览 smoke、问题聚焦 smoke、多模态 mock E2E。

## 不能夸大的能力

- 当前没有可训练的真实 YOLO 数据集；`tools/datasets/validate_vision_dataset.py` 目前只能证明目录和元数据结构就绪，不能证明模型精度。
- 当前 Vision/OCR 的确定性 E2E 主要验证“证据编排和规则消费”，不是验证真实模型识别准确率。
- 当前规则库是 MVP 级可解释规则，不是完整船级社规范库。
- DWG 依赖本机 LibreDWG 能力和文件版本兼容性，不能承诺所有 DWG 都稳定转换。
- 高并发、百兆级图纸性能、备份恢复、高可用和生产级压测仍属于后续部署验收。
- 真实船舶图纸数据稀缺，后续效果提升必须依赖公开授权样例、自造合成样例、企业授权数据或可公开标注数据，不能把私有图纸直接入库。

## 一周收口优先级

### P0：先保证演示主链路稳定

目标：任何演示和验收都先能走通“上传 -> 解析 -> 审查 -> 预览定位 -> 整改 -> 报告 -> 版本对比”。

验收命令：

```powershell
.\deploy\start-dev.ps1
.\deploy\test-health.ps1
.\deploy\run-demo.ps1
.\deploy\run-demo-walkthrough.ps1
.\deploy\run-dxf-viewer-smoke.ps1
.\deploy\run-dxf-issue-focus-smoke.ps1
```

验收输出：

- `.run/demo-walkthrough-*.md`
- `.run/dxf-viewer-webgl-smoke.json`
- `.run/dxf-viewer-webgl-smoke.png`
- `.run/dxf-viewer-issue-focus-smoke.json`
- `.run/dxf-viewer-issue-focus-smoke.png`

### P1：补齐质量门禁和文档可信度

目标：把现有能力用测试和文档证明清楚，避免“看起来能跑但说不清边界”。

验收命令：

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests -q
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q
cd frontend-vue
npm run build
cd ..
.\.venv\Scripts\python.exe tools\checks\check_rule_golden_coverage.py
.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py
node tools\checks\check_dxf_viewer_dataset.mjs
.\.venv\Scripts\python.exe tools\checks\check_release_readiness.py
.\.venv\Scripts\python.exe tools\checks\check_mvp_acceptance.py
```

### P2：把 Vision/OCR/知识图谱作为可演进能力收口

目标：不急于训练模型，而是确保未来接入 YOLOv8、OCR 和知识图谱时不会推翻当前架构。

本阶段只要求：

- `datasets/vision/` 结构和校验器保持可用。
- `docs/datasets/symbol-taxonomy.md` 能说明首批符号类别。
- Vision Worker 能在配置真实权重时产生 `YOLO_SYMBOL` 证据，未配置时明确失败。
- OCR Worker 能在配置 Tesseract 时产生 `OCR_TEXT` 证据，未配置时明确失败。
- 知识图谱仍通过 `KNOWLEDGE_CLAUSE` 或后续适配器写入证据层，不能绕过问题闭环。

### P3：最后再做开源发布准备

GitHub、Release、SBOM、Dependency Review、CodeQL 和 Gitleaks 属于发布准备，不是当前最高优先级。项目主链路和本地验收稳定后，再回到 `docs/development/github-desktop.md`。

## 本周建议执行顺序

1. 修正文档状态：README、ROADMAP、用户指南和本文件保持一致。
2. 跑基础测试：CAD Worker、后端、前端构建。
3. 跑数据集门禁：规则 golden、复杂 DXF、dxf-viewer parser。
4. 跑真实演示链路：demo walkthrough、正式预览 smoke、问题聚焦 smoke。
5. 记录实际结果：把失败项、耗时、截图和 `.run` 工件路径整理为验收记录。
6. 只修阻塞演示和验收的问题；非阻塞增强进入 Roadmap。
7. 最后生成课程报告、演示材料和开源发布清单。

## 完成定义

一周 MVP 收口完成时，应满足：

- 本地开发环境可一键启动核心服务。
- 健康检查能说明后端、数据库、队列、对象存储、CAD Worker 和前端状态。
- 至少一个 DXF 样例能走通完整审图闭环。
- 正式 `dxf-viewer` 预览能加载真实上传文件，并能按审查问题证据定位高亮。
- golden dataset 和复杂 DXF 基线能通过机器验收。
- 报告、整改、审计和版本对比可在演示中展示。
- 当前限制被明确写入文档，尤其是 YOLO 数据不足、DWG 兼容性和生产压测缺口。

## 后续增强方向

- 扩充公开授权和自造 DXF/DWG 样例，提高 parser、viewer 和规则覆盖。
- 使用 CVAT 建立首批 YOLOv8 符号标注集，先覆盖标题栏、修订栏、剖面标记、箭头、焊接符号和尺寸文字。
- 引入 OCR 回归数据集，覆盖标题栏、修订栏、技术说明和占位文本。
- 建立知识图谱适配器，把规则、标准条款、符号、问题类型和整改建议关联起来。
- 对大文件解析、异步队列、对象存储、备份恢复和多用户并发做生产级压测。

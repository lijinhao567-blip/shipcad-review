# 工程测试与验证命令

```powershell
.\.venv\Scripts\python.exe -m pytest cad_worker\tests ocr_worker\tests vision_worker\tests tools\tests -q
.\.venv\Scripts\python.exe tools\checks\check_python_requirements.py
.\.venv\Scripts\python.exe tools\checks\check_action_pins.py
.\.venv\Scripts\python.exe tools\checks\check_rule_golden_coverage.py
.\.venv\Scripts\python.exe tools\datasets\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\datasets\validate_dataset_factory.py
.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py
.\.venv\Scripts\python.exe tools\datasets\validate_vision_dataset.py
.\.venv\Scripts\python.exe tools\checks\run_secret_scan.py
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test
cd frontend-vue
node ..\tools\checks\check_dxf_viewer_dataset.mjs
node ..\tools\checks\check_dxf_viewer_dataset.mjs ..\datasets\factory\manifest.json
npm run test:ui
npm run build
```

同一组基础门禁会由 `.github/workflows/ci.yml` 在 push 和 pull request 时自动执行；CI 还会检查复杂 DXF parser/render 基线、dataset factory 静态校验、`dxf-viewer` parser 兼容性、每条默认规则的 golden 正反样例覆盖，并启动真实 CAD Worker 与后端运行 golden dataset、复杂联合场景、dataset factory 双版本追溯和审查任务失败重试 E2E。`.github/workflows/secret-scan.yml` 会用校验过的 Gitleaks CLI 扫描完整 Git 历史，`.github/workflows/sbom.yml` 会按后端、前端和三个 Worker 生成 SPDX JSON 组件 SBOM 工件。Docker Compose、MinIO、Redis/Valkey、DM8 与真实 YOLO 权重仍按独立环境验收。

复杂 DXF 解析与 `dxf-viewer` parser 兼容基线不需要启动后端：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_complex_dxf_dataset.py
.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py
node tools\checks\check_dxf_viewer_dataset.mjs
.\deploy\run-dxf-viewer-smoke.ps1
```

这组样例位于 `datasets/parser/`，用于验证块参照、属性、尺寸、文字、多图层、HATCH 填充、较高实体数量、CAD Worker 渲染和 `dxf-viewer` parser 兼容性；Canvas 诊断视图不作为通过条件。发布或演示前还应启动后端、CAD Worker 和前端，走真实产品链路确认 `DxfViewerPreview` 能通过 `/api/versions/{versionId}/file` 加载 DXF Blob、显示图层和非空 WebGL 画面。

`.\deploy\run-dxf-viewer-smoke.ps1` 会自动启动核心开发栈、上传复杂 DXF 样例，并在 `.run/` 写入正式预览 WebGL smoke 的 JSON 报告和 canvas 截图。问题定位链路可额外运行：

```powershell
.\deploy\run-dxf-issue-focus-smoke.ps1
```

该脚本会上传会触发 `LAYER_NAME_STANDARD` 的 DXF、发起真实审查任务、在前端点击生成的问题卡片，并验证正式 `dxf-viewer` WebGL 画面出现选中问题的红色 CAD 范围高亮。它验证的是 `ReviewIssue -> ReviewEvidence.location -> DxfViewerPreview` 定位闭环，不代表 YOLO/OCR 模型精度。

真实开源 DXF 候选只在 `datasets/external/manifest.json` 中记录，不直接进入仓库。以下命令会把固定 commit 的 Baby AUV 和 RC boat hull 文件下载到 `.run/external-dxf-candidates/`，校验许可证元数据、SHA-256、CAD Worker 解析/渲染以及 `dxf-viewer` parser 兼容性：

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py
node tools\checks\check_external_dxf_viewer_candidates.mjs
```

真实开源 DWG 候选只在 `datasets/external/dwg_manifest.json` 中记录，不直接进入仓库。以下命令会下载固定 LibreDWG commit 的官方回归 DWG 到 `.run/external-dwg-candidates/`，通过 LibreDWG `dwg2dxf` 转换后复用 CAD Worker 结构化解析链路。该验证用于证明 DWG 解码、转换和解析兼容性，不代表所有 DWG 版本、关闭图层可视化或船级社规范合规性：

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py --manifest-only
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py
```

Golden dataset 端到端验收需要后端和 CAD Worker 已启动。`tools/e2e/run_golden_e2e.py` 会按 `datasets/rules/expected.json` 逐个上传合成 DXF，校验问题数量、规则代码、解析摘要、证据链、报告和版本文件下载；包含自动 Vision/OCR 的样例会启动确定性 mock Worker，用来验证编排和规则消费，不代表真实 YOLO/OCR 精度：

```powershell
.\.venv\Scripts\python.exe tools\e2e\run_golden_e2e.py --keep-going
# 或
.\deploy\run-demo.ps1

# 生成可人工查阅的双版本演示走查摘要
.\deploy\run-demo-walkthrough.ps1
```

Dataset factory 验收需要后端和 CAD Worker 已启动。该链路会上传同一图纸的 V1/V2 两个确定性生成版本，验证 V1 无问题、V2 因材料性 CAD 变化但缺少当前版次修订记录而命中 `REVISION_RECORD_CHANGE_REQUIRED`，并检查后端 RULES 步骤引用 V1 作为 `previousVersionId`：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\datasets\validate_dataset_factory.py
node tools\checks\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\deploy\run-dataset-factory-e2e.ps1
```

这组样例是自造工程回归数据，不是训练集，也不能证明真实船舶图纸准确率或船级社合规性。

真实 MinIO/S3 对象存储验收会临时启动 MinIO API `9002`、MinIO Console `9001` 和独立后端 `8085`，上传 golden DXF 并生成报告后删除本地缓存，再验证图纸文件下载、审查任务和报告附件下载能从对象存储恢复文件：

```powershell
.\deploy\run-object-storage-e2e.ps1

# 如果 .tools\minio\minio.exe 不存在，可下载到项目 .tools 目录
.\deploy\run-object-storage-e2e.ps1 -DownloadMinio
```

真实 Redis 协议队列验收会临时启动 Redis `6380` 和独立后端 `8086`，把后端切到 `SHIPCAD_REVIEW_QUEUE_MODE=redis`，先用 stale processing payload 验证启动恢复，再跑完整 golden dataset。Windows 开发机默认使用 MIT 许可的便携 `redis-windows-fork`，下载到 `.tools\redis-windows`，不进入仓库；Valkey 容器仍由 Docker Compose 骨架覆盖：

```powershell
.\deploy\run-redis-queue-e2e.ps1

# 如果 .tools\redis-windows 不存在，可下载到项目 .tools 目录
.\deploy\run-redis-queue-e2e.ps1 -DownloadRedis
```

审查任务失败重试验收需要后端和 CAD Worker 已启动。脚本会上传一个故意损坏的 `.dxf`，验证任务进入 `FAILED`、`PARSE` 步骤失败、失败任务可重试且写入 `REVIEW_RETRY` 审计；随后上传一个正常 DXF，验证已完成任务不能被重试：

```powershell
.\deploy\run-task-retry-e2e.ps1
```

Docker Compose 容器栈验收会使用 `deploy/docker-compose.yml` 构建后端、前端和 CAD Worker，并用 Valkey 容器验证 Redis 协议任务队列。脚本会生成临时 override，把容器数据挂载到 `.run/compose-e2e/`，避免污染项目根目录 `data/`：

```powershell
.\deploy\run-compose-e2e.ps1

# 同时启用 MinIO，并验证 S3 对象存储模式下的缓存恢复
.\deploy\run-compose-e2e.ps1 -WithObjectStorage
```

Multimodal evidence E2E needs the backend and CAD Worker running. By default it starts deterministic mock Vision/OCR workers on `127.0.0.1:9100` and `127.0.0.1:9200`, so it can validate review-task orchestration for CAD rendering, YOLO evidence, OCR evidence, rule consumption, and report output without real YOLO weights or Tesseract:

```powershell
.\.venv\Scripts\python.exe tools\e2e\run_multimodal_evidence_e2e.py
```

If Windows blocks `9100/9200`, start the backend with matching ports and pass the same ports to the script:

```powershell
.\deploy\start-dev.ps1 -NoFrontend -VisionPort 9110 -OcrPort 9210
.\deploy\run-demo.ps1 -Multimodal -VisionPort 9110 -OcrPort 9210
```

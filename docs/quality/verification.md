# 质量保证计划

## 必测场景

- Worker：正常 DXF 和异常 DXF 解析；`/parse` 与 `/render` 必须把上传文件名视为非可信输入，拒绝包含 `/` 或 `\` 的目录型名称，并使用服务端 UUID 临时文件名，不能将客户端文件名直接拼接到本地路径；损坏文件和依赖不可用错误必须返回结构化 `code/message/operation/format`，不能暴露临时路径、底层异常或转换器输出。
- CAD rendering：`POST /render` 和 `/api/versions/{versionId}/rendered-image` 应返回真实 PNG；渲染失败必须暴露明确错误，不能伪造空图片。
- DWG：安装 LibreDWG 后，验证 DWG 转 DXF 的失败和成功路径。
- Vision Worker：未配置模型时返回明确错误；配置模型后能返回检测框结构。
- 后端：登录、持久化会话恢复、注销失效、会话过期、密码修改、账号停用、角色变更、管理员用户管理、项目成员增删、跨项目访问拒绝、项目创建、图纸创建、版本上传、异步审查任务、任务阶段/步骤记录、可选自动 Vision/OCR 证据采集、任务失败重试、问题整改、报告生成、版本对比、聚合健康检查。
- 审查任务队列：默认内存队列必须保持本地测试和 golden E2E 稳定；Redis 协议队列必须验证入队载荷、容量限制、健康检查、处理队列恢复和消费失败路径。`deploy/run-redis-queue-e2e.ps1` 已覆盖真实 Redis 协议开发机 E2E；`deploy/run-task-retry-e2e.ps1` 已覆盖坏 DXF 失败、稳定且脱敏的 `CAD_DXF_INVALID` 任务/步骤错误、失败任务重试、完成任务拒绝重试和审计记录；`deploy/run-compose-e2e.ps1` 用于在具备 Docker 的环境验证 Valkey 容器队列；容器化多副本异常恢复演练仍是后续部署验收项。
- 对象存储：默认本地模式必须验证 key 归一化、路径穿越拒绝、上传/渲染/报告文件可读和 `/api/health` 状态；S3/MinIO 模式必须验证 bucket 连通性、对象上传、缓存下载、权限失败和大文件限制。`deploy/run-object-storage-e2e.ps1` 已覆盖真实 MinIO/S3 开发机 E2E；`deploy/run-compose-e2e.ps1 -WithObjectStorage` 用于在具备 Docker 的环境验证容器化 MinIO/S3 链路；权限配置、生命周期策略、备份恢复和大文件性能仍是后续部署验收项。
- 前端：构建通过，API 调用路径可配置，系统状态页能展示后端、数据库、OpenAPI 和 Worker 状态；审图流程状态应能反映系统、登录、项目图纸、版本、审查、问题和报告进度；项目、图纸、版本列表切换当前上下文后，应同步影响上传、预览、审查和报告选择；审查任务详情能展示步骤时间线和失败细节；dxf-viewer 能加载上传 DXF、显示图层，并在选中问题后按 CAD 证据范围或解析范围聚焦高亮；Canvas 仅作为手动诊断视图，不能自动掩盖正式预览失败。
- Complex DXF parser dataset：`datasets/parser/manifest.json` 中每个合成 DXF 样例都要通过 `tools/checks/check_complex_dxf_dataset.py`，验证来源、许可证、SHA-256、块参照、属性、尺寸、文字、多图层、HATCH 填充、较高实体数量、HATCH bounds、CAD Worker PNG 渲染和非空图像；`tools/checks/check_dxf_viewer_dataset.mjs` 必须验证同一批样例能被正式 `dxf-viewer` parser 接受。标记 `requiresWebglSmoke` 的样例在发布或演示前还应通过浏览器正式预览烟测：前端经后端鉴权文件接口加载 DXF Blob，`DxfViewerPreview` 报告加载成功、显示预期图层，并通过截图非空白检查。Canvas 诊断视图不能作为复杂样例通过条件。
- Dataset factory：`datasets/factory/scenarios/*.json` 必须先通过 JSON Schema 与语义校验，再由 `tools/datasets/generate_dataset_factory.py` 确定性生成 DXF 和 manifest。`tools/datasets/validate_dataset_factory.py` 必须验证来源、许可证、SHA-256、CAD Worker 解析摘要和 parser 期望；`node tools/checks/check_dxf_viewer_dataset.mjs datasets/factory/manifest.json` 必须验证正式 `dxf-viewer` parser 兼容。`deploy/run-dataset-factory-e2e.ps1` 必须在真实后端和 CAD Worker 上上传 V1/V2、逐版审查、验证 V2 的 `previousVersionId` 指向 V1、严格匹配 `REVISION_RECORD_CHANGE_REQUIRED`，并确认版本对比看到两个新增 `CIRCLE`。该门禁证明版本追溯规则可回归，不代表真实船舶图纸准确率。
- External CAD candidates：`tools/checks/check_external_dxf_candidates.py --manifest-only` 和 `tools/checks/check_external_dwg_candidates.py --manifest-only` 必须在无网络环境验证来源 commit、许可证、署名、远程缓存策略、SHA-256 和验收字段；联网人工验收时运行完整命令，将固定版本下载到 `.run` 后验证 DXF 的 CAD Worker 解析/渲染、`dxf-viewer` parser 兼容，以及 DWG 的 LibreDWG `dwg2dxf` 转换和结构化解析。外部候选只能证明兼容性，不能直接作为规则合规真值。
- Golden dataset：`datasets/rules/expected.json` 中每个合成 DXF 样例都要通过 `tools/e2e/run_golden_e2e.py`，并由 `tools/checks/check_rule_golden_coverage.py` 保证每条默认启用规则至少具备一个命中样例和一个不命中样例。当前 isolated golden 文件为 20 个样例；覆盖检查会合并 factory V1/V2 版本结果，形成 22 个机器可验收 cases、19 条启用规则的覆盖基线。覆盖范围包括合规样例、图层命名、空图层、标题栏、标题栏属性、标题栏图号格式、标题栏版次一致性、尺寸标注、文字标注图层、符号块图层、焊接符号编码完整性、剖面标记编号完整性、逐开孔补强关联、修订记录追溯、版本号、占位文字、实体数量异常，以及 OCR 占位文本和 YOLO/CAD 标题栏冲突等多模态规则。
- Demo walkthrough：`tools/e2e/run_demo_walkthrough.py` 应能用一个真实 DXF 样例走通登录、建项目、建图纸、上传版本、发起审查、生成问题、生成报告，并把项目 ID、图纸 ID、版本 ID、任务步骤、问题证据类型和报告预览写入 `.run/demo-walkthrough-*.md`，用于人工演示核查。
- 报告和问题清单：审查报告必须包含解析证据摘要、问题证据详情、规则代码、图层或实体引用、结构化 evidence chain；报告 Markdown 应写入对象存储并保留数据库副本和对象元数据；`GET /api/reports/{reportId}/download` 应通过鉴权返回 Markdown 附件，若报告已有对象 key，则不能用数据库副本掩盖对象读取失败；前端问题清单应按 CAD、规则、知识条款、YOLO、OCR 等来源分组展示证据。YOLO 证据应显示类别、置信度、像素框、输入来源和引擎，并明确“视觉证据仅证明模型检测结果，不单独代表真实图纸准确率或最终审图结论”。
- 整改闭环：`PATCH /api/issues/{issueId}` 应记录状态前后、经办人、操作人、说明和可选报告引用；`GET /api/issues/{issueId}/remediations` 应按时间顺序返回整改时间线；前端应支持开始整改、提交复核、关闭问题和重新打开。
- 版本对比：`GET /api/versions/compare` 应返回结构化版本差异，包括实体数量变化、图层新增/删除、图层实体数量变化、实体类型变化、块参照变化、文本变化、风险提示和复核重点；前端应以摘要、指标和表格展示，而不是只输出原始 JSON。
- Vision evidence：配置模型后，`POST /api/versions/{versionId}/vision-detect` 和 `POST /api/versions/{versionId}/vision-detect-rendered` 应能保存 `YOLO_SYMBOL` evidence；未配置模型时应返回明确错误，不能伪造检测结果。`GET /capabilities` 应暴露 `quality.role=visual-evidence` 和 `quality.accuracyClaim=not-validated-for-production`，用于演示和验收时说明当前模型边界。
- OCR evidence：OCR Worker 通过 OCR Gateway 统一接入 PaddleOCR 和 Tesseract。配置可用 OCR 引擎后，`POST /api/versions/{versionId}/ocr-recognize` 和 `POST /api/versions/{versionId}/ocr-recognize-rendered` 应能保存 `OCR_TEXT` evidence；未安装 OCR 引擎时应返回明确错误，不能伪造识别文本。
- 真实 YOLO smoke：`deploy/run-real-yolo-smoke.ps1` 应显式设置 `YOLO_MODEL_PATH=models\shipcad-yolov8n-phase1.pt` 与 `YOLO_MODEL_ID=shipcad-yolov8n-phase1`，启动或复用 Vision Worker，校验 `/capabilities.modelLoadable=true`，再对已验证渲染图调用 `/detect` 并确认返回检测数组。该门禁证明真实 YOLOv8 引擎可接入，不证明真实船舶图纸识别准确率。
- 真实 OCR smoke：`deploy/run-real-ocr-smoke.ps1` 应把临时目录放入项目 `.run\ocr-temp`，启动或复用 OCR Worker，校验 `/capabilities.commandAvailable=true`，再对已验证渲染图调用 `/ocr` 并确认返回文字区域数组。若本机未安装或未指定 Tesseract，应明确失败并提示设置 `TESSERACT_CMD`，不能返回假文本。
- PaddleOCR 状态：本地 `.venv-paddleocr` 验证了 PaddleOCR 3.7.0 / PaddlePaddle 3.3.1 在当前 Windows CPU 环境下会触发 Paddle 内部 `ConvertPirAttribute2RuntimeAttribute` oneDNN/PIR 错误；本地 `.venv-paddleocr2` 已验证 PaddleOCR 2.10.0 / PaddlePaddle 2.6.2 可通过 `deploy/run-paddleocr-smoke.ps1` 在 OCR Worker 接口返回真实文字区域。`deploy/start-dev.ps1 -WithOcr -OcrEngine paddleocr` 应使用 `.venv-paddleocr2` 启动常规开发栈中的 OCR Worker；项目代码应同时兼容 PaddleOCR 3.x `predict()` 与 2.x `ocr()` 输出格式；正式效果评估仍需后续 CAD 图纸 OCR golden dataset。
- OCR 质量回归：`deploy/run-ocr-quality-smoke.ps1` 使用 PaddleOCR Worker、图像预处理 profiles、标题栏/修订栏区域裁剪、OCR 文本归一化和字段级评分脚本 `tools/e2e/run_ocr_quality_e2e.py`，对标题栏、修订栏和技术说明合成图进行 70% 门槛检查。2026-06-16 本机验证得分为 100.00%（9/9），已超过当前回归集门槛；该结果只代表小型合成 CAD 文字回归集，不代表真实船舶图纸全场景准确率。
- 多模态演示 smoke：`deploy/run-multimodal-demo-smoke.ps1` 默认使用确定性 mock Vision/OCR Worker 验证后端编排、任务步骤、证据入库、规则消费、问题引用和报告输出；带 `-NoMockWorkers` 时复用外部真实 Vision/OCR Worker。mock 模式证明链路，不证明模型精度。
- 轻量知识图谱：`GET /api/knowledge-clauses/graph` 应返回规则、条款、问题和证据类型节点，以及 `BASED_ON`、`TRIGGERED_BY`、`SUPPORTED_BY` 等关系；节点指标应包含规则绑定条款、条款标签、整改建议和命中统计。接口还应返回 `ruleCoveragePercent`、`rulesWithoutClause`、`clausesWithoutRule` 和 `qualityNotes`，用于暴露条款库缺口而不是掩盖演示风险。前端“知识图谱”页使用 Cytoscape.js 展示后端返回的关系结构，支持关键词筛选和演示准备状态，同时保留表格明细；浏览器端只做展示，不推理审查结论。报告应把 `KNOWLEDGE_CLAUSE` evidence 输出为“审查依据与整改建议”。
- 安全：数据库持久化且仅存摘要的 Token 会话、过期与主动撤销、禁用账号拒绝登录、密码策略、四角色操作级权限矩阵、项目级数据隔离、图纸文件及下游资源范围校验、403 越权拒绝、越权与登录失败审计、文件类型限制、20MB 限制、CAD Worker 上传路径隔离、审计日志分页查询。
- 开源合规：依赖许可证记录、模型权重不入库、真实图纸不入库。
- 数据库迁移：空 H2 数据库应从零执行全部 Flyway 脚本；非空历史 H2 数据库应基线到版本 `0` 后完成加固迁移；迁移完成后 JPA 结构校验必须通过。H2 与 DM8 迁移脚本版本号必须保持同步，且每个 DM8 脚本必须写入 `shipcad_schema_version`。DM8 脚本必须在独立测试实例验证版本记录、后端启动、核心 CRUD 和 E2E 后才能标记为生产认证。
- DM8 兼容性基线：2026 年 6 月 7 日在 DM8 Pack8 `03134284404-20250930-295335-20164` 完成 V1/V2、Hibernate `validate`、健康检查和 Golden E2E 11/11；2026 年 6 月 8 日在同一本地隔离实例完成 V3/V4/V5 DIsql 执行、版本记录、新增列、当前后端 `prod` Profile Hibernate `validate`、数据库/队列/本地对象存储健康检查，并连接真实 CAD Worker 再次通过 DM8 Golden E2E 11/11。对象存储改造另已在 H2/local 和 H2/MinIO S3 链路通过 11/11。生产压测、备份恢复与高可用仍是独立验收项。
- 运行可观测性：`deploy/start-dev.ps1` 应能启动核心开发链路，`/api/health` 和前端“系统状态”应能展示后端、数据库、审查任务队列、对象存储、OpenAPI、CAD Worker 以及可选 Vision/OCR Worker 状态，`deploy/test-health.ps1` 应能检查后端、数据库、审查任务队列、对象存储、OpenAPI、CAD Worker、前端和可选 Vision/OCR Worker。`deploy/run-mvp-acceptance.ps1` 是本地 MVP 主链路总门禁，必须按顺序覆盖 Golden 审查、双版本业务走查、正式 `dxf-viewer` 预览、问题定位高亮、失败任务重试、release preflight 和工件检查，并在 `.run/mvp-acceptance/` 生成 JSON/Markdown 汇总；任一步失败必须返回非零退出码。`deploy/run-demo.ps1`、`deploy/run-demo-walkthrough.ps1` 和 `deploy/run-task-retry-e2e.ps1` 保持为可单独排查的子验收。`deploy/run-redis-queue-e2e.ps1`、`deploy/run-object-storage-e2e.ps1` 和 `deploy/run-compose-e2e.ps1` 分别验证真实 Redis 协议队列、MinIO/S3 对象存储和 Docker Compose 容器栈，不由 MVP 总门禁替代。

## Complex Scenario Regression

- `datasets/scenarios/expected.json` must run through `deploy/run-complex-review-e2e.ps1` against the live backend and CAD Worker.
- All four self-created ship-oriented fixtures must complete upload, parsing, deterministic review, evidence checks, report generation and authenticated downloads.
- The three clean scenarios must remain issue-free. `bulkhead_multi_defect_review` must produce exactly five issues: `TEXT_PLACEHOLDER`, `DIMENSION_LAYER_STANDARD`, `SYMBOL_LAYER_STANDARD`, `WELD_SYMBOL_CODE_REQUIRED`, and `SECTION_MARK_ID_REQUIRED`.
- Scenario matching is strict: unexpected rule codes or issue counts fail the gate.
- Clean complex fixtures may contain empty DXF system layers `0` and `Defpoints`, but must not contain unused business layers or nonstandard business layer names.
- `.github/workflows/ci.yml` and `deploy/run-mvp-acceptance.ps1` both execute the complex scenario gate after the isolated rule golden E2E.
- These checks establish regression confidence for the current MVP rules; they do not establish classification-society compliance.

## Evidence Regression Checks

- Every generated `ReviewIssue` should include at least one `RULE_RESULT` evidence row.
- Rules with expected entity evidence should include `CAD_ENTITY` evidence whose `sourceId` matches `ReviewIssue.entityRef`.
- Rules with expected layer evidence should include `CAD_LAYER` evidence whose `sourceId` matches `ReviewIssue.layerName`.
- Default seeded rules should include `KNOWLEDGE_CLAUSE` evidence so each issue has a traceable rule basis.
- Every generated issue returned by `/api/issues` should include `aiExplanation` with summary, reason, and basis generated from the evidence chain.
- Version-level visual detections should be stored as `YOLO_SYMBOL` evidence and remain separate from `ReviewIssue` until rules explicitly consume them.
- Version-level OCR regions should be stored as `OCR_TEXT` evidence and remain separate from `ReviewIssue` until rules explicitly consume them.
- Automatic review-task detections should carry `taskId`; RuleEngine should consume manual version-level evidence plus current-task automatic evidence, not stale automatic evidence from earlier tasks.
- Review tasks should expose `review_task.stage` and ordered `review_task_step` rows. Default rule-only tasks should mark PARSE and RULES as `SUCCESS`, and RENDER/VISION/OCR as `SKIPPED`; automatic multimodal tasks should mark RENDER/VISION/OCR as `SUCCESS` or `FAILED` instead of silently skipping them.
- Review task retry must be enforced by the backend service layer. `POST /api/review-tasks/{taskId}/retry` should accept only `FAILED` tasks, create a new queued task with the original review options, and write a `REVIEW_RETRY` audit event.
- `deploy/run-task-retry-e2e.ps1` runs the live API chain for this boundary: corrupt DXF upload, parse failure, retry creation, retry audit lookup, valid DXF completion, and finished-task retry rejection.
- Review task queue implementations should expose health details through `/api/health`; the default in-memory mode should report executor activity and queued count, and Redis mode should report queue key, processing key, worker status, Redis ping, queued count, and processing count.
- `deploy/run-redis-queue-e2e.ps1` starts a real Redis-compatible server, seeds a stale processing payload to verify startup recovery, boots an isolated backend in Redis queue mode, checks `/api/health` for `queue.mode=redis` and `queue.status=ok`, then runs `tools/e2e/run_golden_e2e.py --keep-going` so review tasks must be enqueued, consumed and completed through the Redis protocol queue.
- Object storage implementations should expose health details through `/api/health`; local mode should report root path writability, and S3 mode should report endpoint, bucket, cache root and bucket connectivity. Version file download should prefer `DrawingVersion.fileObjectKey` and fall back to legacy `filePath`; report download should prefer `ReportDocument.contentObjectKey` and fall back to database content only for legacy reports without an object key.
- `deploy/run-object-storage-e2e.ps1` starts a real MinIO server, boots an isolated backend in S3 mode, checks `/api/health`, then runs `tools/e2e/run_golden_e2e.py --evict-upload-cache` so version file download, review parsing and report attachment download must recover files from object storage instead of relying on upload/report caches.
- `deploy/run-compose-e2e.ps1` builds the Docker Compose stack, waits for CAD Worker, backend and frontend health, verifies `queue.mode=redis` through the Valkey container, and runs `tools/e2e/run_golden_e2e.py --keep-going`. With `-WithObjectStorage`, it also starts MinIO, expects `storage.mode=s3`, and evicts local caches during golden E2E.
- Review task detail UI should display the selected task status, stage, version, issue count, evidence count, ordered steps, timestamps, error message, and detail JSON summary.
- Frontend workflow UI should not create fake demo state. It may guide tab navigation and local selection, but all status values must come from authenticated API state, health checks, current selections, review tasks, issues, or generated reports.
- `OCR_PLACEHOLDER_TEXT` should generate an issue-level `OCR_TEXT` evidence reference with `sourceEvidenceId` when OCR text contains unfinished placeholders.
- `YOLO_TITLE_BLOCK_CAD_MISSING` should generate an issue-level `YOLO_SYMBOL` evidence reference with `sourceEvidenceId` when visual title-block evidence conflicts with CAD structured parsing.
- `SYMBOL_LAYER_STANDARD` should generate CAD entity evidence when identifiable welding, section, or revision symbol block references are placed outside `SYM-*` layers.
- `WELD_SYMBOL_CODE_REQUIRED` should generate CAD entity evidence only for each `WELD_SYMBOL` block reference whose CAD handle has no matching populated `WELD_CODE` attribute `geometry.parentHandle`. Legacy records without parent handles must retain the conservative version-level fallback.
- `SECTION_MARK_ID_REQUIRED` should generate CAD entity evidence only for each `SECTION_MARK` whose CAD handle has no matching populated section identifier. Controlled aliases are `SEC_ID`, `SECTION_ID`, `SEC_NO`, and `SECTION_NO`; tag separators and case may vary, but fuzzy text matching is forbidden.
- `PENETRATION_REINFORCEMENT_REQUIRED` should evaluate each geometrically reliable `PIPE-PENETRATION` opening independently. A circle must have a spatially associated larger reinforcement circle within the configured center tolerance, or an enclosing reinforcement boundary; a reinforcement at another location must not suppress the issue. If reinforcement candidates exist but none has usable geometry, the rule must avoid a definitive defect claim. This check proves CAD evidence association, not reinforcement strength or classification-society compliance.
- CAD entity evidence should persist the version-scoped CAD handle, anchor, and geometry bounds in `ReviewEvidence.location`.
- Rendered-version YOLO/OCR evidence should persist its top-left pixel bounds, image dimensions, render source, and raster-to-CAD transform. Issue-level evidence references must preserve the source location unchanged.
- Manually uploaded image evidence should retain raster bounds but must not claim a CAD transform without an explicit registration step.
- CAD Worker `/render` should return exact PNG viewport metadata in `X-ShipCAD-Render-Metadata`. Missing, invalid, or cached metadata without valid `modelBounds` must fail visibly instead of silently producing unmappable visual evidence.
- Browser `VIEWPORT` coordinates are derived from the current preview camera and are not persisted as authoritative evidence.
- `tools/checks/check_complex_dxf_dataset.py` verifies complex parser fixture provenance, hash stability, CAD parser summaries, HATCH bounds, CAD Worker render metadata, and nonblank PNG output.
- `tools/checks/check_dxf_viewer_dataset.mjs` verifies that `dxf-viewer` can parse the complex DXF fixtures and see required layers, blocks and entity types before the frontend build gate.
- `tools/datasets/validate_dataset_factory.py` verifies reviewed factory scenarios, deterministic generated DXF hashes, CAD parser summaries, and parser expectations before live E2E runs.
- `tools/e2e/run_dataset_factory_e2e.py` verifies the live two-version product path for generated CAD fixtures: V1 clean review, V2 revision-record traceability issue, previous-version context, authenticated file access, and structured version comparison.
- `tools/checks/check_external_dxf_candidates.py` and `tools/checks/check_external_dwg_candidates.py` keep third-party CAD files out of Git, validate pinned external manifests in CI, and perform opt-in local download/hash/parser checks. The DXF path additionally validates CAD Worker rendering and `dxf-viewer` parser compatibility; the DWG path validates LibreDWG conversion and structured parsing. Neither script assigns rule-compliance labels.
- Browser WebGL smoke for complex DXF fixtures should verify the product path `backend file endpoint -> frontend Blob URL -> DxfViewerPreview -> WebGL canvas`, including visible layer list, no official-preview failure state, and nonblank WebGL canvas pixels. Run `.\deploy\run-dxf-viewer-smoke.ps1` for the automated local smoke; it writes `.run/dxf-viewer-webgl-smoke.json` and `.run/dxf-viewer-webgl-smoke.png`. This is a release/demo check rather than a Canvas diagnostic fallback.
- Browser issue-focus smoke should verify the product path `ReviewIssue -> ReviewEvidence.location -> DxfViewerPreview focus/highlight`, not only generic drawing load. Run `.\deploy\run-dxf-issue-focus-smoke.ps1`; it uploads the `LAYER_NAME_STANDARD` golden case, creates a real review task, clicks the exact generated issue card through `data-issue-id`, waits for the "已聚焦问题" state, and verifies that red selected-issue pixels increase on the official WebGL canvas. This check proves issue定位闭环, not YOLO/OCR accuracy.
- `tools/checks/check_rule_golden_coverage.py` verifies that default seeded rules have positive and negative golden coverage, rejects unknown rule codes, and checks `expectedIssueCount` consistency before live E2E runs.
- `tools/e2e/run_golden_e2e.py` verifies these evidence checks for the golden DXF dataset, including exact issue count, entity layer/reference, optional exact CAD `geometryCenter`, optional mock Vision/OCR task orchestration, required `YOLO_SYMBOL`/`OCR_TEXT` evidence, and raster evidence coordinate spaces.
- `tools/e2e/run_multimodal_evidence_e2e.py` verifies the live API chain for review-task automatic rendering, task-scoped `YOLO_SYMBOL` and `OCR_TEXT` evidence, raster-to-CAD location transforms, issue-level location preservation, rule consumption, `sourceEvidenceId` references, AI explanations, and report output. Its default mock workers are deterministic integration substitutes; they do not validate real model accuracy.
- `tools/e2e/run_real_multimodal_worker_e2e.py` and `deploy/run-real-multimodal-worker-smoke.ps1` verify the real CAD render -> real Vision/OCR workers -> task-scoped evidence -> report path. This smoke uses a fixture known to produce at least one real `YOLO_SYMBOL` with the current checkpoint and requires the OCR task step to succeed. The smoke defaults to Tesseract capability checks and can use `-OcrEngine paddleocr` when the OCR Worker is started from `.venv-paddleocr2`; it does not require a specific visual rule such as title-block conflict, because that would turn current model/sample limitations into a false product claim.
- `deploy/run-paddleocr-smoke.ps1` starts OCR Worker from `.venv-paddleocr2`, forces `OCR_ENGINE=paddleocr`, verifies `/capabilities.defaultEngine=paddleocr`, and calls `/ocr` on a generated English-path sample image. This proves PaddleOCR engine wiring on the current Windows machine, not CAD-domain OCR accuracy.
- `deploy/run-ocr-quality-smoke.ps1` starts PaddleOCR OCR Worker, enables `original,scale2_gray,scale3_binary,scale3_sharpen` preprocessing, runs `tools/e2e/run_ocr_quality_e2e.py`, and fails below `--min-score 0.70`. It measures a small CAD-text regression set, not production OCR accuracy.
- `tools/e2e/run_demo_walkthrough.py` verifies one live rule-only review path, then uploads a second version and writes a human-readable Markdown summary for presentation and handoff checks.
- `tools/e2e/run_demo_walkthrough.py` also uploads a second DXF version, reviews it, calls `GET /api/versions/compare`, and records the version comparison summary in the walkthrough artifact.
- `tools/e2e/run_access_control_e2e.py` verifies role restoration through `/api/auth/me`, viewer read-only access, design engineer authoring boundaries, review expert separation, project membership grant/removal, cross-project HTTP 403 responses, administrator audit visibility, managed-user creation, own-password change, account disabling, logout, and immediate session invalidation.
- `ProjectAccessIntegrationTest` verifies project membership filtering and descendant authorization for drawings, versions, tasks, issues and reports, including `DATA_ACCESS_DENIED` auditing.
- `DatabaseMigrationTest` verifies clean H2 bootstrap, legacy non-empty schema adoption, enum normalization, unique constraints, foreign keys, and migration version tracking.
- `LocalObjectStorageServiceTest` verifies local object writes, path normalization and traversal rejection.

## 持续集成门禁

- `.github/workflows/ci.yml` 对每次 push 和 pull request 自动执行 Python Worker 测试、Spring Boot 后端测试、前端 UI 状态测试和 Vue 前端生产构建。
- Python 门禁统一收集 CAD、OCR 和 Vision Worker 测试；Vision 的基础测试不依赖模型权重，重点验证未配置模型和无效权重路径能够明确失败。
- Live API E2E 在 GitHub 托管的 Linux 环境中启动真实 CAD Worker 和后端，执行 golden dataset、复杂联合场景、dataset-factory 双版本追溯和审查任务失败重试验收。
- Live API E2E 无论成功或失败都保留服务日志和任务重试诊断文件 14 天，便于定位异步任务、解析或启动问题。
- `.github/workflows/dependency-review.yml` 在 pull request 中检查新增依赖，发现中危及以上漏洞时阻止通过；许可证结论仍需结合 `THIRD_PARTY_LICENSES.md` 人工复核。
- `.github/workflows/codeql.yml` 对 Java、JavaScript/TypeScript 和 Python 执行 CodeQL `security-extended` 查询，并每周执行一次计划扫描。
- `.github/workflows/secret-scan.yml` 使用校验过 SHA-256 的 Gitleaks CLI 扫描完整 Git 历史和当前工作目录，并上传脱敏 SARIF 诊断工件；不使用 `gitleaks-action`，避免组织仓库额外许可证要求和非开源 Action 依赖。
- `.github/workflows/sbom.yml` 使用 Syft 分别为后端、前端、CAD Worker、Vision Worker 和 OCR Worker 生成 SPDX JSON 组件 SBOM，作为开源发布、漏洞响应和许可证复核的依赖快照。
- `.github/dependabot.yml` 每周检查 GitHub Actions、Maven、npm、pip 和容器基础镜像更新；补丁与小版本按生态分组，大版本保持独立评估，禁止不经测试自动合并。
- `tools/checks/check_python_requirements.py` 要求 CAD、Vision 和 OCR Worker 的直接 Python 依赖必须用 `==` 显式锁定；传递依赖以 SBOM 和 CI 安装结果记录，后续如进入正式发布可升级为哈希锁定。
- `tools/checks/check_action_pins.py` 要求所有外部 GitHub Actions 引用固定到 40 位提交 SHA，并保留版本注释；Dependabot 负责后续升级提醒。
- `tools/checks/check_release_readiness.py` 汇总开源必需文件、工作树、remote、禁止文件、GitHub 文件大小、依赖/Action 固定、复杂 DXF 解析基线、外部 DXF/DWG manifest、规则 golden 覆盖、Vision 数据和秘密扫描状态；正式发布模式下缺少 remote 或存在失败项必须阻止发布。
- `tools/datasets/validate_vision_dataset.py` 校验四类 Phase 1 taxonomy、YOLO 目录、图像/标签配对、归一化边界框、许可证、来源、公开批准、复核状态、图像/DXF 哈希、类别计数、负样本及原图分组隔离。标准合成基线包含 200 个源组、9,176 张图像、12,552 个框和 1,600 张负样本图像；组级划分为 `140/30/30`，不存在跨 split 泄漏。
- 标准基线的独立 CAD 目标数为焊接符号 1,200、剖切符号 1,200、标题栏 200、修订栏 200；经过四种确定性渲染和切片后，训练观察数分别为 6,152、4,800、800、800。每类 800 的门禁针对训练观察，不等于独立真实图纸数量。
- `datasets/vision/positive_boost_generation.json` 和 `deploy/run-vision-positive-boost-smoke.ps1` 是 Phase 1 的小型正样本增强门禁。当前 smoke 生成 30 个源组、1,372 张图像、1,880 个框和 240 张负样本图像；训练观察数为焊接符号 920、剖切符号 720、标题栏 120、修订栏 120。该门禁用于快速验证新增正样本、切片标签和小规模重训输入，不代表真实船舶图纸识别准确率。
- 两次完整生成的 `manifest.json` SHA-256 均为 `A2A4CE43C3417F53F00D588F83A6B08DC079CC5E87672DE3057B908D2C0372DE`，用于证明当前版本配置和生成器的可复现性。合成数据指标只能证明工程链路和标签契约，不能证明真实船厂图纸上的模型精度。
- `tools/vision/summarize_vision_evaluation.py` 从既有 `.run/vision-training/phase1-evaluation/` 指标和 `datasets/vision/public_test_manifest.json` 生成 `.run/vision-training/phase1-evaluation-summary.md`，用于说明 YOLO 数据来源、合成/公开分域指标和当前域差距。该摘要不重新训练、不下载数据，并明确合成数据和公开测试数据不能混合成一个总体准确率。
- 上述 GitHub 安全能力只有在仓库发布到 GitHub 且启用 Actions、Dependency Graph 和 Code Security 后才会执行；本地存在配置文件不等于扫描已经通过。
- Docker Compose、MinIO、Redis/Valkey、DM8 和真实 YOLO 模型精度测试仍属于独立环境验收，不由基础 CI 伪造覆盖。

## 验收目标

- 一台 Windows 开发机可启动前端、后端、Worker。
- 上传 golden DXF 样例后，可通过审查任务队列生成规则问题、CAD 证据和知识条款证据。
- 问题状态可以流转到整改中、待复核和关闭，并保留可审计的整改时间线。
- 可导出包含 evidence chain 和 AI 辅助解释的审查报告。
- OpenAPI 文档可访问。

## Public Vision Test Gate

- `datasets/vision/public_test_manifest.json` must remain frozen, contain 20-30 reviewed samples, use immutable source revisions, record SHA-256 and explicit licenses, and remain source-group independent from the synthetic dataset.
- `datasets/vision/public_candidate_manifest.json` is a metadata-only candidate pool for future YOLO/OCR improvement. It must pass `tools/datasets/validate_public_vision_candidates.py`, keep candidates `manifest-only` and `candidate-unreviewed`, and must not be used as training data or accuracy evidence until rendered, licensed, annotated, hashed and reviewed. `tools/datasets/prepare_public_vision_candidates.py` may download pinned DXF candidates into `.run/vision-candidates/`, render PNG previews and write `annotation-candidates.json` for human/CVAT review; these runtime artifacts remain outside Git and do not count as reviewed labels. `tools/vision/diagnose_public_vision_candidates.py` may run the current YOLO model on those unlabeled PNGs and render prediction overlays, but its counts are model diagnostics rather than Precision, Recall or mAP. `tools/datasets/export_public_vision_negatives.py` may export no-prediction candidates into `.run/vision-reviewed-negatives/` with empty YOLO labels and `annotationStatus=reviewed-negative`; this helps false-positive control only and cannot replace positive annotations. `tools/vision/create_vision_annotation_task.py` and `docs/datasets/vision-annotation.md` define the positive-label review path; model predictions or negative samples must never be promoted to ground truth without human review.
- `tools/datasets/build_public_vision_test.py` must rebuild the ignored runtime set from the manifest, verify source hashes, render every DXF, and produce one reviewed `title_block` label per current Oxcart sample.
- `tools/datasets/validate_public_vision_test.py --require-files` and `tools/datasets/validate_vision_dataset.py --root .run/public-vision-test --require-samples` must both pass before formal evaluation.
- Evaluation must report synthetic validation, synthetic test and public test as separate domains. It must never average them into one headline score.
- The current public set measures `title_block` only. `welding_symbol`, `section_marker` and `revision_block` must remain visible as `not_measured`, not silently omitted or assigned zero-valued accuracy.
- The current 24 drawings come from one public engineering repository. This establishes an independent compatibility and title-block generalization check, but not ship-domain, shipyard, classification-society or general CAD accuracy.
- A one-epoch smoke checkpoint validates the training and evaluation pipeline only. Its metrics must not be published as a deliverable model claim.

## YOLOv8 Phase 1 Baseline Gate

- `docs/baselines/yolov8-phase1.md` records the standard `shipcad-yolov8n-phase1` checkpoint, dataset hashes, environment, per-class metrics, latency, domain gap and generated artifact links.
- The standard checkpoint SHA-256 is `c75db9d387286f23cc17f8e3d9c8ec5f5dba5cf5114e57bd8d981ad6e8ac4bba`.
- Synthetic validation, synthetic test and public test metrics must remain separate. Do not average public and synthetic scores into one headline metric.
- Public-test `title_block` performance is currently zero: Precision `0.0000`, Recall `0.0000`, mAP50 `0.0000`, mAP50-95 `0.0000`, with 1 false positive and 24 false negatives. This is a required baseline finding and must not be hidden by fallback logic.
- Public-test `welding_symbol`, `section_marker` and `revision_block` remain `not_measured` until reviewed labels exist for those classes.
- The baseline proves the YOLO training/evaluation/Worker integration path. It does not prove real shipyard drawing accuracy, ship-domain coverage, or classification-society compliance.
- Any future model update must rerun `tools/vision/evaluate_vision_baseline.py` against the same frozen public test set and update the baseline document before changing model claims.

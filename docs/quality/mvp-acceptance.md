# MVP 本地验收记录

记录日期：2026-06-12

本文档记录当前本地 MVP 的实际验收结果。它不是发布公告，也不表示生产环境已经完成压测；它用于证明当前项目已经具备可演示、可复查、可继续演进的本地交付基线。

## 验收结论

当前本地 MVP 主链路验收通过：

```text
上传 DXF
  -> 创建图纸版本
  -> CAD Worker 解析
  -> 审查任务执行
  -> 规则问题生成
  -> ReviewEvidence 证据链
  -> dxf-viewer 正式预览加载
  -> 问题定位高亮
  -> 整改闭环
  -> 报告生成与下载
  -> 版本对比
```

当前可以作为课程演示、项目讲解和后续开源发布前的本地验收基线。

## 已执行验收

| 类别 | 命令或脚本 | 结果 |
| --- | --- | --- |
| 一键 MVP 验收 | `.\deploy\run-mvp-acceptance.ps1 -WaitSeconds 240` | 9/9 steps passed；99.07 秒；结束后服务自动清理 |
| CAD Worker 单元测试 | `.\.venv\Scripts\python.exe -m pytest cad_worker\tests -q` | 17 passed |
| 后端测试 | `.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml test -q` | 通过 |
| 前端构建 | `npm run build` | 通过；存在大 chunk 警告 |
| 工具测试 | `.\.venv\Scripts\python.exe -m pytest tools\tests -q` | 35 passed |
| 复杂 DXF parser/render | `.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py` | 4 samples validated |
| dxf-viewer parser 兼容 | `node tools\checks\check_dxf_viewer_dataset.mjs` | 4 samples parsed |
| 外部 DXF 候选 | `.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py --refresh` 和 `node tools\checks\check_external_dxf_viewer_candidates.mjs` | 2 samples validated；Baby AUV 与 RC boat hull 均完成解析、渲染和 parser 兼容检查 |
| 外部 DWG 候选 | `.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py --refresh` | 3 official LibreDWG samples validated；覆盖 DWG 解码、`dwg2dxf` 转换和结构化解析 |
| 健康检查 | `.\deploy\test-health.ps1` | backend、OpenAPI、CAD Worker、capabilities、frontend 均 OK |
| Golden E2E | `.\deploy\run-demo.ps1` | 20/20 cases passed |
| 失败任务重试 E2E | `.\deploy\run-task-retry-e2e.ps1 -PollSeconds 60` | 通过；原任务、PARSE 步骤和重试任务均返回脱敏 `CAD_DXF_INVALID` |
| 演示走查 | `.\deploy\run-demo-walkthrough.ps1` | 通过；两版审查任务均 FINISHED，6 个问题，3 条整改记录，报告与版本对比均生成 |
| DWG 演示走查 | `.\deploy\run-demo-walkthrough.ps1 -Sample '.run\external-dwg-candidates\sample_2018.dwg' -RightSample '.run\external-dwg-candidates\example_2013.dwg'` | 通过；两版 DWG 均经 LibreDWG 进入审查链路，3 个问题，3 条整改记录，报告和版本对比均生成 |
| 正式预览 smoke | `.\deploy\run-dxf-viewer-smoke.ps1 -ReuseRunning -WaitSeconds 240 -BrowserDebugPort 9345` | 通过；13 layers，nonWhiteRatio=0.171807 |
| 问题聚焦 smoke | `.\deploy\run-dxf-issue-focus-smoke.ps1 -ReuseRunning -WaitSeconds 240 -BrowserDebugPort 9346` | 通过；rule=LAYER_NAME_STANDARD，redIncrease=5308 |
| Release preflight | `.\.venv\Scripts\python.exe tools\checks\check_release_readiness.py` | ready=true；15 checks，1 warning |
| MVP 工件检查 | `.\.venv\Scripts\python.exe tools\checks\check_mvp_acceptance.py` | 4/4 checks passed |

## 验收工件

最新本地工件位于 `.run/`：

- `.run/mvp-acceptance/mvp-acceptance-20260612-141433.json`
- `.run/mvp-acceptance/mvp-acceptance-20260612-141433.md`
- `.run/release-preflight.json`
- `.run/demo-walkthrough-20260612-141520.md`
- `.run/dxf-viewer-webgl-smoke.json`
- `.run/dxf-viewer-webgl-smoke.png`
- `.run/dxf-viewer-issue-focus-smoke.json`
- `.run/dxf-viewer-issue-focus-smoke.png`
- `.run/task-retry-e2e/task-retry-e2e-20260612-141549.md`

其中 `tools/checks/check_mvp_acceptance.py` 会检查 release preflight、demo walkthrough、正式 WebGL 预览 smoke 和问题聚焦 smoke 是否存在且通过。

`deploy/run-mvp-acceptance.ps1` 现作为本地 MVP 总门禁：默认自行启动并停止核心服务，按顺序执行 Golden E2E、复杂联合场景、完整业务走查、正式预览、问题聚焦、失败任务重试、release preflight 和工件总检。本次运行的 9 个步骤全部通过，仅保留“当前分支不是默认分支”的 1 条 release preflight 警告。该结果不替代 MinIO、Redis/Valkey、DM8、Docker Compose、真实 DWG、真实 YOLO/OCR 模型和生产性能的独立验收。

最新 walkthrough 使用 `invalid_ship_section.dxf` 和 `valid_ship_section.dxf` 创建同一图纸的 V1/V2：两次审查任务均完成，V1 生成 6 个问题，问题整改经历开始整改、提交复核和关闭三个阶段；系统成功生成并下载审查报告，同时返回实体、图层、文字和风险提示组成的版本差异摘要。

## 本轮修复

验收过程中发现 `deploy/run-demo.ps1` 暴露了 `-VisionPort` 和 `-OcrPort` 参数，但没有传递给 `tools/e2e/run_golden_e2e.py` 的 mock worker 参数。本机 9200 被 `cpolar` 占用、9210 被 QQ 占用时，会导致 golden E2E setup 阶段报 `[WinError 10013]` 或端口绑定错误。

已修复：

- `deploy/run-demo.ps1` 将 `-VisionPort/-OcrPort` 传给 `--mock-vision-port/--mock-ocr-port`。
- `tools/tests/test_run_demo_script.py` 固化该行为，避免后续回退。

推荐在端口冲突时使用：

```powershell
.\deploy\start-dev.ps1 -Force -VisionPort 9110 -OcrPort 9220 -WaitSeconds 240
.\deploy\run-demo.ps1 -VisionPort 9110 -OcrPort 9220
```

本轮安全复查还发现 CAD Worker 曾将客户端上传文件名直接拼接到临时目录。现已统一加固 `/parse` 和 `/render`：

- 包含 `/` 或 `\` 的目录型文件名返回 HTTP 400。
- 通过扩展名校验后，服务端使用 UUID 文件名在 `TemporaryDirectory` 内保存上传内容。
- 原文件名不再参与本地路径拼接；DXF/DWG 类型和 20MB 限制保持不变。
- `cad_worker/tests/test_api.py` 覆盖解析、渲染两个入口的路径拒绝和服务端临时文件名行为。

损坏 CAD 文件的错误传播也已收口：

- CAD Worker 对损坏 DXF 返回 HTTP 422 和 `CAD_DXF_INVALID` / `CAD_DXF_RENDER_INVALID` 结构化错误。
- LibreDWG 或渲染依赖不可用返回 HTTP 503 和稳定依赖错误码。
- Spring `CadWorkerClient` 只保存错误码和安全说明；非 JSON 或旧格式响应降级为仅包含 HTTP 状态的 `CAD_WORKER_ERROR`。
- 任务重试 E2E 已证明原任务、PARSE 失败步骤和重试任务均记录 `CAD_DXF_INVALID: DXF 文件结构无效或已损坏`，未出现临时路径。

本轮 DWG 基线也完成了加固：

- LibreDWG 0.13.4 官方 Windows 包已下载到 `.tools/downloads/libredwg-0.13.4/` 并校验 SHA-256，解压后的运行路径为 `.tools/libredwg-0.13.4/`。
- `cad_worker/app/dwg_adapter.py` 不再使用 `dwg2dxf --minimal`，避免转换后丢失仍被 `INSERT` 引用的块定义。
- `cad_worker/app/renderer.py` 显式按白色背景设置 DXF 布局颜色，避免 ACI 7 实体在白底渲染中变成不可见白线。
- `deploy/start-dev.ps1` 现在会把 `-BackendPort` 显式传给 Spring Boot，避免脚本指定端口但后端仍启动在默认 8080。
- `datasets/external/dwg_manifest.json` 和 `tools/checks/check_external_dwg_candidates.py` 固化官方 LibreDWG DWG 样例的来源、许可证、SHA-256 和解析期望。

本轮一键验收复跑时还暴露了 mock Vision/OCR Worker 的稳定性问题：Java `RestClient` 上传渲染 PNG 时可能使用 chunked multipart body，旧 mock handler 只消费 `Content-Length`，在 Windows 下会偶发连接重置。现已让 `tools/e2e/run_golden_e2e.py` 和 `tools/e2e/run_multimodal_evidence_e2e.py` 的 mock worker 完整消费 chunked 请求体，并用 `tools/tests/test_mock_worker_body_consumption.py` 固化回归。

## 可演示功能范围

- 登录与角色权限。
- 项目、图纸、版本管理。
- DXF 上传、解析和版本存档。
- DWG 经 LibreDWG 转 DXF 后复用解析链路，前提是本机安装 `dwg2dxf`。
- 审查任务队列、阶段和步骤状态。
- Easy Rules 确定性审查。
- 问题清单、证据链、AI 辅助解释。
- dxf-viewer 正式预览、图层展示、问题聚焦和高亮。
- 整改开始、提交复核、关闭和时间线。
- 报告生成、Markdown 复制和服务端附件下载。
- 版本差异摘要、风险提示和复核重点。
- 统计看板、管理员用户管理和审计日志。

## 数据集扩充记录

当前复杂 DXF parser/render 基线已包含 4 个自造合成样例：

- `complex_ship_section.dxf`：船体剖面、肋位、纵骨、剖面填充、尺寸、标题栏属性和焊接符号。
- `dense_deck_grid.dxf`：密集甲板网格、重复肋位、纵向构件、设备开孔、HATCH 面板和重复符号。
- `bulkhead_penetration_plan.dxf`：水密舱壁、管路穿舱开孔、加强圈、管路中心线、剖面标记、尺寸和焊接符号。
- `bulkhead_multi_defect_review.dxf`：与干净舱壁图同源的复杂变体，故意加入占位文本、错误尺寸图层、错误符号图层、缺失焊接编码和缺失剖面编号。

全部样例都用于验证解析、渲染和正式预览兼容性。其中前三个干净样例不单独承担逐条规则真值；`bulkhead_multi_defect_review.dxf` 通过 `datasets/scenarios/expected.json` 明确标注5类受控缺陷，承担复杂联合审查真值。

外部 CAD 候选采用“只记录元数据，不提交第三方图纸文件”的方式管理：

- `datasets/external/manifest.json` 当前记录 2 个开源 DXF 候选，覆盖较复杂图层、实体类型和 `dxf-viewer` parser 兼容。
- `datasets/external/dwg_manifest.json` 当前记录 3 个官方 LibreDWG DWG 回归文件，覆盖 DWG 解码、`dwg2dxf` 转换和结构化解析。
- 这组外部样例是兼容性回归输入，不是“合规/违规”标注数据；规则真值仍以 `datasets/rules/expected.json` 为准。

当前规则 golden dataset 已扩展到 20 个样例。本轮新增 `penetration_partial_reinforcement.dxf`：同一图纸包含两个 `PIPE-PENETRATION` 开孔，仅中心为 `(45, 42)` 的开孔具有同心 `REINF-DOUBLER` 加强圈。`PENETRATION_REINFORCEMENT_REQUIRED` 必须只报告中心为 `(95, 42)` 的未补强开孔，E2E 通过 `geometryCenter` 严格验证问题实体。该规则现按中心、半径和边界逐实例关联；补强候选缺少可解析几何时保持保守，不把“无法判断”伪装成确定缺陷。该能力只验证补强 CAD 表达的空间关联，不代表已完成船级社补强面积、厚度或强度计算。

此前加入的 `section_mark_missing_id.dxf` 继续验证剖面标记逐实例编号关联：同一图纸包含两个 `SECTION_MARK`，一个通过 `geometry.parentHandle` 关联 `SEC_ID=A-A`，另一个没有自己的剖面编号。`SECTION_MARK_ID_REQUIRED` 支持 `SEC_ID`、`SECTION_ID`、`SEC_NO`、`SECTION_NO` 的受控别名；`weld_symbol_missing_code.dxf` 同样保留焊接符号逐实例编码关联测试。

## 复杂联合审查场景

本轮新增 `datasets/scenarios/expected.json` 和 `deploy/run-complex-review-e2e.ps1`，将 3 个自造复杂船舶 DXF 纳入真实业务链路验收。场景严格检查规则代码和问题数量，并复用 golden E2E 的上传、解析、任务步骤、证据、报告和下载断言。

场景首次运行发现 3 张复杂图均存在图层规则误报。核查后确认规则没有错误，问题来自合成数据：生成器预建了未使用业务图层，并使用了不符合当前受控前缀的 `HATCH-SECTION`、`EQUIP-OUTLINE`。现已改为按场景创建实际使用图层，并统一使用 `H-SECTION`、`E-OUTLINE`。修复后 3/3 复杂场景均无非预期问题，解析/渲染与 `dxf-viewer` parser 门禁继续通过。

该场景结果只说明当前自造图纸符合当前 MVP 确定性规则，不代表船级社规范认证。

本轮进一步加入复杂多缺陷场景。`bulkhead_multi_defect_review.dxf` 在同一张图中包含5个独立缺陷，严格E2E要求返回恰好5个问题及对应实体证据；焊接和剖面完整性问题还必须证明缺陷实例没有自己的属性、同时存在属性完整的兄弟实例。当前4/4复杂场景通过，其中3个干净场景为0问题，多缺陷场景准确命中5个预期规则。

## 不能承诺的范围

- 真实 YOLOv8 模型精度尚未建立，因为 `datasets/vision/` 当前为 `0 images / 0 boxes`。
- 当前 Vision/OCR 自动 E2E 使用 deterministic mock worker 验证编排，不验证真实模型准确率。
- 当前规则库不是完整船级社规范库。
- 未完成百兆级图纸、多人高并发、备份恢复和高可用压测。
- DWG 能力受 LibreDWG 安装状态和 DWG 文件版本影响；官方 LibreDWG 回归样例中的关闭图层不用于承诺非空视觉预览覆盖。
- GitHub 发布、Release、CodeQL 托管结果、Dependency Review 和线上安全状态仍是发布阶段事项。

## 下一步

1. 保持主链路稳定，不再随意扩大范围。
2. 按 `docs/guides/user-guide.md` 复核用户操作与证据链，并记录对应工程验收结果。
3. 继续扩充公开授权或自造 DXF/DWG 样例，提高解析、预览和性能覆盖。
4. 为 YOLOv8 准备首批可公开标注数据，而不是急于训练无来源的数据。
5. 主链路和材料确认后，再回到 GitHub 发布清单。

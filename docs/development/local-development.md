# 本地开发与服务启动

工具已统一放在当前项目 `.tools` 目录，Python 依赖放在 `.venv`。


推荐使用开发脚本启动核心链路：

```powershell
# 启动 CAD Worker、Spring Boot 后端和 Vue 前端
.\deploy\start-dev.ps1

# 启动时同时拉起 Vision/OCR Worker
.\deploy\start-dev.ps1 -WithVision -WithOcr

# 使用 PaddleOCR 作为 OCR Gateway 主力引擎（需要 .venv-paddleocr2）
.\deploy\start-dev.ps1 -WithOcr -OcrEngine paddleocr

# 如果只需要跑后端验收，不启动前端
.\deploy\start-dev.ps1 -NoFrontend
```

常用运维脚本：

```powershell
# 一键启动并验收完整 MVP 主链路，结束后自动停止本次启动的服务
.\deploy\run-mvp-acceptance.ps1

# 复用已经运行的服务，不接管其生命周期
.\deploy\run-mvp-acceptance.ps1 -ReuseRunning

# 验收后保留本次启动的服务，便于人工检查
.\deploy\run-mvp-acceptance.ps1 -KeepRunning

# 检查后端、OpenAPI、CAD Worker、前端和可选 Worker 健康状态
.\deploy\test-health.ps1
.\deploy\test-health.ps1 -IncludeVision -IncludeOcr

# 跑完整 golden dataset 演示验收
.\deploy\run-demo.ps1

# 生成双版本 Markdown 演示走查摘要（输出到 .run/）
.\deploy\run-demo-walkthrough.ps1

# 验证 dataset factory 生成的 V1/V2 修订记录追溯链路
.\deploy\run-dataset-factory-e2e.ps1

# 验证四类角色权限边界和审计日志
.\deploy\run-access-control-e2e.ps1

# 跑 golden dataset + mock Vision/OCR 多模态验收
.\deploy\run-demo.ps1 -Multimodal

# 校验真实 YOLOv8 Worker 模型可加载并返回检测结构
.\deploy\run-real-yolo-smoke.ps1

# 校验真实 OCR Worker 能找到 Tesseract 并返回文字区域结构
.\deploy\run-real-ocr-smoke.ps1

# 校验 PaddleOCR Gateway 主力引擎（使用 .venv-paddleocr2 + PaddleOCR 2.10.0）
.\deploy\run-paddleocr-smoke.ps1

# 跑自动渲染 + Vision + OCR + Rules + 报告的多模态演示验收
.\deploy\run-multimodal-demo-smoke.ps1

# 跑真实 CAD 渲染 + 真实 Vision/OCR Worker + 任务级证据 + 报告的多模态接入验收
.\deploy\run-real-multimodal-worker-smoke.ps1

# 若当前 OCR Worker 使用 PaddleOCR Gateway 主力引擎
.\deploy\run-real-multimodal-worker-smoke.ps1 -OcrEngine paddleocr

# 跑真实 MinIO/S3 对象存储验收，会临时启动独立 MinIO 和后端
.\deploy\run-object-storage-e2e.ps1

# 跑真实 Redis 协议队列验收，会临时启动便携 Redis 和独立后端
.\deploy\run-redis-queue-e2e.ps1

# 验证坏DXF失败、失败任务重试、完成任务拒绝重试和审计日志
.\deploy\run-task-retry-e2e.ps1

# 跑 Docker Compose 容器栈验收，会构建后端、前端、CAD Worker 并使用 Valkey 队列
.\deploy\run-compose-e2e.ps1

# 停止由 start-dev.ps1 启动的开发服务
.\deploy\stop-dev.ps1
```

`start-dev.ps1` 会把运行状态和日志写入 `.run/`，该目录仅用于本地运行，不进入仓库。

`run-mvp-acceptance.ps1` 会依次验证 Golden 审查、双版本业务走查、正式 `dxf-viewer` 预览、问题定位高亮、失败任务重试和验收工件，并把 JSON/Markdown 汇总写入 `.run/mvp-acceptance/`。任一步失败都会阻止通过，不会用 Canvas 或其它兜底掩盖正式预览错误。该命令不替代 MinIO、Redis/Valkey、DM8、Docker Compose、真实 DWG 兼容性、真实 YOLO/OCR 模型和生产性能的独立验收。

手动启动方式如下：

```powershell
# 1. 启动 CAD Worker，用于 DXF / DWG 解析
.\.venv\Scripts\python.exe -m uvicorn cad_worker.app.main:app --host 127.0.0.1 --port 9000

# 2. 可选：启动 YOLOv8 Vision Worker
# 需要先安装 vision_worker/requirements.txt 并配置 YOLO_MODEL_PATH
.\.venv\Scripts\python.exe -m uvicorn vision_worker.app.main:app --host 127.0.0.1 --port 9100

# 3. 可选：启动 OCR Worker
# 需要先安装 ocr_worker/requirements.txt 和 Tesseract OCR
.\.venv\Scripts\python.exe -m uvicorn ocr_worker.app.main:app --host 127.0.0.1 --port 9200

# 3b. 可选：使用 PaddleOCR 主力引擎启动 OCR Worker
$env:OCR_ENGINE="paddleocr"
$env:PADDLEOCR_LANG="ch"
.\.venv-paddleocr2\Scripts\python.exe -m uvicorn ocr_worker.app.main:app --host 127.0.0.1 --port 9200

# 4. 启动 Spring Boot 后端
$env:JAVA_HOME=(Resolve-Path .tools\jdk-17).Path
$env:SPRING_PROFILES_ACTIVE="dev"
.\.tools\maven\bin\mvn.cmd -f backend-spring\pom.xml spring-boot:run

# 5. 启动 Vue 前端
cd frontend-vue
npm run dev
```

访问地址：

- 前端：http://127.0.0.1:5173
- 后端 API：http://127.0.0.1:8080
- OpenAPI：http://127.0.0.1:8080/swagger-ui.html
- CAD Worker：http://127.0.0.1:9000/docs
- Vision Worker：http://127.0.0.1:9100/docs
- OCR Worker：http://127.0.0.1:9200/docs

健康检查：

- 核心健康接口：http://127.0.0.1:8080/api/health
- 前端系统状态页：登录前后均可在“系统状态”查看后端、数据库、审查任务队列、OpenAPI、CAD Worker 和可选 Vision/OCR Worker 状态
- PowerShell 检查：`.\deploy\test-health.ps1`

本地开发默认账号：

```text
admin / admin123       系统管理员
expert / expert123     审图专家
engineer / engineer123 设计工程师
viewer / viewer123     只读访客
```

这些账号只会在 `dev` Profile 下初始化，供本地开发和自动化验收使用。`start-dev.ps1` 与当前 Docker Compose 开发编排会显式启用该 Profile；生产环境不得启用它。

系统现已使用数据库持久化会话：客户端只持有随机 Token，数据库只保存 Token 的 SHA-256 摘要。会话默认 8 小时过期，注销、修改密码、管理员重置密码、停用账号或变更角色都会立即撤销相关会话。

生产环境首次启动时，必须通过环境变量创建初始管理员。初始化只会在用户表为空时执行，创建成功后应从运行环境中移除明文密码：

```powershell
$env:SPRING_PROFILES_ACTIVE="prod"
$env:SHIPCAD_DATASOURCE_URL="jdbc:dm://dm8.example.internal:5236"
$env:SHIPCAD_DATASOURCE_USERNAME="SHIPCAD"
$env:SHIPCAD_DATASOURCE_PASSWORD="ReplaceWithDatabasePassword"
$env:SHIPCAD_REVIEW_QUEUE_MODE="redis"
$env:SHIPCAD_REDIS_HOST="valkey.example.internal"
$env:SHIPCAD_REDIS_PORT="6379"
$env:SHIPCAD_OBJECT_STORAGE_MODE="s3"
$env:SHIPCAD_S3_ENDPOINT="http://minio.example.internal:9000"
$env:SHIPCAD_S3_BUCKET="shipcad-artifacts"
$env:SHIPCAD_S3_ACCESS_KEY="ReplaceWithAccessKey"
$env:SHIPCAD_S3_SECRET_KEY="ReplaceWithSecretKey"
$env:SHIPCAD_BOOTSTRAP_ADMIN_USERNAME="admin"
$env:SHIPCAD_BOOTSTRAP_ADMIN_PASSWORD="ReplaceWithStrongPassword123"
$env:SHIPCAD_BOOTSTRAP_ADMIN_DISPLAY_NAME="系统管理员"
```

生产密码要求为 10-128 个字符，并同时包含字母和数字。首次启动前必须按 `deploy/database/README.md` 在空 DM8 模式中依次执行版本脚本；生产 Profile 使用达梦 JDBC Driver 和基于官方 Hibernate 6.6 方言的项目适配层，并通过 `ddl-auto=validate` 拒绝不完整结构。

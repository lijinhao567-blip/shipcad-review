# ShipCAD Review

面向船舶设计审图组的 CAD 图纸智能审查与版本管理平台，采用 AGPL-3.0 开源许可证。以 DXF 结构化解析、确定性规则和可追踪证据为主线，提供图纸版本、审查任务、问题整改、版本对比与审查报告；AI 用于基于证据的解释和摘要。

## 工程结构

```text
frontend-vue/       Vue 3 / TypeScript 审图界面
backend-spring/     Spring Boot 业务 API、权限、任务与规则
cad_worker/        FastAPI / ezdxf 解析、渲染与 DWG 转换适配
vision_worker/     YOLO 视觉证据服务
ocr_worker/        OCR Gateway 与引擎适配
datasets/          可回归的合成样例、规则标准与来源清单
samples/           小型工程样例
deploy/            服务启动、验收与容器部署入口
tools/             按用途分类的检查、E2E、数据集、视觉、环境工具
experiments/       与正式链路隔离的技术评估
docs/              架构、开发、运维、数据集与质量文档
.github/           CI、安全扫描与依赖检查
```

课程报告、模板、评分表和配图提示词不属于工程内容。依赖、模型、上传图纸、数据库、密钥与运行日志也不提交；恢复范围见[恢复开发说明](docs/development/recovery.md)。

## 开始开发

已有本地工具和正常的 Python 环境时，从工程根目录启动：

```powershell
.\deploy\start-dev.ps1
```

默认提供 CAD Worker、后端和前端；视觉/OCR 可按需启用：

```powershell
.\deploy\start-dev.ps1 -WithVision -WithOcr
.\deploy\test-health.ps1
.\deploy\stop-dev.ps1
```

首次 clone 不含 `.tools/`、`.venv/` 和模型。先按[恢复开发说明](docs/development/recovery.md)准备环境，再启动服务。参数与手动启动见[本地开发](docs/development/local-development.md)。

本机整理时发现原 `.venv` 依赖的 Python 已被移除，恢复说明列出了重建方式。

## 验证

```powershell
cd frontend-vue
npm run test:ui
npm run build
cd ..
.\.venv\Scripts\python.exe -m pytest cad_worker/tests vision_worker/tests ocr_worker/tests tools/tests -q
.\.venv\Scripts\python.exe tools/checks/check_release_readiness.py --allow-dirty
```

Python 命令需要正常的环境。完整测试命令和前提见[测试说明](docs/quality/testing.md)。部署脚本保留稳定入口；工具新路径见[工具索引](tools/README.md)。

## 工程文档

| 内容 | 入口 |
| --- | --- |
| 架构与边界 | [架构总览](docs/architecture/overview.md) |
| 数据库与证据 | [数据库](docs/architecture/database.md)、[证据模型](docs/architecture/evidence-model.md) |
| 能力与限制 | [能力说明](docs/architecture/capabilities.md) |
| 审图操作 | [用户指南](docs/guides/user-guide.md) |
| 环境与恢复 | [恢复开发](docs/development/recovery.md) |
| GitHub Desktop | [更新步骤](docs/development/github-desktop.md) |
| 数据集与验证 | [数据集规范](docs/datasets/specification.md)、[质量验证](docs/quality/verification.md) |
| 部署 | [容器部署](docs/operations/containers.md) |
| 全部文档 | [文档索引](docs/README.md) |

## 架构约束与许可证

上传存档与异步审查分离；正式 DXF 预览使用 `dxf-viewer`，失败时显式暴露错误；规则结论来自解析和证据，不按文件名硬编码。YOLO/OCR 模型准确率、真实 DWG 兼容性和生产性能需要各自验证。

生产环境使用独立凭据和数据范围控制。真实客户图纸、私有数据、模型和敏感配置不进入仓库。许可证见 [LICENSE](LICENSE)，依赖说明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。

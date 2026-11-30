# ShipCAD 工程整理与 GitHub Desktop 上传准备

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. 用户已确认整理目录、脚本、文档和备份，保留业务行为；另明确要求仓库只保留工程内容。

**Goal:** 保留所有待上传工程成果，分类开发入口与文档，移出课程材料，提供 GitHub Desktop 更新与恢复指引。

**Architecture:** 保留 frontend-vue、backend-spring、cad_worker、vision_worker、ocr_worker 的服务边界。脚本按用途组织并修正调用、导入和 CI 路径。运行数据、模型和课程材料单独备份，不进入源码仓库。

**Tech Stack:** Vue/TypeScript、Spring Boot、Python/FastAPI、PowerShell、Git。

## Task 1: Preserve current work and establish baseline

- [x] 记录 HEAD、origin/main、工作树修改、untracked 文件和所有 worktree 的提交。
- [x] 在项目外 `D:\Desktop\shipcad-review-private-backup` 保存整理前 tracked/untracked 工程内容、差异及课程材料清单；排除依赖缓存。备份文件生成 SHA256 清单。
- [x] 保存 data、models 和本地环境配置；保留数据库与上传文件。目录移动前检查所有源和目标都在明确授权范围内。
- [x] 运行 frontend test:ui/build 与 Python workers/tools 测试作为基线。测试缓存、临时文件写入项目 `.run`。

## Task 2: Organize engineering command scripts

- [x] 按 checks、e2e、datasets、vision、environment 分组 CLI，保留 dataset_factory、vision_training 等 Python 库边界和集中测试目录。
- [x] 修正移动后的项目根路径计算、Python 导入、PowerShell/Node 调用及 GitHub Actions 路径；不修改审查业务行为，不改数据集追溯记录的历史含义。
- [x] 添加 tools/README.md，说明各分类和常用入口；给出旧入口到新入口的对应关系。
- [x] 运行 tools 测试、脚本静态语法检查及依赖/安全配置检查，确保不存在指向已移动脚本的活动调用。

## Task 3: Separate coursework and organize engineering documentation

- [x] 将根目录课程 Word/PPT/Excel、课程报告提示词及课程演示文档移到独立备份，不上传；检查文档中实际引用后修正。
- [x] 工程文档按 architecture、development、operations、datasets、quality 等职责分类，保留稳定索引和相对链接；已完成的工程计划归档为工程历史。
- [x] 更新 README、AGENTS 中过时的课程路径和首次发布说明，保留项目定位、安全、D 盘和架构约束。
- [x] 加强 .gitignore，排除本地临时目录、日志、依赖、密钥、模型、数据库和课程文件；不隐藏有效新源码。
- [x] 检查独立 worktree 的未合并工程成果，保存到备份，必要的工程说明整合进当前文档。
- [x] 写明 GitHub Desktop 的 Add local repository → Commit → Fetch origin → Push origin；已有 origin 不创建新仓库，不强推。

## Task 4: Verify and hand off

- [x] 重新运行 frontend test:ui/build、Python workers/tools、Spring 测试及工程静态检查。失败按基线区分，不宣称未经执行的端到端或全新环境测试通过。
- [x] 校验整理前业务源码修改未丢失，工程候选清单无课程/密钥/缓存/数据库；对当前工作树和未上传提交检查文件大小。
- [x] 独立 reviewer 先做范围/需求审查，再做路径、导入、CI 和备份可靠性审查，修复实质问题后复核。
- [x] 给出目录变化、验证结果、备份位置及 GitHub Desktop 更新步骤。保留本地项目，待用户上传并验证恢复后再清理；不替用户执行 push 或删除整个工程。

## Execution constraints

本次用户指定用 GitHub Desktop 上传，因此不自动暂存、提交、重命名分支或推送；让用户能在 Desktop 中查看完整改动。已有 86 个本地领先提交以及未提交前后端改动必须保留。所有生成文件、缓存和备份在 D 盘。无新增下载时不追加虚假的下载记录。

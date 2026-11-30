# 工程整理核验记录（2026-11-30）

## 范围

用户确认整理目录、脚本、文档和备份，保留业务行为；当前仓库文件树只保留工程内容，不含课程交付材料。没有拆分大型前端/后端业务文件，也没有改变 CAD、规则审查、权限或 UI 行为。

41 个 CLI 移到 `tools/checks`、`e2e`、`datasets`、`vision`、`environment`。Python 库目录与集中测试保留。同步修正根路径计算、导入、CI、部署和文档调用；旧新路径见 `tools/README.md`。

50 份工程文档按职责分类，README 详细内容拆到开发、测试、架构和运维文档；新增 `docs/README.md` 作为索引。17 份课程材料移到项目外归档，不进入当前候选提交。

## 已执行的基线与脚本验证

- 前端：39 项测试通过，Vue/TypeScript/Vite 构建通过；有原有大 chunk 提示。
- Python CAD/Vision/OCR workers：57 项测试通过。
- Spring 后端：71 项测试通过，无失败、错误或跳过。
- 工具：183 项测试在脚本移动前、移动后均通过。
- 移动后工具：37 个 Python 模块导入、31 个 CLI 帮助、4 个 JavaScript 语法检查、12 项离线检查通过。

部分 pytest 安全测试要求临时目录位于工程外，因此工具测试使用 D 盘外部 basetemp。测试生成器会重写四个样例文件，测试后已恢复整理前的精确字节，不把测试副作用作为业务修改。

本机原 Python 虚拟环境启动器引用的 Python 安装已不存在。没有重新下载依赖；测试使用已有兼容 CPython 3.13.9 加载 `.venv/Lib/site-packages`。这证明测试结果，不代表损坏的 `.venv/Scripts/python.exe` 已修复。重建方式见 [恢复环境](../development/recovery.md)。

## 私人备份与恢复边界

备份目录：`D:\Desktop\shipcad-review-private-backup`。

- 整理前有效源码 ZIP：476 个文件，已校验 ZIP 完整性与清单。
- 整理前全分支 Git bundle：已验证为完整历史，包括外部/未合入 worktree 的提交。
- 私有运行数据 ZIP：2302 个文件，包含数据库、上传文件、模型及存在的本地环境备份，逐项校验 SHA256。
- 课程资料归档：17 个文件从工程移出，并校验归档后的哈希。

私人备份不上传。数据库备份是文件副本，不承诺在线事务一致性；恢复时停止服务。需要长期保存的数据应再存一份到独立安全介质。

## GitHub 与清理

整理前 HEAD 为 `c29d0a69114ec3e50f4d05a3adf1f52dc0a41b6d`。本地 main 相对上次保存的 origin/main 领先 86 个提交，另有未提交前后端修改；这些成果已保留。本次没有暂存、提交、推送、强推或删除整个工程。

按 [GitHub Desktop 更新步骤](../development/github-desktop.md)提交并推送，再 clone 到 D 盘新目录验证。远程当前状态需在 Desktop 的 Fetch origin 后确认。本次没有替用户完成远程同步或全新环境安装。

除了原工程，以下位置也与项目相关，清理前分别核对：

- `D:\Desktop\ShipCADTools`：OCR 外部工具，可能被其他环境使用。
- `C:\Users\lenovo\.codex\worktrees\1e23\船舶工程_船舶CAD图纸AI智能审查与版本管理系统`：旧外部工作树，检查时无未提交改动；其 Git 提交已进入独立 bundle。
- 原工程 `.worktrees/demo-recording-script`：课程演示分支，没有合入产品，提交已备份；课程内容无需恢复。
- Git 中两条 `D:/Desktop/codex-worktrees/shipcad-dataset-factory-task*` 记录已标为 prunable，目录不存在；没有自动修改这些元数据。

目录移动更新当前文件树，已有 Git 历史仍保留，过去提交过的课程文字可能仍在历史中。

## 最终复核

- 文档与路径修正后，workers 与 tools 合计 240 项 Python 测试通过；测试生成的四个数据集文件随后恢复为备份原文。
- 23 个 PowerShell 部署脚本通过 AST 语法检查。
- 独立需求审查和集成质量审查均通过；遗漏的 AGENTS 和数据集 README 命令路径已修正。
- Git 完整历史与当前工程候选文件的 Gitleaks 扫描均为零发现；这是工具扫描结果，不是绝对无风险保证。
- 当前文件树无课程/数据库/模型/缓存候选文件，活动 Markdown 链接有效；243 个业务源码和样例文件与整理前哈希一致。数据集 README 属于有意更新的命令文档。
- 部分旧本地临时目录（`.tmp-pytest-task5`）被 Windows 拒绝移动，保留原地并已忽略，没有为此重置权限或删除内容。

核验明细保存在本机 `.run/engineering-cleanup`，不提交到仓库。本次没有完成远程推送、全新环境安装或真实浏览器全链路验收；请按 Desktop 指引继续。

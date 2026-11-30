# 恢复开发环境与本地数据

## 恢复范围

仓库包含源码、依赖声明和前端锁文件、测试、合成数据、部署配置与工程文档。工具安装包、虚拟环境、缓存、模型、数据库、上传文件和密钥不在 Git 中。

所有新工具、依赖缓存、临时文件和模型必须放 D 盘；发生下载时按 AGENTS.md 追加桌面下载清单。不要把其他机器的 `.venv` 或 `node_modules` 当作可移植安装包。

## 前端

本次验证使用 Node 24.14.0。clone 后在工程根目录执行：

```powershell
$taskRoot = (Get-Location).Path
$env:TEMP = Join-Path $taskRoot '.run\tmp'
$env:TMP = $env:TEMP
$env:npm_config_cache = Join-Path $taskRoot '.npm-cache'
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
cd frontend-vue
npm ci
npm run test:ui
npm run build
cd ..
```

`npm ci` 会下载锁文件指定的依赖，本次整理没有执行下载。

## Python workers

准备 Python 3.13，核心环境为 `.venv`：

```powershell
.\deploy\setup-python-env.ps1 -Profile cpu
```

脚本默认通过 `py -3.13` 找解释器。可改用 D 盘安装路径，例如：

```powershell
.\deploy\setup-python-env.ps1 -Profile cpu -PythonLauncher 'D:\Tools\Python313\python.exe' -PythonLauncherArgs @()
```

脚本将 pip 缓存与临时目录放在 D 盘工程内。CPU profile 适合不需要 CUDA 的环境；GPU 训练和 PaddleOCR 环境应按相关文档另行配置。

本次发现原 `.venv` 指向的 `C:\Users\lenovo\AppData\Local\Programs\Python\Python313` 已不存在。没有删除或重建它；验证临时使用兼容 CPython 3.13.9 加载已有依赖。恢复日常启动时应正确重建环境。

对于损坏的旧 `.venv`，先确认没有自写文件混入，再给上述安装命令增加 `-Recreate`。该选项会删除并重建当前工程的虚拟环境。

## Java 后端

准备 JDK 17 与 Maven；现有脚本使用 `.tools/jdk-17`、`.tools/maven`，依赖缓存使用 `.m2`：

```powershell
$taskRoot = (Get-Location).Path
$env:JAVA_HOME = Join-Path $taskRoot '.tools\jdk-17'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
$env:TEMP = Join-Path $taskRoot '.run\tmp'
$env:TMP = $env:TEMP
$env:MAVEN_OPTS = "-Djava.io.tmpdir=$env:TEMP"
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
& '.\.tools\maven\bin\mvn.cmd' "-Dmaven.repo.local=$taskRoot\.m2" -f backend-spring/pom.xml test
```

缺少依赖时需要联网，缓存齐全后可加 `-o` 离线执行。启动与部署见[本地开发](local-development.md)、[容器部署](../operations/containers.md)。

## 私有备份

`D:\Desktop\shipcad-review-private-backup` 保存：

- `before-cleanup-source.zip`：整理前已跟踪及有效新增源码。
- `before-cleanup-all-branches.bundle`：完整 Git 分支历史，包括尚未合入主分支的工作。
- `before-cleanup.patch` 与清单：当时未提交改动和文件哈希。
- `private-runtime-state.zip`：当时的 data、models、环境备份和存在的本地 `.env`。
- `coursework/`：移出工程的课程归档，不需要恢复到源码。

备份包含私有数据，不要上传 GitHub。需要长期保存的内容应另存安全介质；同盘副本不能防止硬盘故障。

恢复 data 前停止后端与 Worker，避免覆盖正在写入的数据库。ZIP 是文件备份，不是数据库在线事务快照。模型还需要重新配置路径。

## 清理前

先在 GitHub Desktop 完成 Commit/Push，再 clone 到 D 盘新目录核对。确认源码和私人备份可恢复后，再清理旧工程及明确不再需要的外部 worktree。完整步骤见 [GitHub Desktop](github-desktop.md)。

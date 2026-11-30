# 用 GitHub Desktop 更新现有仓库

当前工程已连接 `https://github.com/lijinhao567-blip/shipcad-review.git`。本次是更新已有仓库，不需要再创建或 Publish 新仓库。

## 1. 添加本地工程

登录 GitHub Desktop，点击 **File → Add local repository…**，选择：

```text
D:\Desktop\船舶工程_船舶CAD图纸AI智能审查与版本管理系统
```

点击 **Add repository**。顶部 Current repository 应为本项目，Current branch 应为 `main`。

## 2. 检查变更

Changes 会显示本次目录移动、文档更新，以及原先尚未提交的前后端修改。移动可能显示为删除旧文件、新增新文件，这是正常现象。

不应上传 `.venv*`、`.tools`、`.run`、`.m2`、`node_modules`、数据库、上传文件、模型或课程材料。不要点 Discard changes，它会丢弃本地成果。

整理前 main 相对上次记录的 origin/main 领先 86 个提交；这些提交已保留，推送时也会上传。本次不压缩或改写历史。

## 3. 保存本地版本

左下角 Summary 填写“整理工程目录并更新现有功能”，Description 可留空。点击 **Commit to main**。这一步仍只保存到本地。

## 4. 同步并上传

点击 **Fetch origin** 获取远程状态。若出现 Pull origin 或冲突提示，先处理同步；不理解提示时保留现状，不使用 force push 覆盖远程。

无待处理冲突后，点击 **Push origin**。等进度结束，再点击 **Repository → View on GitHub**，检查 `tools/checks`、`docs/architecture` 等新结构已显示。

如果顶部只有 Publish repository，先核对 Repository settings 的远程地址，避免创建重复仓库。

## 5. 验证恢复后再删除

先保留原工程。通过 **File → Clone repository…** 下载同一仓库，Local path 选择 D 盘尚不存在的目录，例如 `D:\Desktop\shipcad-review-restore-check`。核对源码、工具和测试，再按[恢复说明](recovery.md)准备依赖。

独立备份在 `D:\Desktop\shipcad-review-private-backup`，不上传 GitHub。它包含整理前源码、Git 分支、私有运行数据及移出的课程材料；数据库、模型和开发工具不会随着 clone 自动恢复。

确认上传和恢复后才清理原工程。另有外部 worktree 和工具目录，需要按[核验记录](../quality/engineering-cleanup.md)逐项判断。

当前课程材料已移出文件树，但过去提交过的文字仍可能存在于 Git 历史；本次不做破坏性历史改写。

参考：[添加本地仓库](https://docs.github.com/en/desktop/adding-and-cloning-repositories/adding-a-repository-from-your-local-computer-to-github-desktop)、[提交与上传](https://docs.github.com/en/desktop/making-changes-in-a-branch/committing-and-reviewing-changes-to-your-project-in-github-desktop)。

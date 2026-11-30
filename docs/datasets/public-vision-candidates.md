# YOLO 公开候选数据源说明

本文档说明 `datasets/vision/public_candidate_manifest.json` 的用途、数据来源和使用边界。

## 当前结论

当前 YOLO 模型已经能通过真实 Worker 接入并生成视觉证据，但它在公开工程图测试集上的泛化效果很弱。因此下一步不是直接训练更大的模型，而是先扩大“公开、可追溯、许可证明确”的候选源池，再做人工筛选、标注和分域评估。

候选源池不是训练集，也不是准确率依据。它只回答一个问题：后续可以优先检查哪些公开 CAD 文件。

## 数据来源

当前候选清单包含三类来源：

| 候选 ID | 来源 | 许可证 | 当前用途 |
|---|---|---|---|
| `baby_auv_mechanical_layout_visual` | `htarold/baby-auv` 的 AUV 机械 DXF | `CC-BY-SA-4.0` | 船舶/水下装备相近领域的人工标注候选 |
| `rc_boat_tunnel_hull_visual` | `ayaromenok/rc_boat_hull` 的船体轮廓 DXF | `MIT` | 船体相关弱正样本或负样本候选 |
| `dxfblocks_architecture_block_negative` | `GSStnb/dxfBlocks` 的建筑块 DXF | `MIT` | 非船舶 CAD 误报压力测试 |

这些条目均固定到具体 commit。当前没有把第三方 CAD 文件提交进仓库。

## 为什么需要负样本

YOLO 不只需要“哪里有目标”的样本，也需要“哪里不应该识别出目标”的样本。比如普通建筑块、门窗符号等不应被误识别成船舶焊接符号或剖面标记。

因此候选池会同时保留：

- 可能包含目标符号的样本，用于提升召回率；
- 明确不属于船舶审图目标的样本，用于降低误报率；
- 复杂 CAD 样本，用于检验渲染、切片和标注链路。

## 晋级规则

候选样本必须经过以下步骤，才能进入正式测试集或训练集：

1. 渲染固定 commit 下的 CAD 文件。
2. 核对文件路径、许可证、署名和再分发限制。
3. 人工确认图中实际存在的类别，例如 `welding_symbol`、`section_marker`、`title_block`。
4. 使用 CVAT 等工具标注真实可见目标。
5. 记录源文件 SHA-256、渲染参数、标注人和复核状态。
6. 通过 `tools/datasets/validate_public_vision_test.py` 或 `tools/datasets/validate_vision_dataset.py`。

未完成这些步骤前，不得把候选样本用于模型效果宣传。

## 校验命令

只校验候选元数据，不下载第三方文件：

```powershell
.\.venv\Scripts\python.exe tools\datasets\validate_public_vision_candidates.py
```

生成供人工查看和标注准备的候选包：

```powershell
.\.venv\Scripts\python.exe tools\datasets\prepare_public_vision_candidates.py
```

该命令会把固定 commit 下的 DXF 下载到 `.run/vision-candidates/sources/`，把渲染图写入 `.run/vision-candidates/images/`，并生成 `.run/vision-candidates/annotation-candidates.json`。这些产物只用于人工检查和 CVAT 等工具标注准备，不是训练集，也不是模型准确率依据。

使用当前 YOLO 模型生成无标签诊断报告：

```powershell
.\.venv\Scripts\python.exe tools\vision\diagnose_public_vision_candidates.py
```

该命令读取 `.run/vision-candidates/annotation-candidates.json`，对候选 PNG 执行当前模型推理，输出 `.run/vision-candidates/diagnosis/diagnosis.md`、`diagnosis.json` 和带框预览图。因为候选样本尚未人工标注，所以这里统计的是“模型预测”，不是 Precision、Recall 或 mAP。

导出已复核负样本：

```powershell
.\.venv\Scripts\python.exe tools\datasets\export_public_vision_negatives.py
```

该命令会读取候选诊断结果，将没有模型预测且适合负样本复核的图片导出到 `.run/vision-reviewed-negatives/`，并为每张图片生成空 YOLO 标签文件。这个包可用于后续误报控制和训练流程设计，但它不包含正样本框，不能单独训练出焊接符号、剖面标记、标题栏或修订栏识别能力。

生成正样本人工标注任务包：

```powershell
.\.venv\Scripts\python.exe tools\vision\create_vision_annotation_task.py
```

该命令会把需要人工正样本复核的候选图复制到 `.run/vision-annotation-task/images/`，并生成 `annotation-task.json` 和 `index.md`。标注者应按照 `docs/datasets/vision-annotation.md` 画框；如果图片中没有明确 Phase 1 目标，就应跳过或作为负样本处理，不能为了训练强行画框。

如后续需要下载固定文件进行人工验收，应放入项目 `.run/` 目录，并按 `AGENTS.md` 记录到 `D:\Desktop\codex下载清单.md`。

## 当前边界

- 当前候选池仍然缺少真实船厂图纸。
- 焊接符号和剖面标记的公开正样本仍然不足。
- 建筑等样本只能用于误报检查，不能冒充船舶图纸样本。
- 已复核负样本只能说明“这些图中没有当前 Phase 1 目标框”，不能替代正样本标注。
- 合成数据、公开工程图和未来真实授权船舶图纸必须分开统计，不能合并成一个总体准确率。

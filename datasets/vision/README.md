# Vision Dataset

本目录定义船舶 CAD 图纸视觉检测数据集的公开、可复现边界，格式兼容 Ultralytics YOLO detection。

仓库提交生成配置、类别定义、生成与校验代码、文档和少量人工复核预览。完整 DXF 源、渲染图、切片和标签生成在 `.run/vision-dataset/`，不进入 Git。

## Phase 1 类别

| ID | 类别 | 用途 |
|---:|---|---|
| 0 | `welding_symbol` | 焊接符号视觉证据 |
| 1 | `section_marker` | 剖切符号与剖面索引证据 |
| 2 | `title_block` | 与 CAD 标题栏解析做交叉校验 |
| 3 | `revision_block` | 与版次、修订记录和 OCR 结果做交叉校验 |

类别 ID 一旦产生正式标签和模型权重后不得重排，新增类别只能追加。

## 标准合成基线

`generation.json` 固定随机种子、200 个 CAD 源组、五类图纸模板、四种渲染变体、切片参数和 `140/30/30` 的组级划分。

标准运行结果：

| 指标 | 数量 |
|---|---:|
| CAD 源组 | 200 |
| 全图 | 800 |
| 切片 | 8,376 |
| 负样本图像 | 1,600 |
| YOLO 边界框 | 12,552 |

类别计数必须区分：

- `uniqueCadTargetsByClass`：CAD 中独立、可追溯的目标数量。
- `renderedObservationsByClass`：经过确定性渲染变体和切片后得到的训练观察数量。

当前独立 CAD 目标为：焊接符号 1,200、剖切符号 1,200、标题栏 200、修订栏 200。对应训练观察为：焊接符号 6,152、剖切符号 4,800、标题栏 800、修订栏 800。

每类 800 的下限约束训练观察数量，不代表 800 张独立真实船舶图纸。该合成基线用于验证数据链路、标签转换、训练流程和回归稳定性，不能作为船厂场景识别精度或商业准确率。

## 生成与校验

生成标准基线：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset `
  --clean
```

校验标准基线：

```powershell
.\.venv\Scripts\python.exe tools\datasets\validate_vision_dataset.py `
  --root .run\vision-dataset `
  --require-samples `
  --minimum-observations-per-class 800
```

快速开发可增加 `--source-limit 10 --minimum-observations-per-class 0`，此时自动采用 `7/2/1` 的组级划分。

## 生成目录

```text
.run/vision-dataset/
  sources/
  images/{train,val,test}/
  labels/{train,val,test}/
  previews/
  classes.json
  data.yaml
  manifest.json
  statistics.json
```

每个图像都有同名 `.txt` 标签。标签行格式为：

```text
class_id x_center y_center width height
```

坐标按图像宽高归一化到 `[0, 1]`。同一 CAD 源的全部渲染变体和切片共享 `groupId`，只能进入一个 split，避免数据泄漏。空标签文件是经过确定性抽样保留的负样本。

`manifest.json` 记录图像、标签、split、channel、groupId、场景、种子、渲染变体、来源、许可证、复核状态、文件哈希、DXF 哈希和目标 ID。`statistics.json` 记录组划分、模板分布、独立目标、训练观察、负样本和框面积分布。

## 安全与授权

真实船厂、客户或未经授权的图纸禁止进入本目录。公开网页“能下载”不等于允许再发布，许可证不明确的数据不能提交。模型权重、私有标签和完整生成产物也不进入仓库。

人工标注数据后续可通过 CVAT 等工具生产，但导出结果仍需转换为本项目的 `train/val/test` 结构、补齐 provenance，并通过同一校验器。

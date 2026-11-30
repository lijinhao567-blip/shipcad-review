# Datasets

本目录保存可公开提交的合成验收数据。数据集只用于解析、审查、预览和模型数据工程验证，不包含真实船厂、客户或涉密图纸。

## Parser Dataset

复杂 DXF 解析与预览基线位于：

```text
datasets/
  parser/
    cases/
      complex_ship_section.dxf
      dense_deck_grid.dxf
      bulkhead_penetration_plan.dxf
      bulkhead_multi_defect_review.dxf
    manifest.json
```

`manifest.json` 记录每个样例的来源、许可证、生成脚本、SHA-256、预期解析摘要和正式 `dxf-viewer` 兼容预期。当前样例均由 `tools/datasets/generate_complex_dxf_dataset.py` 自造生成，覆盖块参照、属性、尺寸、文字、多图层、HATCH 填充和较高实体数量。

常用命令：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_complex_dxf_dataset.py
.\.venv\Scripts\python.exe tools\checks\check_complex_dxf_dataset.py
node tools\checks\check_dxf_viewer_dataset.mjs
```

`check_complex_dxf_dataset.py` 会用 CAD Worker parser 和 renderer 校验结构化解析、HATCH bounds、PNG 渲染和非空图像。`check_dxf_viewer_dataset.mjs` 会用 `dxf-viewer` 自带 parser 校验正式预览链路可接受这些 DXF；WebGL 预览 smoke 仍需在本地浏览器或演示环境中确认。

## Dataset Factory

参数化 DXF 样例工厂位于：

```text
datasets/
  factory/
    schemas/
      scenario.schema.json
    scenarios/
      bulkhead_revision_pair_001.json
    manifest.json
```

它的用途不是训练模型，而是把“受控场景 -> 确定性 DXF -> 机器可验收结果”固化为回归数据。当前场景生成同一图纸的 V1/V2 两个版本：V1 应无问题，V2 发生材料性 CAD 变化但缺少当前版次修订记录，因此应命中 `REVISION_RECORD_CHANGE_REQUIRED`。系统必须通过结构化解析、上一版本上下文和规则引擎得出这个结果，不能按文件名返回答案。

常用命令：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_dataset_factory.py
.\.venv\Scripts\python.exe tools\datasets\validate_dataset_factory.py
node tools\checks\check_dxf_viewer_dataset.mjs datasets\factory\manifest.json
.\deploy\run-dataset-factory-e2e.ps1
```

AI 可以辅助提出场景候选，但可信标签必须由校验器根据受控缺陷推导并由人复核。该数据集只证明当前规则链路和版本追溯链路可回归，不代表真实船舶图纸覆盖率、船级社合规性或 YOLO/OCR 精度。

## External CAD Candidates

真实开源 DXF/DWG 候选清单位于：

```text
datasets/
  external/
    manifest.json
    dwg_manifest.json
    README.md
```

仓库只保存来源、固定 Git commit、许可证、署名、SHA-256、文件大小和验收期望，不直接提交第三方 DXF/DWG。本地验证会下载到 `.run/`：

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py
node tools\checks\check_external_dxf_viewer_candidates.mjs
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py
```

当前 DXF 候选包括 Baby AUV 复杂机械图（CC BY-SA 4.0）和 RC boat tunnel hull（MIT）。DWG 候选包括 LibreDWG 官方 R2000/R2013/R2018 回归文件（GPL-3.0-or-later，远程缓存）。它们用于真实文件兼容性、性能和预览/解析回归，不是船级社规则合规真值。

## Rule Golden Dataset

规则审查 golden dataset 位于：

```text
datasets/
  rules/
    cases/
      *.dxf
    expected.json
```

`expected.json` 记录每个样例的上传版本号、预期规则命中、问题数量、解析层级要求、问题定位证据和说明。系统不能按文件名返回结果，文件名只用于定位输入数据；验收脚本会真实上传 DXF 并检查后端审查结果。

当前 isolated golden dataset 覆盖 18 条默认规则、20 个合成 DXF 样例；覆盖检查会额外合并 factory V1/V2 结果，形成 19 条默认启用规则的正反样例基线。范围包括图层命名、空图层、标题栏、版次、占位文本、实体数量、标题栏属性、标题栏图号格式、尺寸标注、文字标注图层、符号块图层、焊接符号编码完整性、剖面标记编号完整性、开孔补强、修订记录追溯，以及 OCR/YOLO 与 CAD 结构化解析的交叉校验。

常用命令：

```powershell
.\.venv\Scripts\python.exe tools\datasets\generate_golden_dataset.py
.\.venv\Scripts\python.exe tools\checks\check_rule_golden_coverage.py
.\.venv\Scripts\python.exe tools\e2e\run_golden_e2e.py --keep-going
```

## Complex Review Scenarios

复杂联合审查场景位于：

```text
datasets/
  scenarios/
    expected.json
    README.md
```

当前场景清单引用 `datasets/parser/cases/` 中的 4 个自造船舶 DXF。3 个干净场景验证复杂图纸不会产生非预期误报；`bulkhead_multi_defect_review.dxf` 则要求同一任务准确返回占位文本、尺寸图层、符号图层、焊接编码和剖面编号5类问题。所有场景都经过真实上传、解析、规则执行、证据保存、报告生成和文件下载链路。运行命令：

```powershell
.\deploy\run-complex-review-e2e.ps1
```

规则 golden dataset 用于逐条验证规则正反样例；复杂场景用于验证多图层、重复块和多类实体共同出现时的联合行为；外部 CAD 候选只用于兼容性验证。三者不能混用为船级社规范合规证明。

## Vision Dataset

视觉数据集工程结构位于 `datasets/vision/`。当前已建立四类首批 taxonomy、YOLO 目录、来源/许可证 manifest 和校验器，但尚未提交可训练图像；不能把目录存在误写成“已完成 YOLO 数据集”。

```powershell
.\.venv\Scripts\python.exe tools\datasets\validate_vision_dataset.py
```

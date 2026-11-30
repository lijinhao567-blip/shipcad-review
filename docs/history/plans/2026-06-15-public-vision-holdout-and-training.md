# 公开诊断集、独立留出集与 v0.3 训练评估实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**目标：** 将 Oxcart 从“公开测试集”调整为“公开诊断集”，建立新的跨仓库独立 holdout，并用合成数据集 v0.3 重新训练和评估 YOLOv8n 基线。

**架构：** 公开数据 manifest 只提交来源、许可证、哈希和标注元数据；第三方 DXF、渲染图、标签和训练结果均放在 D 盘项目 `.run/` 或 `.tools/` 下并保持 Git 忽略。构建脚本按 manifest 下载、校验、渲染和生成 YOLO 标签；评估脚本将 synthetic、diagnostic、holdout 分域输出，不把指标合并成一个好看的数字。

**技术栈：** Python 3.13、GitHub CLI、ezdxf、CAD Worker renderer、Ultralytics YOLOv8、PowerShell、pytest。

---

### 任务 1：建立下载清单写入工具

**文件：**
- 新建：`tools/download_log.py`
- 新建：`tools/tests/test_download_log.py`
- 修改：`docs/python_environment.md`

- [ ] **步骤 1：先写下载清单测试**

在 `tools/tests/test_download_log.py` 写入：

```python
from pathlib import Path

from tools.environment.download_log import DownloadLogEntry, append_download_log


def test_appends_download_log_entry(tmp_path: Path) -> None:
    target = tmp_path / "codex下载清单.md"

    append_download_log(
        target,
        DownloadLogEntry(
            project="船舶 CAD 智能审图项目",
            name="测试下载",
            source="https://example.invalid/test.dxf",
            path="D:\\Desktop\\project\\.run\\test.dxf",
            purpose="验证下载清单格式",
            license_note="测试来源，不进入仓库",
            git_status="否，.run/ 已忽略",
            removable="可删除",
        ),
    )

    text = target.read_text(encoding="utf-8")
    assert "# 船舶 CAD 智能审图项目下载记录" in text
    assert "| 测试下载 | `https://example.invalid/test.dxf` |" in text
    assert "`D:\\Desktop\\project\\.run\\test.dxf`" in text


def test_rejects_c_drive_download_path(tmp_path: Path) -> None:
    target = tmp_path / "codex下载清单.md"

    try:
        append_download_log(
            target,
            DownloadLogEntry(
                project="船舶 CAD 智能审图项目",
                name="错误下载",
                source="https://example.invalid/file.zip",
                path="C:\\Users\\lenovo\\Downloads\\file.zip",
                purpose="不允许",
                license_note="测试",
                git_status="否",
                removable="可删除",
            ),
        )
    except ValueError as exc:
        assert "不得记录 C 盘下载路径" in str(exc)
    else:
        raise AssertionError("C drive path should be rejected")
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_download_log.py -q
```

预期：因 `tools.environment.download_log` 不存在而失败。

- [ ] **步骤 3：实现下载清单工具**

`tools/download_log.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_LOG_PATH = Path("D:/Desktop/codex下载清单.md")


@dataclass(frozen=True)
class DownloadLogEntry:
    project: str
    name: str
    source: str
    path: str
    purpose: str
    license_note: str
    git_status: str
    removable: str


def append_download_log(path: Path, entry: DownloadLogEntry) -> None:
    normalized = entry.path.replace("/", "\\")
    if normalized.upper().startswith("C:\\"):
        raise ValueError("不得记录 C 盘下载路径")
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if "# 船舶 CAD 智能审图项目下载记录" not in existing:
        existing = (
            existing.rstrip()
            + "\n\n---\n\n# 船舶 CAD 智能审图项目下载记录\n\n"
            + "本节记录船舶 CAD 智能审图项目的下载、安装、自动缓存和外部数据拉取。\n\n"
            + "| 时间 | 项目 | 名称 | 来源 URL 或工具 | 实际位置 | 用途 | 许可证或来源说明 | 是否进入 Git | 是否可删除 |\n"
            + "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        )
    timestamp = datetime.now(timezone.utc).astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %z"
    )
    row = (
        f"| {timestamp} | {entry.project} | {entry.name} | "
        f"`{entry.source}` | `{entry.path}` | {entry.purpose} | "
        f"{entry.license_note} | {entry.git_status} | {entry.removable} |\n"
    )
    path.write_text(existing.rstrip() + "\n" + row, encoding="utf-8")
```

- [ ] **步骤 4：运行测试**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_download_log.py -q
```

预期：全部通过。

- [ ] **步骤 5：实现 Python 环境下载记录脚本**

新建 `tools/record_python_environment_downloads.py`，内容为：

```python
from __future__ import annotations

import argparse
from pathlib import Path

from tools.environment.download_log import DEFAULT_LOG_PATH, DownloadLogEntry, append_download_log


PROJECT = "船舶 CAD 智能审图项目"


def record_environment_downloads(*, project_root: Path, profile: str, log_path: Path) -> None:
    entries = [
        DownloadLogEntry(
            project=PROJECT,
            name="Python 虚拟环境",
            source="pip install -r cad_worker/requirements.txt -r vision_worker/requirements.txt -r ocr_worker/requirements.txt",
            path=str(project_root / ".venv"),
            purpose="CAD Worker、Vision Worker、OCR Worker、测试和训练运行环境",
            license_note="各依赖按自身许可证，详见 THIRD_PARTY_LICENSES.md",
            git_status="否，.venv/ 已忽略",
            removable="可删除；可用 deploy/setup-python-env.ps1 重建",
        ),
        DownloadLogEntry(
            project=PROJECT,
            name="pip 下载缓存",
            source="pip cache controlled by PIP_CACHE_DIR",
            path=str(project_root / ".tools" / "pip-cache"),
            purpose="缓存 Python 包和 PyTorch wheel，减少重复联网下载",
            license_note="各依赖按自身许可证，详见 THIRD_PARTY_LICENSES.md",
            git_status="否，.tools/ 已忽略",
            removable="可删除；下次安装会重新下载",
        ),
    ]
    if profile == "cuda128":
        entries.append(
            DownloadLogEntry(
                project=PROJECT,
                name="PyTorch CUDA 12.8 wheel",
                source="https://download.pytorch.org/whl/cu128",
                path=str(project_root / ".tools" / "pip-cache"),
                purpose="本地 NVIDIA GPU 训练与推理运行时",
                license_note="PyTorch/TorchVision BSD-3-Clause；CUDA wheel 来自 PyTorch 官方索引",
                git_status="否，.tools/ 已忽略",
                removable="可删除；下次 CUDA 环境安装会重新下载",
            )
        )
    for entry in entries:
        append_download_log(log_path, entry)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--profile", choices=("cpu", "cuda128"), required=True)
    parser.add_argument("--log-path", type=Path, default=DEFAULT_LOG_PATH)
    args = parser.parse_args()
    record_environment_downloads(
        project_root=args.project_root.resolve(),
        profile=args.profile,
        log_path=args.log_path,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

在 `tools/tests/test_download_log.py` 增加：

```python
from tools.environment.record_python_environment_downloads import record_environment_downloads


def test_records_python_environment_downloads(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    log = tmp_path / "codex下载清单.md"

    record_environment_downloads(
        project_root=project_root,
        profile="cuda128",
        log_path=log,
    )

    text = log.read_text(encoding="utf-8")
    assert "Python 虚拟环境" in text
    assert "pip 下载缓存" in text
    assert "PyTorch CUDA 12.8 wheel" in text
    assert "C:\\" not in text
```

- [ ] **步骤 6：让环境安装脚本成功后写下载清单**

在 `deploy/setup-python-env.ps1` 的环境验证成功后追加：

```powershell
& $python (Join-Path $projectRoot "tools\record_python_environment_downloads.py") `
    --project-root $projectRoot `
    --profile $Profile `
    --log-path "D:\Desktop\codex下载清单.md"
```

在 `tools/tests/test_setup_python_env_script.py` 增加断言：

```python
assert "tools\\record_python_environment_downloads.py" in text
assert "--log-path \"D:\\Desktop\\codex下载清单.md\"" in text
```

- [ ] **步骤 7：运行下载清单相关测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_download_log.py `
  tools\tests\test_setup_python_env_script.py -q
```

预期：全部通过。

- [ ] **步骤 8：提交下载清单工具代码**

执行阶段提交：

```powershell
git add tools/download_log.py tools/record_python_environment_downloads.py tools/tests/test_download_log.py tools/tests/test_setup_python_env_script.py deploy/setup-python-env.ps1 docs/python_environment.md
git commit -m "feat: add download log helper"
```

### 任务 2：重命名 Oxcart 为公开诊断集

**文件：**
- 新建：`datasets/vision/public_diagnostic_manifest.json`
- 修改：`datasets/vision/public_test_manifest.json`
- 修改：`tools/build_public_vision_test.py`
- 修改：`tools/validate_public_vision_test.py`
- 修改：`tools/tests/test_public_vision_test.py`
- 修改：`docs/datasets/specification.md`
- 修改：`docs/quality/verification.md`
- 修改：`THIRD_PARTY_LICENSES.md`

- [ ] **步骤 1：先写 manifest role 验证测试**

在 `tools/tests/test_public_vision_test.py` 增加：

```python
def test_accepts_public_diagnostic_role_without_final_claim_language():
    errors = validate_public_manifest(
        {
            "schemaVersion": 2,
            "datasetVersion": "0.1.0",
            "role": "public-diagnostic",
            "frozen": True,
            "samples": [complete_sample()],
        },
        expected_role="public-diagnostic",
    )

    assert errors == []


def test_rejects_diagnostic_manifest_when_holdout_expected():
    errors = validate_public_manifest(
        {
            "schemaVersion": 2,
            "datasetVersion": "0.1.0",
            "role": "public-diagnostic",
            "frozen": True,
            "samples": [complete_sample()],
        },
        expected_role="public-holdout",
    )

    assert any("role must be public-holdout" in error for error in errors)
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_public_vision_test.py -q
```

预期：`validate_public_manifest` 不支持 `expected_role`。

- [ ] **步骤 3：更新公开 manifest 验证器**

`validate_public_manifest` 新签名：

```python
def validate_public_manifest(
    document: dict,
    *,
    expected_role: str | None = None,
    require_final_count: bool = False,
    synthetic_source_groups: set[str] | None = None,
    root: Path | None = None,
    require_files: bool = False,
) -> list[str]:
```

验证规则：

- `schemaVersion` 为 `2` 时必须包含 `role`；
- `role` 只能是 `public-diagnostic` 或 `public-holdout`；
- `expected_role` 不为空时必须完全匹配；
- `public-diagnostic` 可以来自一个仓库，但文档必须说明它不能用于最终泛化声称；
- `public-holdout` 要求至少两个 `sourceRepository`；
- 旧 schema 1 保持兼容，避免一次改动破坏历史脚本。

- [ ] **步骤 4：创建诊断 manifest 并保留兼容入口**

复制现有 `datasets/vision/public_test_manifest.json` 为 `datasets/vision/public_diagnostic_manifest.json`，并在新文件顶部字段设置：

```json
{
  "schemaVersion": 2,
  "datasetVersion": "0.1.0",
  "role": "public-diagnostic",
  "frozen": true,
  "scope": "Oxcart diagnostic set. It has been inspected after the Phase 1 failure and must not be used for training, checkpoint selection or final unseen-source claims."
}
```

将原 `public_test_manifest.json` 保留为兼容文件，但修改为很短的说明对象会破坏现有工具；因此本计划采用低风险方式：原文件内容暂时保持不变，只在文档中标记 deprecated，构建脚本默认切到 `public_diagnostic_manifest.json`。

- [ ] **步骤 5：更新构建脚本默认路径和输出目录**

`tools/build_public_vision_test.py` 默认参数改为：

```python
parser.add_argument(
    "--manifest",
    type=Path,
    default=Path("datasets/vision/public_diagnostic_manifest.json"),
)
parser.add_argument(
    "--output",
    type=Path,
    default=Path(".run/public-vision-diagnostic"),
)
parser.add_argument(
    "--expected-role",
    choices=("public-diagnostic", "public-holdout"),
    default="public-diagnostic",
)
```

调用 `validate_public_manifest(..., expected_role=args.expected_role)`。日志输出使用 `Public vision public-diagnostic built` 或 `Public vision public-holdout built`。

- [ ] **步骤 6：运行诊断集验证测试**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_public_vision_test.py -q
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_diagnostic_manifest.json `
  --allow-partial
```

预期：测试通过，诊断 manifest 无错误。

- [ ] **步骤 7：更新文档**

将 `docs/datasets/specification.md` 和 `docs/quality/verification.md` 中的“Frozen Public Vision Test”改为：

- `public-diagnostic`：Oxcart v0.1，已看过失败，只用于诊断；
- `public-holdout`：后续独立留出集，冻结后才用于 v0.3 未见来源评估；
- 旧 `public_test_manifest.json` 名称作为历史兼容入口，不再作为最终测试语义。

`THIRD_PARTY_LICENSES.md` 中 Oxcart 条目改为“public diagnostic set”。

- [ ] **步骤 8：提交诊断集语义调整**

```powershell
git add datasets/vision/public_diagnostic_manifest.json tools/build_public_vision_test.py tools/validate_public_vision_test.py tools/tests/test_public_vision_test.py docs/datasets/specification.md docs/quality/verification.md THIRD_PARTY_LICENSES.md
git commit -m "feat: classify Oxcart as public diagnostic vision set"
```

### 任务 3：支持手工复核框和负样本的公开数据构建

**文件：**
- 修改：`tools/build_public_vision_test.py`
- 修改：`tools/validate_public_vision_test.py`
- 修改：`tools/tests/test_public_vision_test.py`

- [ ] **步骤 1：先写手工标注和负样本测试**

在 `complete_sample` 增加可覆盖字段后，新增：

```python
def test_accepts_reviewed_manual_yolo_annotations():
    errors = validate_public_manifest(
        {
            "schemaVersion": 2,
            "datasetVersion": "0.2.0",
            "role": "public-holdout",
            "frozen": True,
            "samples": [
                complete_sample(
                    sourceRepository="https://github.com/example/a",
                    annotationMethod="manual-yolo-boxes",
                    annotations=[
                        {
                            "className": "title_block",
                            "xCenter": 0.75,
                            "yCenter": 0.85,
                            "width": 0.30,
                            "height": 0.12,
                        }
                    ],
                ),
                complete_sample(
                    id="sample-2",
                    sourceGroup="repo-b-sample-2",
                    sha256="b" * 64,
                    sourceRepository="https://github.com/example/b",
                    annotationMethod="reviewed-negative",
                    annotations=[],
                    classesPresent=[],
                ),
            ],
        },
        expected_role="public-holdout",
        require_final_count=False,
    )

    assert errors == []


def test_rejects_manual_box_outside_normalized_bounds():
    errors = validate_public_manifest(
        {
            "schemaVersion": 2,
            "datasetVersion": "0.2.0",
            "role": "public-holdout",
            "frozen": True,
            "samples": [
                complete_sample(
                    annotationMethod="manual-yolo-boxes",
                    annotations=[
                        {
                            "className": "title_block",
                            "xCenter": 1.2,
                            "yCenter": 0.5,
                            "width": 0.3,
                            "height": 0.1,
                        }
                    ],
                )
            ],
        },
        expected_role="public-holdout",
    )

    assert any("manual annotation must stay inside image bounds" in error for error in errors)
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_public_vision_test.py -q
```

预期：验证器还不认识 `annotationMethod` 和 `annotations`。

- [ ] **步骤 3：扩展 manifest 标注方法**

支持三种方法：

- `cad-block-extent`：现有 Oxcart，用 `blockName`，默认 `ISO_TITLEBLOCK`；
- `manual-yolo-boxes`：manifest 直接记录归一化 YOLO 框；
- `reviewed-negative`：明确复核为无标题栏的负样本，`annotations` 必须为空。

验证规则：

```python
if method == "manual-yolo-boxes":
    annotations = sample.get("annotations")
    if not isinstance(annotations, list) or not annotations:
        errors.append(f"{prefix}.annotations must contain reviewed boxes")
    for box in annotations:
        if box.get("className") != "title_block":
            errors.append(f"{prefix}.annotations only support title_block in Phase 1")
        # x/y/w/h 都必须在 0-1，且框不能越界
elif method == "reviewed-negative":
    if sample.get("annotations") not in ([], None):
        errors.append(f"{prefix}.annotations must be empty for reviewed-negative")
```

`classesPresent` 对 reviewed-negative 必须为空数组；对 manual-yolo-boxes 必须包含 `title_block`。

- [ ] **步骤 4：构建脚本生成手工框标签**

在 `build_public_dataset` 中：

```python
method = sample.get("annotationMethod", "cad-block-extent")
if method == "cad-block-extent":
    boxes = title_block_boxes(...)
    label_lines = [yolo_label_line(...)]
elif method == "manual-yolo-boxes":
    label_lines = [
        manual_yolo_label_line(TITLE_BLOCK_CLASS_ID, annotation)
        for annotation in sample["annotations"]
    ]
else:
    label_lines = []
```

`manual_yolo_label_line` 返回：

```python
return (
    f"{class_id} {annotation['xCenter']:.8f} {annotation['yCenter']:.8f} "
    f"{annotation['width']:.8f} {annotation['height']:.8f}"
)
```

负样本必须生成空 `.txt` 标签文件，不能跳过。

- [ ] **步骤 5：运行公开数据工具测试**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_public_vision_test.py -q
```

预期：全部通过。

- [ ] **步骤 6：提交手工标注支持**

```powershell
git add tools/build_public_vision_test.py tools/validate_public_vision_test.py tools/tests/test_public_vision_test.py
git commit -m "feat: support reviewed public vision annotations"
```

### 任务 4：创建独立 holdout 候选 manifest

**文件：**
- 新建：`datasets/vision/public_holdout_candidates.json`
- 新建：`docs/vision_public_holdout_sources.md`
- 修改：`THIRD_PARTY_LICENSES.md`

- [ ] **步骤 1：写入候选来源清单**

`datasets/vision/public_holdout_candidates.json` 使用 schema 2、`role: public-holdout`、`frozen: false`。首批候选只记录 GPL-3.0 且来自不同仓库的文件，不声明最终标注。

候选仓库和固定提交：

| 仓库 | 许可证 | 固定提交 | 候选用途 |
| --- | --- | --- | --- |
| `cagelab/CageLab-Kiosk` | GPL-3.0 | `4d4294f945a62b4fcb9dcbf718e6e56b4d61b3a0` | 多个制造板件，主要作为无标题栏困难负样本 |
| `hgrobotics/pinto-robot` | GPL-3.0 | `59d484361926642b76d475f754fa5b6a7012d0f2` | 金属板和 drawing 文件，候选正/负样本 |
| `svenpetersen1965/C64-PSU-Global` | GPL-3.0 | `54e4745199ce3228db977a79c2b4cc9b6ee24c25` | 带工程图纸版式的候选正样本 |

初始候选文件：

```json
{
  "schemaVersion": 2,
  "datasetVersion": "0.2.0-candidate",
  "role": "public-holdout",
  "frozen": false,
  "scope": "Candidate pool for the independent public holdout. Candidates are not final until rendered, reviewed, annotated and frozen.",
  "samples": [
    {
      "id": "cagelab_core_back",
      "sourceGroup": "holdout-cagelab-core-back",
      "sourceRepository": "https://github.com/cagelab/CageLab-Kiosk",
      "sourcePath": "manufacture/plate/europe/core_back.dxf",
      "revision": "4d4294f945a62b4fcb9dcbf718e6e56b4d61b3a0",
      "sourceUrl": "https://raw.githubusercontent.com/cagelab/CageLab-Kiosk/4d4294f945a62b4fcb9dcbf718e6e56b4d61b3a0/manufacture/plate/europe/core_back.dxf",
      "license": "GPL-3.0-only",
      "licenseUrl": "https://github.com/cagelab/CageLab-Kiosk/blob/4d4294f945a62b4fcb9dcbf718e6e56b4d61b3a0/LICENSE",
      "annotationStatus": "candidate",
      "redistribution": "manifest-only",
      "sourceFile": "sources/cagelab_core_back.dxf",
      "image": "images/test/cagelab_core_back.png",
      "label": "labels/test/cagelab_core_back.txt"
    }
  ]
}
```

上面的第一条是格式样例。执行时必须加入至少 24 条候选，优先：

- Cagelab 8 条：`core_back`、`core_bottom`、`core_display`、`core_side`、`core_top`、`extra_back`、`extra_bottom`、`extra_top`；
- Pinto 10 条：`BracketPlate_Rev3_Drawing.dxf`、`Camerabox_platecircuit_Drawing.dxf`、`Base_Rev6_Flat.dxf`、`Base_Rev6_Fold.dxf`、`CameraBox_PlateMount_Rev4_Flat.dxf`、`CoverBack_Rev2_Flat.dxf`、`CoverFront_Rev2__Flat.dxf`、`CoverTop/02-CoverTop_Rev2_Flat.dxf`、`UPlate_Rev2_Flat.dxf`、`UPlateBattery_Flat.dxf`；
- C64 6 条去重后优先保留：`Rev. 0/Inkscape/CUI_SD-70 Zeichnung v1 Blatt1.dxf`、`Rev. 0/dxf/C64_PSU_230_115.dxf`、`Rev. 0/dxf/C64_PSU_global.DXF`、`Rev. 1/dxf/C64_PSU_230_115.dxf`、`Rev. 1/dxf/C64_PSU_global.DXF`，若 SHA 重复则仅保留一个 source file 并记录重复排除理由。

候选 manifest 中 `sha256` 可以先缺失，后续下载校验任务填入真实 SHA-256；最终 holdout manifest 不允许缺失。

- [ ] **步骤 2：记录来源策略文档**

`docs/vision_public_holdout_sources.md` 说明：

- 这些来源不是船舶图纸；
- 用途是独立检验标题栏/表格域差距和困难负样本；
- 真实船舶效果仍需后续企业授权数据或自建高保真合成图；
- 未复核前不得称为测试集；
- 复核后如果用于调参，下一轮必须重新找 holdout。

- [ ] **步骤 3：补充许可证记录**

在 `THIRD_PARTY_LICENSES.md` 的 External Dataset Candidates 增加：

- CageLab-Kiosk：GPL-3.0-only，manifest-only；
- pinto-robot：GPL-3.0-only，manifest-only；
- C64-PSU-Global：GPL-3.0-only，manifest-only。

- [ ] **步骤 4：提交候选来源清单**

```powershell
git add datasets/vision/public_holdout_candidates.json docs/vision_public_holdout_sources.md THIRD_PARTY_LICENSES.md
git commit -m "docs: add public vision holdout candidates"
```

### 任务 5：实现候选下载、哈希填充和复核预览

**文件：**
- 新建：`tools/prepare_public_vision_holdout.py`
- 新建：`tools/tests/test_prepare_public_vision_holdout.py`

- [ ] **步骤 1：先写 D 盘路径和 C 盘拒绝测试**

`tools/tests/test_prepare_public_vision_holdout.py`：

```python
from pathlib import Path

import pytest

from tools.prepare_public_vision_holdout import repository_path


def test_rejects_output_outside_repository() -> None:
    with pytest.raises(ValueError, match="must stay inside the repository"):
        repository_path(Path("C:/temp/public-holdout"), "holdout output")


def test_accepts_run_directory_inside_repository() -> None:
    result = repository_path(Path(".run/public-vision-holdout-review"), "holdout output")

    assert result.name == "public-vision-holdout-review"
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_prepare_public_vision_holdout.py -q
```

预期：脚本不存在。

- [ ] **步骤 3：实现准备脚本**

`tools/prepare_public_vision_holdout.py` 行为：

- 读取 `datasets/vision/public_holdout_candidates.json`；
- 输出到 `.run/public-vision-holdout-review`；
- 下载 source DXF 到 `.run/public-vision-holdout-review/sources`；
- 计算并写入 `sha256`；
- 渲染 1600×1200 PNG；
- 生成 `review/contact-sheet.html`，每张图显示 id、仓库、路径、许可证、图片和待标注说明；
- 调用 `append_download_log` 为每个下载文件追加 `D:\Desktop\codex下载清单.md`；
- 所有目标路径必须在项目根目录内，不能写 C 盘。

核心下载函数：

```python
def download_verified(url: str, target: Path) -> str:
    if target.drive.upper().startswith("C:"):
        raise ValueError("public holdout downloads must not use C drive")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ShipCAD-public-holdout-preparer/0.1"},
    )
    with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    temporary.replace(target)
    return file_sha256(target)
```

- [ ] **步骤 4：运行准备脚本**

```powershell
.\.venv\Scripts\python.exe tools\prepare_public_vision_holdout.py `
  --manifest datasets\vision\public_holdout_candidates.json `
  --output .run\public-vision-holdout-review `
  --download-log D:\Desktop\codex下载清单.md
```

预期：

- `.run/public-vision-holdout-review/sources` 有候选 DXF；
- `.run/public-vision-holdout-review/images/test` 有 PNG；
- `review/contact-sheet.html` 可打开；
- `D:\Desktop\codex下载清单.md` 追加了每个公开 DXF 的记录。

- [ ] **步骤 5：提交准备脚本**

```powershell
git add tools/prepare_public_vision_holdout.py tools/tests/test_prepare_public_vision_holdout.py
git commit -m "feat: prepare public vision holdout review set"
```

### 任务 6：冻结独立 public holdout manifest

**文件：**
- 新建：`datasets/vision/public_holdout_manifest.json`
- 修改：`docs/vision_public_holdout_sources.md`

- [ ] **步骤 1：人工复核候选图**

打开：

```powershell
Invoke-Item .run\public-vision-holdout-review\review\contact-sheet.html
```

复核规则：

- 明确有标题栏：使用 `manual-yolo-boxes`，只标注完整标题栏矩形；
- 明确无标题栏但含表格、密集结构或工程图元素：使用 `reviewed-negative`；
- 无法判断、渲染失败、许可证不清、来源重复：排除，不进入最终 holdout；
- 如果标题栏范围无法肉眼确定，向用户发起校正请求，不自行猜测。

- [ ] **步骤 2：写最终 frozen manifest**

最终 `datasets/vision/public_holdout_manifest.json`：

- `schemaVersion: 2`；
- `datasetVersion: "0.2.0"`；
- `role: "public-holdout"`；
- `frozen: true`；
- 20-30 个样本；
- 至少两个 `sourceRepository`；
- 每条样本含 `sha256`、`licenseUrl`、`annotationStatus: reviewed`；
- 正样本使用 `manual-yolo-boxes` 和 `annotations`；
- 负样本使用 `reviewed-negative` 和空 `annotations`；
- 任何重复 SHA 只保留一个样本。

- [ ] **步骤 3：验证最终 manifest**

```powershell
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_holdout_manifest.json `
  --expected-role public-holdout
```

预期：无错误；如果样本少于 20 条，命令失败，此时继续从候选仓库补充，不降低 final 门槛。确实无法获得 20 条时，只能把文件命名为 `public_holdout_pilot_manifest.json`，文档中明确“pilot 不支持强结论”，且不得作为最终 holdout。

- [ ] **步骤 4：构建 holdout runtime 数据集**

```powershell
.\.venv\Scripts\python.exe tools\build_public_vision_test.py `
  --manifest datasets\vision\public_holdout_manifest.json `
  --output .run\public-vision-holdout `
  --expected-role public-holdout
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_holdout_manifest.json `
  --root .run\public-vision-holdout `
  --expected-role public-holdout `
  --require-files
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\public-vision-holdout `
  --require-samples
```

预期：三个命令全部通过，runtime 数据集包含正样本标签和负样本空标签。

- [ ] **步骤 5：提交冻结 manifest**

```powershell
git add datasets/vision/public_holdout_manifest.json docs/vision_public_holdout_sources.md
git commit -m "data: freeze public vision holdout manifest"
```

### 任务 7：扩展评估脚本支持 diagnostic 与 holdout 双公开域

**文件：**
- 修改：`tools/evaluate_vision_baseline.py`
- 修改：`tools/tests/test_vision_metrics.py`

- [ ] **步骤 1：先写 CLI 域名测试**

在 `tools/tests/test_vision_metrics.py` 增加纯函数测试；先从脚本抽出 `public_domains` 函数：

```python
from tools.vision.evaluate_vision_baseline import public_domains


def test_public_domains_keep_diagnostic_and_holdout_separate(tmp_path):
    diagnostic = tmp_path / "diagnostic"
    holdout = tmp_path / "holdout"

    result = public_domains(diagnostic=diagnostic, holdout=holdout)

    assert result == [
        ("public-diagnostic", diagnostic),
        ("public-holdout", holdout),
    ]
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_metrics.py::test_public_domains_keep_diagnostic_and_holdout_separate -q
```

预期：函数不存在。

- [ ] **步骤 3：更新评估 CLI**

新增参数：

```python
parser.add_argument("--public-diagnostic", type=Path)
parser.add_argument("--public-holdout", type=Path)
```

保留旧 `--public`，但把它映射为 `public-diagnostic` 并打印警告：

```python
if args.public is not None and args.public_diagnostic is None:
    public_diagnostic = args.public
else:
    public_diagnostic = args.public_diagnostic
```

`public_domains`：

```python
def public_domains(
    *,
    diagnostic: Path | None,
    holdout: Path | None,
) -> list[tuple[str, Path]]:
    domains: list[tuple[str, Path]] = []
    if diagnostic is not None:
        domains.append(("public-diagnostic", diagnostic))
    if holdout is not None:
        domains.append(("public-holdout", holdout))
    return domains
```

主流程先评估 synthetic-val、synthetic-test，再按 `public_domains` 追加公开域。

- [ ] **步骤 4：运行评估工具测试**

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_vision_metrics.py -q
```

预期：全部通过。

- [ ] **步骤 5：提交评估域名调整**

```powershell
git add tools/evaluate_vision_baseline.py tools/tests/test_vision_metrics.py
git commit -m "feat: evaluate diagnostic and holdout vision domains"
```

### 任务 8：训练 v0.3 模型并分域评估

**文件：**
- 不提交生成数据或模型权重

- [ ] **步骤 1：确认 CUDA 环境**

```powershell
.\.venv\Scripts\python.exe tools\verify_python_environment.py --profile cuda128
```

预期：PyTorch `2.11.0+cu128`，TorchVision `0.26.0+cu128`，CUDA `12.8`，GPU 可用。

- [ ] **步骤 2：生成标准 v0.3 合成数据**

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-v03 `
  --clean
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset-v03 `
  --require-samples `
  --minimum-observations-per-class 800
```

预期：验证通过。

- [ ] **步骤 3：构建公开诊断集和 holdout**

```powershell
.\.venv\Scripts\python.exe tools\build_public_vision_test.py `
  --manifest datasets\vision\public_diagnostic_manifest.json `
  --output .run\public-vision-diagnostic `
  --expected-role public-diagnostic
.\.venv\Scripts\python.exe tools\build_public_vision_test.py `
  --manifest datasets\vision\public_holdout_manifest.json `
  --output .run\public-vision-holdout `
  --expected-role public-holdout
```

预期：两个 runtime 数据集均构建完成；下载记录已追加到 `D:\Desktop\codex下载清单.md`。

- [ ] **步骤 4：训练 v0.3**

```powershell
.\.venv\Scripts\python.exe tools\train_vision_baseline.py `
  --config datasets\vision\training.json `
  --dataset .run\vision-dataset-v03 `
  --run-root .run\vision-training-v03
```

预期：

- 使用 `shipcad-yolov8n-phase1` 的同一训练配置和同一 base weights；
- checkpoint selection 只用 synthetic validation；
- 不读取 diagnostic 或 holdout。

- [ ] **步骤 5：评估 v0.3**

```powershell
$latestRun = Get-ChildItem .run\vision-training-v03 -Directory |
  Sort-Object Name -Descending |
  Select-Object -First 1
$model = Join-Path $latestRun.FullName 'shipcad-yolov8n-phase1\weights\best.pt'
.\.venv\Scripts\python.exe tools\evaluate_vision_baseline.py `
  --model $model `
  --synthetic .run\vision-dataset-v03 `
  --public-diagnostic .run\public-vision-diagnostic `
  --public-holdout .run\public-vision-holdout `
  --output .run\vision-training-v03-evaluation
```

预期输出域：

- `synthetic-val`
- `synthetic-test`
- `public-diagnostic`
- `public-holdout`

每个域都有 `metrics.json`、`summary.md`、`confusion_matrix.png`、PR 曲线、失败图库和 `latency.json`。

- [ ] **步骤 6：保留模型但不入 Git**

如果训练脚本复制了 `models/shipcad-yolov8n-phase1.pt`，确认：

```powershell
git status --short models
```

预期：无待提交模型；`.gitignore` 已忽略 `models/` 和 `*.pt`。

### 任务 9：记录 v0.3 基线报告和模型提升边界

**文件：**
- 新建：`docs/baselines/yolov8-titleblock-v03.md`
- 修改：`docs/baselines/yolov8-phase1.md`
- 修改：`docs/datasets/specification.md`
- 修改：`docs/quality/verification.md`

- [ ] **步骤 1：写 v0.3 报告**

`docs/baselines/yolov8-titleblock-v03.md` 必须记录：

- 训练配置 SHA；
- v0.3 synthetic manifest SHA；
- base weight SHA；
- selected checkpoint SHA；
- Python/PyTorch/CUDA/GPU；
- 四个域的每类 precision、recall、mAP50、mAP50-95；
- diagnostic 与 holdout 的正/负样本数量；
- 失败图库路径；
- 延迟统计；
- 与 Phase 1 的公开诊断集对比；
- 是否推广为默认模型的结论。

结论模板：

```markdown
## Promotion Decision

The v0.3 checkpoint is promoted only if the independent holdout does not show
a zero-result failure and the synthetic test set does not materially regress.
If either condition fails, keep the current model path unchanged and record the
failure as the next dataset/model iteration input.
```

中文正文说明：如果 holdout 已被查看用于下一轮调参，它以后也要降级为诊断证据。

- [ ] **步骤 2：更新历史 Phase 1 报告**

在 `docs/baselines/yolov8-phase1.md` 顶部加入：

```markdown
> 2026-06-15 更新：原 `public-test` Oxcart 集合已经在 Phase 1 失败后被详细查看，后续语义调整为 `public-diagnostic`。Phase 1 指标仍保留作为历史基线，不再作为最终未见来源泛化测试。
```

- [ ] **步骤 3：更新质量门禁**

`docs/quality/verification.md` 新增：

- v0.3 训练必须报告 diagnostic 与 holdout；
- holdout 不可用于 checkpoint selection；
- holdout 评估失败不得被 synthetic 成绩掩盖；
- 后续如果用 holdout 错误改数据或参数，必须新建下一轮 holdout。

- [ ] **步骤 4：提交报告**

```powershell
git add docs/baselines/yolov8-titleblock-v03.md docs/baselines/yolov8-phase1.md docs/datasets/specification.md docs/quality/verification.md
git commit -m "docs: report YOLO title block v0.3 baseline"
```

### 任务 10：完整回归与发布前检查

**文件：**
- 不修改文件

- [ ] **步骤 1：Python 全量回归**

```powershell
$baseTemp = Join-Path (Resolve-Path '.run').Path 'pytest-v03'
New-Item -ItemType Directory -Force -Path $baseTemp | Out-Null
$env:TEMP = (Resolve-Path '.run').Path
$env:TMP = (Resolve-Path '.run').Path
.\.venv\Scripts\python.exe -m pytest `
  cad_worker\tests `
  ocr_worker\tests `
  vision_worker\tests `
  tools\tests `
  --basetemp $baseTemp -q
```

- [ ] **步骤 2：数据工具门禁**

```powershell
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset-v03 `
  --require-samples `
  --minimum-observations-per-class 800
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_diagnostic_manifest.json `
  --root .run\public-vision-diagnostic `
  --expected-role public-diagnostic `
  --require-files
.\.venv\Scripts\python.exe tools\validate_public_vision_test.py `
  --manifest datasets\vision\public_holdout_manifest.json `
  --root .run\public-vision-holdout `
  --expected-role public-holdout `
  --require-files
```

- [ ] **步骤 3：确认下载记录**

```powershell
Select-String -LiteralPath D:\Desktop\codex下载清单.md `
  -Pattern 'public-vision-holdout|public-vision-diagnostic|vision-dataset-v03|yolov8n.pt'
```

预期：公开 DXF 下载、YOLO 基础权重和 Python/CUDA 环境缓存均有记录，且路径都在 D 盘。

- [ ] **步骤 4：确认没有生成物进入 Git**

```powershell
git status --short
```

预期：只显示计划内源码、manifest 和文档变更；不显示 `.run/`、`.tools/`、`.venv/`、`models/` 或 `.pt`。

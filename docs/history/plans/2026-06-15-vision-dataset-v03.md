# 视觉合成数据集 v0.3 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**目标：** 将当前固定标题栏的合成数据集升级到 v0.3，通过确定性的多种标题栏布局、图纸密度和相似表格困难负样本缩小真实工程图纸域差距。

**架构：** 配置文件声明允许的布局 profile；纯布局模块生成边界与网格参数；`sources.py` 负责写入 DXF；`generator.py` 负责渲染、标签和统计；验证器对 profile 覆盖、几何方差、困难负样本和 split 隔离进行硬门禁。

**技术栈：** Python 3.13、ezdxf、Pillow、jsonschema、pytest、Ultralytics YOLO 标签格式。

---

### 任务 1：扩展 v0.3 配置契约

**文件：**
- 修改：`datasets/vision/generation.json`
- 修改：`datasets/vision/schemas/generation.schema.json`
- 修改：`tools/tests/test_vision_dataset_config.py`

- [ ] **步骤 1：先写 v0.3 配置测试**

在 `tools/tests/test_vision_dataset_config.py` 增加：

```python
def test_v03_config_declares_layout_and_hard_negative_profiles() -> None:
    config = load_generation_config(Path("datasets/vision/generation.json"))

    assert config["schemaVersion"] == "1.1"
    assert config["datasetVersion"] == "0.3.0"
    assert config["titleBlockProfiles"] == [
        "compact",
        "standard",
        "wide",
        "full_width",
    ]
    assert config["hardNegativeProfiles"] == [
        "parts_list",
        "material_schedule",
        "nested_notes",
        "approval_table",
    ]
    assert config["minimumTitleBlockProfiles"] == 4
    assert config["minimumHardNegativeProfiles"] == 4


def test_rejects_missing_required_layout_profile(tmp_path: Path) -> None:
    source = json.loads(
        Path("datasets/vision/generation.json").read_text(encoding="utf-8")
    )
    source["titleBlockProfiles"].remove("wide")
    path = tmp_path / "generation.json"
    path.write_text(json.dumps(source), encoding="utf-8")

    with pytest.raises(ValueError, match="generation configuration"):
        load_generation_config(path)
```

同时把现有 `test_loads_standard_generation_config` 增加 `datasetVersion == "0.3.0"` 断言。

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_config.py -q
```

预期：新断言因当前配置仍为 `0.2.0` 且没有 profile 字段而失败。

- [ ] **步骤 3：更新配置和 JSON Schema**

将 `datasets/vision/generation.json` 更新为：

```json
{
  "schemaVersion": "1.1",
  "datasetVersion": "0.3.0",
  "seed": 20260613,
  "sourceCount": 200,
  "splitSourceCounts": {
    "train": 140,
    "val": 30,
    "test": 30
  },
  "templates": [
    "ship_section",
    "watertight_bulkhead",
    "deck_grid",
    "structural_detail",
    "title_revision_sheet"
  ],
  "titleBlockProfiles": [
    "compact",
    "standard",
    "wide",
    "full_width"
  ],
  "hardNegativeProfiles": [
    "parts_list",
    "material_schedule",
    "nested_notes",
    "approval_table"
  ],
  "minimumTitleBlockProfiles": 4,
  "minimumHardNegativeProfiles": 4,
  "render": {
    "width": 3200,
    "height": 2400,
    "variantsPerSource": 4
  },
  "tile": {
    "width": 1024,
    "height": 1024,
    "overlap": 0.2,
    "minimumRetainedFraction": 0.65,
    "negativeTileRatio": 0.2
  },
  "minimumObservationsPerClass": 800,
  "classNames": [
    "welding_symbol",
    "section_marker",
    "title_block",
    "revision_block"
  ]
}
```

在 schema 中：

- 把 `schemaVersion.const` 改为 `1.1`；
- 将六个新字段加入 `required`；
- 对两个 profile 数组使用固定顺序的 `prefixItems`；
- 对两个 minimum 字段设置整数最小值 `1`、最大值 `4`；
- 保持四类 taxonomy 和原有渲染、切片约束不变。

- [ ] **步骤 4：运行配置测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_config.py -q
```

预期：全部通过。

- [ ] **步骤 5：提交配置契约**

```powershell
git add datasets/vision/generation.json datasets/vision/schemas/generation.schema.json tools/tests/test_vision_dataset_config.py
git commit -m "feat: define vision dataset v0.3 profiles"
```

### 任务 2：建立纯函数布局模型

**文件：**
- 新建：`tools/vision_dataset/layouts.py`
- 修改：`tools/vision_dataset/types.py`
- 新建：`tools/tests/test_vision_dataset_layouts.py`

- [ ] **步骤 1：先写布局确定性和范围测试**

`tools/tests/test_vision_dataset_layouts.py`：

```python
import random

import pytest

from tools.vision_dataset.layouts import (
    HARD_NEGATIVE_PROFILES,
    TITLE_BLOCK_PROFILES,
    build_hard_negative_layouts,
    build_title_block_layout,
)


@pytest.mark.parametrize("profile", TITLE_BLOCK_PROFILES)
def test_title_layout_is_deterministic(profile: str) -> None:
    first = build_title_block_layout(profile, random.Random(17))
    second = build_title_block_layout(profile, random.Random(17))

    assert first == second
    assert first.bounds.min_x >= 5
    assert first.bounds.min_y >= 5
    assert first.bounds.max_x <= 415
    assert first.bounds.max_y <= 255
    assert first.rows >= 2
    assert first.columns >= 2


def test_title_profiles_cover_distinct_geometry_ranges() -> None:
    layouts = {
        profile: build_title_block_layout(profile, random.Random(17))
        for profile in TITLE_BLOCK_PROFILES
    }

    assert layouts["compact"].bounds.max_x - layouts["compact"].bounds.min_x < 80
    assert 85 <= layouts["standard"].bounds.max_x - layouts["standard"].bounds.min_x <= 125
    assert layouts["wide"].bounds.max_x - layouts["wide"].bounds.min_x >= 145
    assert layouts["full_width"].bounds.max_x - layouts["full_width"].bounds.min_x >= 250


def test_hard_negative_layouts_are_named_and_do_not_overlap_title() -> None:
    title = build_title_block_layout("wide", random.Random(17))
    negatives = build_hard_negative_layouts(
        HARD_NEGATIVE_PROFILES,
        random.Random(18),
        title.bounds,
    )

    assert {item.profile for item in negatives} == set(HARD_NEGATIVE_PROFILES)
    assert all(not item.bounds.intersects(title.bounds) for item in negatives)
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_layouts.py -q
```

预期：因布局模块和 `Bounds.intersects` 不存在而失败。

- [ ] **步骤 3：扩展类型**

在 `tools/vision_dataset/types.py`：

```python
@dataclass(frozen=True)
class Bounds:
    # 保留现有字段和 area

    def intersects(self, other: "Bounds") -> bool:
        return not (
            self.max_x <= other.min_x
            or self.min_x >= other.max_x
            or self.max_y <= other.min_y
            or self.min_y >= other.max_y
        )


@dataclass(frozen=True)
class TitleBlockLayout:
    profile: str
    bounds: Bounds
    rows: int
    columns: int
    merged_row: int
    text_height: float
    line_weight: int


@dataclass(frozen=True)
class HardNegativeRegion:
    region_id: str
    profile: str
    bounds: Bounds
    rows: int
    columns: int
```

- [ ] **步骤 4：实现四种标题栏和四种负样本布局**

在 `tools/vision_dataset/layouts.py` 定义：

```python
from __future__ import annotations

import random

from .types import Bounds, HardNegativeRegion, TitleBlockLayout


TITLE_BLOCK_PROFILES = ("compact", "standard", "wide", "full_width")
HARD_NEGATIVE_PROFILES = (
    "parts_list",
    "material_schedule",
    "nested_notes",
    "approval_table",
)

PROFILE_RANGES = {
    "compact": ((58.0, 76.0), (20.0, 30.0), (2, 3), (2, 3)),
    "standard": ((88.0, 122.0), (30.0, 46.0), (3, 5), (3, 5)),
    "wide": ((148.0, 218.0), (34.0, 56.0), (3, 6), (4, 7)),
    "full_width": ((250.0, 330.0), (42.0, 68.0), (4, 7), (5, 9)),
}


def build_title_block_layout(
    profile: str,
    rng: random.Random,
) -> TitleBlockLayout:
    if profile not in PROFILE_RANGES:
        raise ValueError(f"unsupported title block profile: {profile}")
    width_range, height_range, row_range, column_range = PROFILE_RANGES[profile]
    width = rng.uniform(*width_range)
    height = rng.uniform(*height_range)
    right = 410.0 - rng.uniform(0.0, 4.0)
    bottom = 10.0 + rng.uniform(0.0, 4.0)
    rows = rng.randint(*row_range)
    columns = rng.randint(*column_range)
    return TitleBlockLayout(
        profile=profile,
        bounds=Bounds(right - width, bottom, right, bottom + height),
        rows=rows,
        columns=columns,
        merged_row=rng.randrange(rows),
        text_height=rng.uniform(1.8, 3.0),
        line_weight=rng.choice((25, 35, 50)),
    )
```

`build_hard_negative_layouts` 使用固定的四个页面区域，根据 profile 生成 2-8 行、2-6 列的表格；如果候选区域与标题栏相交，则把该区域移动到标题栏上方，并再次检查页面边界和相交关系。无法放置时抛出 `ValueError`，不能静默覆盖目标。

- [ ] **步骤 5：运行布局测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_layouts.py -q
```

预期：全部通过。

- [ ] **步骤 6：提交布局模块**

```powershell
git add tools/vision_dataset/layouts.py tools/vision_dataset/types.py tools/tests/test_vision_dataset_layouts.py
git commit -m "feat: add deterministic drawing layout profiles"
```

### 任务 3：把布局 profile 写入 DXF 源和来源元数据

**文件：**
- 修改：`tools/vision_dataset/sources.py`
- 修改：`tools/vision_dataset/types.py`
- 修改：`tools/tests/test_vision_dataset_generation.py`

- [ ] **步骤 1：先写来源 profile 和困难负样本测试**

更新 `build_source` 调用，使测试显式传入 profile，并增加：

```python
def test_source_records_profiles_and_keeps_hard_negatives_unlabeled(
    tmp_path: Path,
) -> None:
    source = build_source(
        "ship_section",
        17,
        "src-001",
        tmp_path / "source.dxf",
        title_block_profile="wide",
        hard_negative_profiles=(
            "parts_list",
            "material_schedule",
            "nested_notes",
            "approval_table",
        ),
    )

    assert source.title_block_profile == "wide"
    assert source.hard_negative_profiles == (
        "parts_list",
        "material_schedule",
        "nested_notes",
        "approval_table",
    )
    assert {item.profile for item in source.hard_negatives} == set(
        source.hard_negative_profiles
    )
    assert all(
        negative.region_id not in {target.target_id for target in source.targets}
        for negative in source.hard_negatives
    )
    assert sum(target.class_name == "title_block" for target in source.targets) == 1
    assert sum(target.class_name == "revision_block" for target in source.targets) == 1
```

增加一个参数化测试，循环四种标题栏 profile，验证生成的标题栏宽度至少落入三个不同的 20 CAD 单位区间。

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py -q
```

预期：`build_source` 不接受新参数，`GeneratedSource` 不含 profile 字段。

- [ ] **步骤 3：扩展 GeneratedSource**

在 `tools/vision_dataset/types.py` 把 `GeneratedSource` 扩展为：

```python
@dataclass(frozen=True)
class GeneratedSource:
    group_id: str
    scenario_id: str
    seed: int
    template: str
    dxf_path: str
    targets: tuple[VisionTarget, ...]
    title_block_profile: str
    hard_negative_profiles: tuple[str, ...]
    hard_negatives: tuple[HardNegativeRegion, ...]
```

- [ ] **步骤 4：改造 DXF 生成**

`build_source` 新签名：

```python
def build_source(
    template: str,
    seed: int,
    group_id: str,
    output_path: Path,
    *,
    title_block_profile: str = "standard",
    hard_negative_profiles: tuple[str, ...] = HARD_NEGATIVE_PROFILES,
) -> GeneratedSource:
```

具体改动：

- 用 `build_title_block_layout` 替换 `_add_large_regions` 中固定的 `306/12/104/38` 标题栏；
- 按 layout 的 `rows`、`columns`、`merged_row` 画内部网格；
- 标题文字分散到不同单元格，包含图号、名称、比例、设计、校对、日期等通用字段；
- 修订栏仍生成 class `3 revision_block`，位置根据标题栏高度移动到其上方；
- `_add_hard_negatives` 接收 `HardNegativeRegion`，分别画物料表、材料清单、嵌套说明框和审批表；
- 困难负样本只使用 `DISTRACTOR` 层，不调用 `_target`；
- `GeneratedSource` 返回所选 profile 和负样本区域。

- [ ] **步骤 5：增加结构与标注密度**

新建 `_add_annotation_density(modelspace, rng)`，确定性增加：

```python
for index in range(14):
    x = 24 + (index % 7) * 38 + rng.uniform(-3, 3)
    y = 104 + (index // 7) * 48 + rng.uniform(-4, 4)
    modelspace.add_line(
        (x, y),
        (x + rng.uniform(18, 42), y + rng.uniform(-5, 5)),
        dxfattribs={"layer": "DIMENSION"},
    )
    modelspace.add_text(
        f"{rng.randint(20, 980)}",
        dxfattribs={"layer": "TEXT-NOTE", "height": rng.uniform(1.8, 2.6)},
    ).set_placement((x + 4, y + 3))
```

同时增加引线、中心线和局部剖面线，但不得覆盖标题栏、修订栏或困难负样本区域。调用顺序为结构背景之后、目标符号之前。

- [ ] **步骤 6：运行来源生成测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py `
  tools\tests\test_vision_dataset_layouts.py -q
```

预期：全部通过。

- [ ] **步骤 7：提交 DXF profile 生成**

```powershell
git add tools/vision_dataset/sources.py tools/vision_dataset/types.py tools/tests/test_vision_dataset_generation.py
git commit -m "feat: diversify synthetic title block sources"
```

### 任务 4：增强渲染域变化但保持工程语义

**文件：**
- 修改：`tools/vision_dataset/rendering.py`
- 修改：`tools/tests/test_vision_dataset_generation.py`

- [ ] **步骤 1：先写渲染几何不变测试**

在 `test_vision_dataset_generation.py` 增加：

```python
def test_render_variants_keep_image_dimensions_and_are_not_blank(
    tmp_path: Path,
) -> None:
    source = build_source(
        "deck_grid",
        17,
        "src-001",
        tmp_path / "source.dxf",
        title_block_profile="compact",
    )
    _, paths = render_source_variants(
        Path(source.dxf_path),
        tmp_path / "rendered",
        width=800,
        height=600,
        count=4,
        seed=17,
    )

    for path in paths:
        with Image.open(path) as image:
            assert image.size == (800, 600)
            assert image.convert("L").getextrema()[0] < 245
```

- [ ] **步骤 2：运行测试并记录当前结果**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py::test_render_variants_keep_image_dimensions_and_are_not_blank -q
```

预期：当前实现可能通过；该测试作为后续改造的防回归门禁。

- [ ] **步骤 3：调整四种渲染 profile**

保持 `v00` 原始渲染；其余 profile 固定为：

- `v01`：对比度 `0.84`、亮度 `0.98`；
- `v02`：先以 `0.75` 比例缩小，再双三次插值恢复原尺寸，最后锐度 `0.85`；
- `v03`：半径 `0.35` 轻微模糊叠加透明度 `0.025` 的确定性灰度噪声。

不得旋转、翻转、透视变换或裁切图纸。

- [ ] **步骤 4：运行渲染和坐标回归**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py `
  tools\tests\test_vision_dataset_coordinates.py -q
```

预期：全部通过。

- [ ] **步骤 5：提交渲染增强**

```powershell
git add tools/vision_dataset/rendering.py tools/tests/test_vision_dataset_generation.py
git commit -m "feat: expand deterministic drawing render variants"
```

### 任务 5：记录 profile、几何分布和困难负样本统计

**文件：**
- 修改：`tools/vision_dataset/generator.py`
- 修改：`tools/vision_dataset/manifest.py`
- 修改：`tools/tests/test_vision_dataset_generation.py`

- [ ] **步骤 1：先写 manifest 统计测试**

在三源 smoke 测试中增加：

```python
assert manifest["schemaVersion"] == 3
assert manifest["profileContract"]["titleBlockProfiles"] == config[
    "titleBlockProfiles"
]
assert manifest["profileContract"]["hardNegativeProfiles"] == config[
    "hardNegativeProfiles"
]
assert set(statistics["titleBlockProfiles"]) >= {"compact", "standard", "wide"}
assert sum(statistics["hardNegativeProfiles"].values()) > 0
assert statistics["titleBlockGeometry"]["width"]["uniqueRounded"] > 1
assert all(
    "titleBlockProfile" in sample
    and "hardNegativeProfiles" in sample
    for sample in manifest["samples"]
)
```

三源 smoke 无法覆盖四种标题栏，因此配置校验最小值在 `source_limit` 模式下按实际 source count 降为 `min(4, source_count)`；标准 200 源生成仍要求四种全部出现。

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py::test_generates_valid_three_source_smoke_dataset -q
```

预期：manifest 仍为 schema 2，缺少 profile 统计。

- [ ] **步骤 3：选择并传递 profile**

在 `generate_dataset` 的 source 循环中：

```python
title_profile = config["titleBlockProfiles"][
    index % len(config["titleBlockProfiles"])
]
hard_profiles = tuple(
    config["hardNegativeProfiles"][
        (index + offset) % len(config["hardNegativeProfiles"])
    ]
    for offset in range(2)
)
source = build_source(
    template,
    seed,
    group_id,
    source_path,
    title_block_profile=title_profile,
    hard_negative_profiles=hard_profiles,
)
```

这样每个源含两种相似表格负样本，200 个源均匀覆盖四种 profile。

- [ ] **步骤 4：扩展统计与 sample 元数据**

将 `GENERATOR_VERSION` 升为 `vision-factory-2`，manifest 升为 schema 3，并增加：

```python
"profileContract": {
    "titleBlockProfiles": list(config["titleBlockProfiles"]),
    "hardNegativeProfiles": list(config["hardNegativeProfiles"]),
},
```

每个 sample 增加：

```python
"titleBlockProfile": source.title_block_profile,
"hardNegativeProfiles": list(source.hard_negative_profiles),
"hardNegativeIds": [item.region_id for item in source.hard_negatives],
```

`statistics` 增加：

```python
"titleBlockProfiles": dict(sorted(title_profile_counts.items())),
"hardNegativeProfiles": dict(sorted(hard_negative_counts.items())),
"titleBlockGeometry": {
    "centerX": _distribution(title_center_x),
    "centerY": _distribution(title_center_y),
    "width": _distribution(title_width),
    "height": _distribution(title_height),
    "aspectRatio": _distribution(title_aspect),
},
```

将 `_distribution` 增加 `uniqueRounded`，按小数点后 4 位去重。

- [ ] **步骤 5：运行生成测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_generation.py -q
```

预期：全部通过。

- [ ] **步骤 6：提交 manifest v3**

```powershell
git add tools/vision_dataset/generator.py tools/vision_dataset/manifest.py tools/tests/test_vision_dataset_generation.py
git commit -m "feat: record vision dataset profile provenance"
```

### 任务 6：把多样性和负样本变成验证硬门禁

**文件：**
- 修改：`tools/validate_vision_dataset.py`
- 修改：`tools/tests/test_validate_vision_dataset.py`

- [ ] **步骤 1：先写验证器拒绝测试**

增加辅助函数，把测试数据升级为 schema 3，并写四个测试：

```python
def test_rejects_missing_title_block_profile_metadata(tmp_path):
    write_generated_v3_dataset(tmp_path)
    manifest = load_manifest(tmp_path)
    del manifest["samples"][0]["titleBlockProfile"]
    save_manifest(tmp_path, manifest)

    result = validate_dataset(tmp_path, require_samples=True)

    assert any("titleBlockProfile" in error for error in result.errors)


def test_rejects_fixed_title_block_geometry(tmp_path):
    write_generated_v3_dataset(tmp_path)
    manifest = load_manifest(tmp_path)
    manifest["statistics"]["titleBlockGeometry"]["width"]["uniqueRounded"] = 1
    save_manifest(tmp_path, manifest)

    result = validate_dataset(tmp_path, require_samples=True)

    assert any("title block geometry variance" in error for error in result.errors)


def test_rejects_missing_hard_negative_profile(tmp_path):
    write_generated_v3_dataset(tmp_path)
    manifest = load_manifest(tmp_path)
    manifest["statistics"]["hardNegativeProfiles"]["parts_list"] = 0
    save_manifest(tmp_path, manifest)

    result = validate_dataset(tmp_path, require_samples=True)

    assert any("hard negative profile parts_list" in error for error in result.errors)


def test_rejects_target_and_hard_negative_id_overlap(tmp_path):
    write_generated_v3_dataset(tmp_path)
    manifest = load_manifest(tmp_path)
    manifest["samples"][0]["hardNegativeIds"] = ["title-block-001"]
    save_manifest(tmp_path, manifest)

    result = validate_dataset(tmp_path, require_samples=True)

    assert any("targetIds overlap hardNegativeIds" in error for error in result.errors)
```

- [ ] **步骤 2：运行测试并确认失败**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_validate_vision_dataset.py -q
```

预期：四个新测试失败。

- [ ] **步骤 3：实现 schema 3 验证**

对 schema 3：

- 要求 `profileContract.titleBlockProfiles` 和 `hardNegativeProfiles` 为非空唯一字符串数组；
- 要求每个 sample 包含 `titleBlockProfile`、`hardNegativeProfiles`、`hardNegativeIds`；
- 同一 `groupId` 的 profile 元数据必须完全一致；
- `targetIds` 与 `hardNegativeIds` 必须无交集；
- `statistics.titleBlockProfiles` 中每个约定 profile 计数大于 0；
- `statistics.hardNegativeProfiles` 中每个约定 profile 计数大于 0；
- 标准数据集的 title width、height、centerX 和 aspect ratio 的 `uniqueRounded` 均大于 1；
- 保留原有 class、边界框、哈希、来源和 split 隔离验证。

对 schema 1/2 保持兼容，使现有公开诊断数据和旧测试不会被强行升级。

- [ ] **步骤 4：运行验证器测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_validate_vision_dataset.py `
  tools\tests\test_vision_dataset_generation.py -q
```

预期：全部通过。

- [ ] **步骤 5：提交验证门禁**

```powershell
git add tools/validate_vision_dataset.py tools/tests/test_validate_vision_dataset.py
git commit -m "feat: validate synthetic layout diversity"
```

### 任务 7：生成并人工抽查 v0.3 smoke 数据

**文件：**
- 修改：`docs/datasets/specification.md`
- 修改：`docs/quality/verification.md`
- 修改：`datasets/vision/README.md`

- [ ] **步骤 1：运行 12 源 smoke 生成**

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-v03-smoke `
  --source-limit 12 `
  --minimum-observations-per-class 0 `
  --clean
```

预期：

- 12 个 source group；
- 四种标题栏 profile 均出现；
- 四种困难负样本 profile 均出现；
- `manifest.json` schema 为 3；
- validator 无错误。

- [ ] **步骤 2：检查预览**

逐张查看 `.run/vision-dataset-v03-smoke/previews/`，确认：

- 标题栏没有越出图框；
- 标题栏与修订栏不重叠；
- 物料表、材料表、说明框和审批表没有被画成标题栏标签；
- 四种 profile 的宽度和内部网格肉眼可区分；
- 图纸主体不是空白或单线样本；
- 文字和线条在 800×600 smoke 渲染中仍可见。

若任何一项失败，回到对应布局或来源测试增加复现用例，再修复；不得直接忽略预览问题。

- [ ] **步骤 3：更新数据集文档**

文档必须将 `0.2.0` 标记为 Phase 1 历史基线，将 `0.3.0` 说明为：

- 四种确定性标题栏 profile；
- 每源两种困难负样本；
- 增强结构、尺寸和文字密度；
- manifest schema 3 的 profile provenance；
- 多样性门禁不能证明真实船厂精度；
- Oxcart 不参与训练，独立留出集也不参与配置调整。

- [ ] **步骤 4：运行数据工具回归**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_vision_dataset_config.py `
  tools\tests\test_vision_dataset_layouts.py `
  tools\tests\test_vision_dataset_generation.py `
  tools\tests\test_vision_dataset_coordinates.py `
  tools\tests\test_vision_dataset_tiles.py `
  tools\tests\test_validate_vision_dataset.py -q
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset-v03-smoke `
  --require-samples
```

预期：全部通过。

- [ ] **步骤 5：确认生成物不进入 Git**

```powershell
git status --short
```

预期：`.run/vision-dataset-v03-smoke` 不显示为待提交文件。

- [ ] **步骤 6：提交文档**

```powershell
git add docs/datasets/specification.md docs/quality/verification.md datasets/vision/README.md
git commit -m "docs: define vision dataset v0.3 quality gates"
```

### 任务 8：生成完整 v0.3 数据并验证可复现性

**文件：**
- 不提交生成物

- [ ] **步骤 1：第一次完整生成**

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-v03-a `
  --clean
```

- [ ] **步骤 2：第二次完整生成**

```powershell
.\.venv\Scripts\python.exe tools\generate_vision_dataset.py `
  --config datasets\vision\generation.json `
  --output .run\vision-dataset-v03-b `
  --clean
```

- [ ] **步骤 3：比较可复现哈希**

```powershell
$hashA = (Get-FileHash .run\vision-dataset-v03-a\manifest.json -Algorithm SHA256).Hash
$hashB = (Get-FileHash .run\vision-dataset-v03-b\manifest.json -Algorithm SHA256).Hash
if ($hashA -ne $hashB) { throw "v0.3 manifest hashes differ: $hashA / $hashB" }
$hashA
```

预期：两个 manifest SHA-256 完全相同。

- [ ] **步骤 4：运行标准门禁**

```powershell
.\.venv\Scripts\python.exe tools\validate_vision_dataset.py `
  --root .run\vision-dataset-v03-a `
  --require-samples `
  --minimum-observations-per-class 800
```

预期：验证通过，四类观察数均不低于 800，四种标题栏和四种困难负样本 profile 均有覆盖，split 无 source group 泄漏。

- [ ] **步骤 5：固定标准运行目录**

验证完成后，将 `.run/vision-dataset-v03-a` 作为后续训练输入；不复制到 Git。把 manifest 哈希和实际统计留给第三份计划写入新基线报告。

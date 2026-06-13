from __future__ import annotations

from pathlib import Path
import json

import pytest
from PIL import Image

from tools.vision_dataset.config import load_generation_config
from tools.vision_dataset.generator import generate_dataset, safe_clean_output
from tools.vision_dataset.previews import write_box_preview
from tools.vision_dataset.rendering import render_source_variants
from tools.vision_dataset.sources import SUPPORTED_TEMPLATES, build_source
from tools.vision_dataset.types import Bounds
from tools.vision_dataset.manifest import split_group_ids


def test_same_seed_produces_same_source(tmp_path: Path) -> None:
    first = build_source("ship_section", 17, "src-001", tmp_path / "a.dxf")
    second = build_source("ship_section", 17, "src-001", tmp_path / "b.dxf")

    assert first.targets == second.targets
    assert (tmp_path / "a.dxf").read_bytes() == (tmp_path / "b.dxf").read_bytes()


def test_different_seed_changes_targets(tmp_path: Path) -> None:
    first = build_source("deck_grid", 17, "src-001", tmp_path / "a.dxf")
    second = build_source("deck_grid", 18, "src-002", tmp_path / "b.dxf")

    assert first.targets != second.targets


@pytest.mark.parametrize("template", SUPPORTED_TEMPLATES)
def test_every_template_has_balanced_owned_targets(
    template: str,
    tmp_path: Path,
) -> None:
    source = build_source(template, 17, "src-001", tmp_path / f"{template}.dxf")
    counts = {
        class_name: sum(
            target.class_name == class_name for target in source.targets
        )
        for class_name in (
            "welding_symbol",
            "section_marker",
            "title_block",
            "revision_block",
        )
    }

    assert counts["welding_symbol"] >= 4
    assert counts["section_marker"] >= 4
    assert counts["title_block"] >= 1
    assert counts["revision_block"] >= 1
    assert {target.class_id for target in source.targets} == {0, 1, 2, 3}
    assert all(target.source_ref for target in source.targets)
    assert all(target.cad_bounds.area > 0 for target in source.targets)
    assert Path(source.dxf_path).is_file()


def test_rejects_unknown_template(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported vision source template"):
        build_source("unknown", 17, "src-001", tmp_path / "unknown.dxf")


def test_render_variants_are_reproducible_and_materially_different(
    tmp_path: Path,
) -> None:
    source = build_source(
        "ship_section",
        17,
        "src-001",
        tmp_path / "source.dxf",
    )
    first_metadata, first_paths = render_source_variants(
        Path(source.dxf_path),
        tmp_path / "first",
        width=800,
        height=600,
        count=4,
        seed=17,
    )
    second_metadata, second_paths = render_source_variants(
        Path(source.dxf_path),
        tmp_path / "second",
        width=800,
        height=600,
        count=4,
        seed=17,
    )

    assert first_metadata == second_metadata
    assert [path.read_bytes() for path in first_paths] == [
        path.read_bytes() for path in second_paths
    ]
    assert len({path.read_bytes() for path in first_paths}) == 4


def test_preview_overlay_draws_visible_box(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    output = tmp_path / "preview.png"
    Image.new("RGB", (200, 100), "white").save(source)

    write_box_preview(
        source,
        output,
        [("title_block", Bounds(20, 20, 180, 80))],
    )

    with Image.open(output) as image:
        assert image.getpixel((20, 20)) != (255, 255, 255)


def test_split_group_ids_is_deterministic_and_isolated() -> None:
    groups = [f"source-{index:03d}" for index in range(10)]

    first = split_group_ids(groups, {"train": 7, "val": 2, "test": 1}, seed=17)
    second = split_group_ids(groups, {"train": 7, "val": 2, "test": 1}, seed=17)

    assert first == second
    assert list(first.values()).count("train") == 7
    assert list(first.values()).count("val") == 2
    assert list(first.values()).count("test") == 1
    assert set(first) == set(groups)


def test_generates_valid_three_source_smoke_dataset(tmp_path: Path) -> None:
    config = load_generation_config(Path("datasets/vision/generation.json"))
    config["render"] = {"width": 800, "height": 600, "variantsPerSource": 1}
    config["tile"] = {
        "width": 256,
        "height": 256,
        "overlap": 0.2,
        "minimumRetainedFraction": 0.65,
        "negativeTileRatio": 0.2,
    }
    output = tmp_path / "dataset"

    statistics = generate_dataset(
        config,
        output,
        source_limit=3,
        minimum_observations_per_class=0,
    )

    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    previews = sorted((output / "previews").glob("*.png"))
    assert statistics["sourceGroups"] == {"train": 1, "val": 1, "test": 1}
    assert statistics["imagesByChannel"]["full"] == 3
    assert statistics["imagesByChannel"]["tile"] > 0
    assert statistics["negativeImages"] > 0
    assert len(manifest["samples"]) == sum(statistics["imagesByChannel"].values())
    assert any("-full-" in path.name for path in previews)
    assert any("-tile-" in path.name for path in previews)
    assert len(previews) <= 20


def test_safe_clean_rejects_paths_outside_run_directory(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="inside the repository .run directory"):
        safe_clean_output(tmp_path / "unsafe")

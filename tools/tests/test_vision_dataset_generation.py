from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from tools.vision_dataset.previews import write_box_preview
from tools.vision_dataset.rendering import render_source_variants
from tools.vision_dataset.sources import SUPPORTED_TEMPLATES, build_source
from tools.vision_dataset.types import Bounds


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

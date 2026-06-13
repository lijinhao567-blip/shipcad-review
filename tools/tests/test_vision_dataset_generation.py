from __future__ import annotations

from pathlib import Path

import pytest

from tools.vision_dataset.sources import SUPPORTED_TEMPLATES, build_source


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

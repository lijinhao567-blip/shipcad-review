from __future__ import annotations

import random
from pathlib import Path

import ezdxf

from tools.datasets.generate_complex_dxf_dataset import ensure_layer, save_deterministic

from .types import Bounds, GeneratedSource, VisionTarget


SUPPORTED_TEMPLATES = (
    "ship_section",
    "watertight_bulkhead",
    "deck_grid",
    "structural_detail",
    "title_revision_sheet",
)
TAXONOMY = {
    "welding_symbol": 0,
    "section_marker": 1,
    "title_block": 2,
    "revision_block": 3,
}

PAGE_WIDTH = 420.0
PAGE_HEIGHT = 260.0


def build_source(
    template: str,
    seed: int,
    group_id: str,
    output_path: Path,
) -> GeneratedSource:
    if template not in SUPPORTED_TEMPLATES:
        raise ValueError(f"unsupported vision source template: {template}")

    rng = random.Random(seed)
    doc = _base_document()
    modelspace = doc.modelspace()
    targets: list[VisionTarget] = []
    _add_page_frame(modelspace)
    _add_structural_background(modelspace, template, rng)
    _add_small_symbols(modelspace, rng, group_id, targets)
    _add_large_regions(modelspace, rng, group_id, targets)
    _add_hard_negatives(modelspace, rng)
    modelspace.add_text(
        f"{template.upper()} / SOURCE {group_id}",
        dxfattribs={"layer": "TEXT-NOTE", "height": 3.0},
    ).set_placement((18, 247))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    save_deterministic(doc, output_path)
    return GeneratedSource(
        group_id=group_id,
        scenario_id=f"{template}-{seed}",
        seed=seed,
        template=template,
        dxf_path=output_path.as_posix(),
        targets=tuple(targets),
    )


def _base_document() -> ezdxf.EzDxf:
    doc = ezdxf.new("R2010")
    for name, color in {
        "PAGE": 7,
        "STRUCTURE": 3,
        "STIFFENER": 4,
        "CENTER": 6,
        "OPENING": 5,
        "DIMENSION": 2,
        "TEXT-NOTE": 7,
        "SYM-WELD": 1,
        "SYM-SECTION": 2,
        "TITLE": 7,
        "REVISION": 1,
        "DISTRACTOR": 8,
    }.items():
        ensure_layer(doc, name, color)
    return doc


def _add_page_frame(modelspace) -> None:
    modelspace.add_lwpolyline(
        [
            (5, 5),
            (PAGE_WIDTH - 5, 5),
            (PAGE_WIDTH - 5, PAGE_HEIGHT - 5),
            (5, PAGE_HEIGHT - 5),
            (5, 5),
        ],
        dxfattribs={"layer": "PAGE"},
    )


def _add_structural_background(modelspace, template: str, rng: random.Random) -> None:
    builders = {
        "ship_section": _add_ship_section,
        "watertight_bulkhead": _add_watertight_bulkhead,
        "deck_grid": _add_deck_grid,
        "structural_detail": _add_structural_detail,
        "title_revision_sheet": _add_title_revision_sheet,
    }
    builders[template](modelspace, rng)


def _add_ship_section(modelspace, rng: random.Random) -> None:
    hull = [
        (20, 70),
        (48, 108),
        (95, 132),
        (155, 145),
        (220, 132),
        (275, 100),
        (292, 70),
        (260, 47),
        (155, 34),
        (52, 48),
        (20, 70),
    ]
    modelspace.add_lwpolyline(hull, dxfattribs={"layer": "STRUCTURE"})
    modelspace.add_line((20, 70), (292, 70), dxfattribs={"layer": "CENTER"})
    for x in range(42, 281, 24):
        top = 112 + rng.uniform(-8, 12)
        modelspace.add_line((x, 48), (x, top), dxfattribs={"layer": "STIFFENER"})
    for y in (58, 82, 106):
        modelspace.add_line((38, y), (276, y), dxfattribs={"layer": "STIFFENER"})


def _add_watertight_bulkhead(modelspace, rng: random.Random) -> None:
    modelspace.add_lwpolyline(
        [(20, 35), (292, 35), (292, 220), (20, 220), (20, 35)],
        dxfattribs={"layer": "STRUCTURE"},
    )
    for x in range(38, 286, 22):
        modelspace.add_line((x, 35), (x, 220), dxfattribs={"layer": "STIFFENER"})
    for y in range(55, 216, 28):
        modelspace.add_line((20, y), (292, y), dxfattribs={"layer": "STIFFENER"})
    for index in range(7):
        x = 48 + index * 34 + rng.uniform(-3, 3)
        y = 72 + (index % 3) * 42 + rng.uniform(-3, 3)
        modelspace.add_circle((x, y), 7, dxfattribs={"layer": "OPENING"})
        modelspace.add_circle((x, y), 12, dxfattribs={"layer": "STRUCTURE"})


def _add_deck_grid(modelspace, rng: random.Random) -> None:
    modelspace.add_lwpolyline(
        [(18, 32), (294, 32), (294, 222), (18, 222), (18, 32)],
        dxfattribs={"layer": "STRUCTURE"},
    )
    spacing_x = rng.choice((16, 18, 20))
    spacing_y = rng.choice((14, 16, 18))
    for x in range(18 + spacing_x, 294, spacing_x):
        layer = "STRUCTURE" if x % (spacing_x * 3) == 0 else "STIFFENER"
        modelspace.add_line((x, 32), (x, 222), dxfattribs={"layer": layer})
    for y in range(32 + spacing_y, 222, spacing_y):
        layer = "STRUCTURE" if y % (spacing_y * 3) == 0 else "STIFFENER"
        modelspace.add_line((18, y), (294, y), dxfattribs={"layer": layer})
    for x in (64, 128, 192, 256):
        modelspace.add_lwpolyline(
            [(x - 12, 92), (x + 12, 92), (x + 12, 116), (x - 12, 116), (x - 12, 92)],
            dxfattribs={"layer": "OPENING"},
        )


def _add_structural_detail(modelspace, rng: random.Random) -> None:
    origins = ((22, 134), (118, 134), (214, 134), (70, 42), (190, 42))
    for index, (x, y) in enumerate(origins):
        width = 72 + rng.uniform(-5, 5)
        height = 68 + rng.uniform(-5, 5)
        modelspace.add_lwpolyline(
            [(x, y), (x + width, y), (x + width, y + height), (x, y + height), (x, y)],
            dxfattribs={"layer": "STRUCTURE"},
        )
        modelspace.add_line(
            (x, y),
            (x + width, y + height),
            dxfattribs={"layer": "STIFFENER"},
        )
        modelspace.add_line(
            (x + width, y),
            (x, y + height),
            dxfattribs={"layer": "STIFFENER"},
        )
        modelspace.add_text(
            f"DETAIL {index + 1}",
            dxfattribs={"layer": "TEXT-NOTE", "height": 2.4},
        ).set_placement((x + 2, y + height + 4))


def _add_title_revision_sheet(modelspace, rng: random.Random) -> None:
    for row in range(4):
        for column in range(3):
            x = 20 + column * 92
            y = 54 + row * 42
            width = 76 + rng.uniform(-3, 3)
            height = 28 + rng.uniform(-2, 2)
            modelspace.add_lwpolyline(
                [(x, y), (x + width, y), (x + width, y + height), (x, y + height), (x, y)],
                dxfattribs={"layer": "STRUCTURE"},
            )
            modelspace.add_text(
                f"VIEW {row + 1}-{column + 1}",
                dxfattribs={"layer": "TEXT-NOTE", "height": 2.2},
            ).set_placement((x + 3, y + height / 2))


def _add_small_symbols(
    modelspace,
    rng: random.Random,
    group_id: str,
    targets: list[VisionTarget],
) -> None:
    anchors = [(38, 202), (92, 184), (146, 210), (204, 184), (252, 205), (122, 156)]
    rng.shuffle(anchors)
    for index, (x, y) in enumerate(anchors[:6], start=1):
        x += rng.uniform(-3, 3)
        y += rng.uniform(-3, 3)
        primary = modelspace.add_line(
            (x, y),
            (x + 16, y),
            dxfattribs={"layer": "SYM-WELD"},
        )
        modelspace.add_line(
            (x + 6, y),
            (x + 3, y - 5),
            dxfattribs={"layer": "SYM-WELD"},
        )
        modelspace.add_line(
            (x + 6, y),
            (x + 9, y - 5),
            dxfattribs={"layer": "SYM-WELD"},
        )
        modelspace.add_text(
            f"W{index}",
            dxfattribs={"layer": "SYM-WELD", "height": 2.2},
        ).set_placement((x + 18, y - 2))
        targets.append(
            _target(
                f"{group_id}-weld-{index:02d}",
                "welding_symbol",
                (x - 1, y - 7, x + 26, y + 4),
                primary.dxf.handle,
            )
        )

    section_anchors = [(32, 24), (78, 24), (134, 24), (190, 24), (246, 24), (270, 152)]
    rng.shuffle(section_anchors)
    for index, (x, y) in enumerate(section_anchors[:6], start=1):
        x += rng.uniform(-2, 2)
        y += rng.uniform(-2, 2)
        primary = modelspace.add_lwpolyline(
            [(x, y), (x + 8, y + 4), (x + 8, y - 4), (x, y)],
            dxfattribs={"layer": "SYM-SECTION"},
        )
        modelspace.add_line(
            (x + 8, y),
            (x + 18, y),
            dxfattribs={"layer": "SYM-SECTION"},
        )
        modelspace.add_text(
            f"S{index}",
            dxfattribs={"layer": "SYM-SECTION", "height": 2.4},
        ).set_placement((x + 19, y - 1.5))
        targets.append(
            _target(
                f"{group_id}-section-{index:02d}",
                "section_marker",
                (x - 1, y - 6, x + 27, y + 6),
                primary.dxf.handle,
            )
        )


def _add_large_regions(
    modelspace,
    rng: random.Random,
    group_id: str,
    targets: list[VisionTarget],
) -> None:
    title_x = 306.0
    title_y = 12.0
    title_width = 104.0
    title_height = 38.0
    title = modelspace.add_lwpolyline(
        [
            (title_x, title_y),
            (title_x + title_width, title_y),
            (title_x + title_width, title_y + title_height),
            (title_x, title_y + title_height),
            (title_x, title_y),
        ],
        dxfattribs={"layer": "TITLE"},
    )
    for offset in (11, 24):
        modelspace.add_line(
            (title_x, title_y + offset),
            (title_x + title_width, title_y + offset),
            dxfattribs={"layer": "TITLE"},
        )
    modelspace.add_line(
        (title_x + 30, title_y),
        (title_x + 30, title_y + title_height),
        dxfattribs={"layer": "TITLE"},
    )
    for index, text in enumerate(("DRAWING", f"SYN-{group_id}", "SCALE 1:50")):
        modelspace.add_text(
            text,
            dxfattribs={"layer": "TITLE", "height": 2.4},
        ).set_placement((title_x + 3, title_y + 4 + index * 12))
    targets.append(
        _target(
            f"{group_id}-title-01",
            "title_block",
            (title_x, title_y, title_x + title_width, title_y + title_height),
            title.dxf.handle,
        )
    )

    revision_x = 306.0
    revision_y = 56.0
    revision_width = 104.0
    revision_height = 34.0 + rng.choice((0.0, 4.0))
    revision = modelspace.add_lwpolyline(
        [
            (revision_x, revision_y),
            (revision_x + revision_width, revision_y),
            (revision_x + revision_width, revision_y + revision_height),
            (revision_x, revision_y + revision_height),
            (revision_x, revision_y),
        ],
        dxfattribs={"layer": "REVISION"},
    )
    for x_offset in (16, 72):
        modelspace.add_line(
            (revision_x + x_offset, revision_y),
            (revision_x + x_offset, revision_y + revision_height),
            dxfattribs={"layer": "REVISION"},
        )
    for row in range(1, 3):
        y = revision_y + row * revision_height / 3
        modelspace.add_line(
            (revision_x, y),
            (revision_x + revision_width, y),
            dxfattribs={"layer": "REVISION"},
        )
    modelspace.add_text(
        "REV DESCRIPTION DATE",
        dxfattribs={"layer": "REVISION", "height": 2.2},
    ).set_placement((revision_x + 2, revision_y + revision_height - 6))
    targets.append(
        _target(
            f"{group_id}-revision-01",
            "revision_block",
            (
                revision_x,
                revision_y,
                revision_x + revision_width,
                revision_y + revision_height,
            ),
            revision.dxf.handle,
        )
    )


def _add_hard_negatives(modelspace, rng: random.Random) -> None:
    table_x = 306.0
    table_y = 108.0
    table_width = 104.0
    table_height = 38.0
    modelspace.add_lwpolyline(
        [
            (table_x, table_y),
            (table_x + table_width, table_y),
            (table_x + table_width, table_y + table_height),
            (table_x, table_y + table_height),
            (table_x, table_y),
        ],
        dxfattribs={"layer": "DISTRACTOR"},
    )
    for row in range(1, 4):
        y = table_y + row * table_height / 4
        modelspace.add_line(
            (table_x, y),
            (table_x + table_width, y),
            dxfattribs={"layer": "DISTRACTOR"},
        )
    for column in range(1, 4):
        x = table_x + column * table_width / 4
        modelspace.add_line(
            (x, table_y),
            (x, table_y + table_height),
            dxfattribs={"layer": "DISTRACTOR"},
        )

    for index in range(6):
        x = 310 + index * 16
        y = 168 + rng.uniform(-4, 4)
        modelspace.add_line(
            (x, y),
            (x + 12, y + 12),
            dxfattribs={"layer": "DISTRACTOR"},
        )
        modelspace.add_lwpolyline(
            [(x + 12, y + 12), (x + 8, y + 10), (x + 10, y + 6)],
            dxfattribs={"layer": "DISTRACTOR"},
        )

    for offset in range(0, 90, 9):
        modelspace.add_line(
            (312, 198 + offset / 8),
            (402, 218 - offset / 10),
            dxfattribs={"layer": "DISTRACTOR"},
        )


def _target(
    target_id: str,
    class_name: str,
    bounds: tuple[float, float, float, float],
    source_ref: str,
) -> VisionTarget:
    return VisionTarget(
        target_id=target_id,
        class_id=TAXONOMY[class_name],
        class_name=class_name,
        cad_bounds=Bounds(*bounds),
        source_ref=source_ref,
    )

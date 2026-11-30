from __future__ import annotations

from pathlib import Path
from typing import Any

import ezdxf

from tools.datasets.generate_complex_dxf_dataset import (
    add_dimension,
    add_frame_mark,
    add_hatch,
    add_penetration_tag,
    add_penetration_tag_block,
    add_section_mark,
    add_section_mark_block,
    add_title,
    add_weld_symbol,
    base_doc,
    ensure_layer,
    save_deterministic,
)


def generate_revision_pair(scenario: dict[str, Any], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    for version in scenario["versions"]:
        version_no = str(version["versionNo"]).lower()
        path = output_dir / f"factory_bulkhead_revision_{version_no}.dxf"
        _build_version(scenario, version, path)
        files.append(path)
    return files


def _build_version(scenario: dict[str, Any], version: dict[str, Any], path: Path) -> None:
    doc = _bulkhead_doc()
    msp = doc.modelspace()
    width = float(scenario["geometry"]["width"])
    height = float(scenario["geometry"]["height"])
    drawing_no = str(scenario["drawing"]["drawingNo"])
    version_no = str(version["versionNo"])

    _add_structure(msp, width, height, float(scenario["geometry"]["frameSpacing"]))
    _add_penetrations(msp, _base_penetrations() + _changes_as_penetrations(version))
    _add_annotations(msp, width, height)
    _add_revision_records(msp, version["revisionRecords"])
    add_title(msp, drawing_no, revision=version_no, scale="1:75")
    save_deterministic(doc, path)


def _bulkhead_doc() -> ezdxf.EzDxf:
    doc = base_doc(
        {
            "S-BULKHEAD": 5,
            "S-CENTER": 6,
            "PIPE-PENETRATION": 30,
            "PIPE-CL": 6,
            "SYM-SECTION": 2,
            "SYM-REVISION": 1,
            "TEXT-REVISION": 7,
            "REINF-DOUBLER": 4,
        }
    )
    for name, color in {
        "PIPE-PENETRATION": 30,
        "PIPE-CL": 6,
        "SYM-SECTION": 2,
        "SYM-REVISION": 1,
        "TEXT-REVISION": 7,
        "REINF-DOUBLER": 4,
    }.items():
        ensure_layer(doc, name, color)
    add_penetration_tag_block(doc)
    add_section_mark_block(doc)
    _add_revision_block(doc)
    return doc


def _add_revision_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("REVISION_BLOCK")
    block.add_lwpolyline(
        [(0, 0), (90, 0), (90, 8), (0, 8), (0, 0)],
        dxfattribs={"layer": "SYM-REVISION"},
    )
    block.add_line((16, 0), (16, 8), dxfattribs={"layer": "SYM-REVISION"})
    block.add_attdef(
        "REVISION",
        (2, 2.5),
        dxfattribs={"layer": "SYM-REVISION", "height": 2.0},
    )
    block.add_attdef(
        "DESCRIPTION",
        (20, 2.5),
        dxfattribs={"layer": "SYM-REVISION", "height": 2.0},
    )


def _add_structure(
    msp: ezdxf.layouts.Modelspace,
    width: float,
    height: float,
    frame_spacing: float,
) -> None:
    msp.add_lwpolyline(
        [(0, 0), (width, 0), (width, height), (0, height), (0, 0)],
        dxfattribs={"layer": "S-BULKHEAD"},
    )
    msp.add_line((width / 2, 0), (width / 2, height), dxfattribs={"layer": "S-CENTER"})
    msp.add_line((0, height / 2), (width, height / 2), dxfattribs={"layer": "S-CENTER"})

    x = frame_spacing
    frame_index = 1
    while x < width:
        layer = "S-FRAME" if frame_index % 2 else "S-STIFFENER"
        msp.add_line((x, 0), (x, height), dxfattribs={"layer": layer})
        if layer == "S-FRAME":
            add_frame_mark(msp, (x, height + 10), f"F{frame_index:02d}")
        x += frame_spacing
        frame_index += 1

    for y in (height * 0.25, height * 0.75):
        msp.add_line((0, y), (width, y), dxfattribs={"layer": "S-STIFFENER"})

    add_hatch(msp, [(14, 14), (width - 14, 14), (width - 14, 24), (14, 24)])
    add_dimension(msp, (0, -22), (0, 0), (width, 0), 0)
    add_dimension(msp, (-24, 0), (0, 0), (0, height), 90)


def _base_penetrations() -> list[dict[str, Any]]:
    return [
        {
            "center": [95.0, 70.0],
            "radius": 7.0,
            "reinforcementRadius": 12.0,
            "tag": "P01",
        },
        {
            "center": [175.0, 112.0],
            "radius": 9.0,
            "reinforcementRadius": 14.0,
            "tag": "P02",
        },
    ]


def _changes_as_penetrations(version: dict[str, Any]) -> list[dict[str, Any]]:
    penetrations: list[dict[str, Any]] = []
    for index, change in enumerate(version.get("changes", []), start=3):
        penetrations.append(
            {
                "center": change["center"],
                "radius": change["radius"],
                "reinforcementRadius": change["reinforcementRadius"],
                "tag": f"P{index:02d}",
            }
        )
    return penetrations


def _add_penetrations(
    msp: ezdxf.layouts.Modelspace, penetrations: list[dict[str, Any]]
) -> None:
    for item in penetrations:
        x, y = (float(value) for value in item["center"])
        radius = float(item["radius"])
        reinforcement = float(item["reinforcementRadius"])
        tag = str(item["tag"])

        msp.add_circle((x, y), radius, dxfattribs={"layer": "PIPE-PENETRATION"})
        msp.add_circle((x, y), reinforcement, dxfattribs={"layer": "REINF-DOUBLER"})
        msp.add_line((x - reinforcement - 6, y), (x + reinforcement + 6, y), dxfattribs={"layer": "PIPE-CL"})
        msp.add_line((x, y - reinforcement - 6), (x, y + reinforcement + 6), dxfattribs={"layer": "PIPE-CL"})
        msp.add_line((x - reinforcement, y - reinforcement), (x - radius, y - radius), dxfattribs={"layer": "REINF-DOUBLER"})
        msp.add_line((x + radius, y + radius), (x + reinforcement, y + reinforcement), dxfattribs={"layer": "REINF-DOUBLER"})
        add_penetration_tag(msp, (x + reinforcement + 9, y + reinforcement + 4), tag)
        add_weld_symbol(msp, (x - reinforcement - 18, y - reinforcement - 8), "FW", rotation=0)


def _add_annotations(msp: ezdxf.layouts.Modelspace, width: float, height: float) -> None:
    add_section_mark(msp, (-18, height / 2), "A-A", rotation=0)
    add_section_mark(msp, (width + 18, height / 2), "A-A", rotation=180)
    msp.add_text(
        "W.T. BULKHEAD REVISION PAIR",
        dxfattribs={"layer": "TEXT-NOTE", "height": 3.0},
    ).set_placement((70, height + 22))
    msp.add_mtext(
        "Synthetic dataset factory sample: bulkhead, frames, penetrations, reinforcement, revision records and symbols",
        dxfattribs={"layer": "TEXT-NOTE", "char_height": 2.2},
    ).set_location((18, -42))


def _add_revision_records(
    msp: ezdxf.layouts.Modelspace, records: list[dict[str, Any]]
) -> None:
    for index, record in enumerate(records):
        revision = str(record["revision"])
        description = str(record["description"])
        y = -72 - index * 10
        ref = msp.add_blockref("REVISION_BLOCK", (18, y), dxfattribs={"layer": "SYM-REVISION"})
        ref.add_attrib(
            "REVISION",
            revision,
            insert=(20, y + 2.5),
            dxfattribs={"layer": "SYM-REVISION", "height": 2.0},
        )
        ref.add_attrib(
            "DESCRIPTION",
            description,
            insert=(38, y + 2.5),
            dxfattribs={"layer": "SYM-REVISION", "height": 2.0},
        )
        msp.add_text(
            f"REV {revision} {description}",
            dxfattribs={"layer": "TEXT-REVISION", "height": 2.2},
        ).set_placement((18, y + 10))

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import ezdxf


ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "datasets" / "parser"
CASE_DIR = DATASET_DIR / "cases"
MANIFEST_PATH = DATASET_DIR / "manifest.json"
FIXED_DXF_TIMESTAMP = "2451545.0"
FIXED_DXF_CREATED_BY = "1.4.4 @ 2000-01-01T00:00:00+00:00"
FIXED_DXF_GUID = "{00000000-0000-0000-0000-000000000000}"


@dataclass(frozen=True)
class ParserCase:
    case_id: str
    file_name: str
    title: str
    description: str
    builder: Callable[[Path], None]
    parser_expectations: dict[str, object]
    preview_expectations: dict[str, object]


def ensure_layer(doc: ezdxf.EzDxf, name: str, color: int = 7) -> None:
    if name not in doc.layers:
        doc.layers.add(name, color=color)


def save_deterministic(doc: ezdxf.EzDxf, path: Path) -> None:
    doc.header["$TDCREATE"] = float(FIXED_DXF_TIMESTAMP)
    doc.header["$TDUCREATE"] = float(FIXED_DXF_TIMESTAMP)
    doc.header["$TDUPDATE"] = float(FIXED_DXF_TIMESTAMP)
    doc.header["$TDUUPDATE"] = float(FIXED_DXF_TIMESTAMP)
    doc.header["$FINGERPRINTGUID"] = FIXED_DXF_GUID
    doc.header["$VERSIONGUID"] = FIXED_DXF_GUID
    doc.saveas(path)

    content = path.read_text(encoding="utf-8", errors="ignore")
    for variable in ("TDCREATE", "TDUCREATE", "TDUPDATE", "TDUUPDATE"):
        content = re.sub(rf"(\${variable}\n\s*40\n)[^\n]+", rf"\g<1>{FIXED_DXF_TIMESTAMP}", content)
    content = re.sub(
        r"\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}",
        FIXED_DXF_GUID,
        content,
    )
    content = re.sub(r"1\.4\.4 @ [0-9T:\-+.]+", FIXED_DXF_CREATED_BY, content)
    content = normalize_class_section(content)
    path.write_text(content, encoding="utf-8", newline="\n")


def normalize_class_section(content: str) -> str:
    lines = content.splitlines(keepends=True)
    body_start = _find_group_sequence(lines, ("0", "SECTION", "2", "CLASSES"))
    if body_start < 0:
        return content
    body_start += 4
    section_end = _find_group_sequence(lines, ("0", "ENDSEC"), body_start)
    if section_end < 0:
        return content

    body = "".join(lines[body_start:section_end])
    prefix, records = _split_class_records(body)
    if len(records) < 2:
        return content
    ordered = sorted(records, key=_class_record_name)
    return (
        "".join(lines[:body_start])
        + prefix
        + "".join(ordered)
        + "".join(lines[section_end:])
    )


def _find_group_sequence(
    lines: list[str],
    values: tuple[str, ...],
    start: int = 0,
) -> int:
    limit = len(lines) - len(values) + 1
    for index in range(start, limit):
        if tuple(line.strip() for line in lines[index : index + len(values)]) == values:
            return index
    return -1


def _split_class_records(body: str) -> tuple[str, list[str]]:
    lines = body.splitlines(keepends=True)
    prefix: list[str] = []
    records: list[str] = []
    index = 0
    while index < len(lines):
        if _is_class_record_start(lines, index):
            end = index + 2
            while end < len(lines) and not _is_class_record_start(lines, end):
                end += 1
            records.append("".join(lines[index:end]))
            index = end
        else:
            prefix.append(lines[index])
            index += 1
    return "".join(prefix), records


def _is_class_record_start(lines: list[str], index: int) -> bool:
    return (
        index + 1 < len(lines)
        and lines[index].strip() == "0"
        and lines[index + 1].strip() == "CLASS"
    )


def _class_record_name(record: str) -> str:
    lines = [line.strip() for line in record.splitlines()]
    for index, line in enumerate(lines[:-1]):
        if line == "1":
            return lines[index + 1].upper()
    return ""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def base_doc(extra_layers: dict[str, int] | None = None) -> ezdxf.EzDxf:
    doc = ezdxf.new("R2010")
    layers = {
        "TITLE": 7,
        "S-FRAME": 3,
        "S-STIFFENER": 4,
        "DIM-MAIN": 2,
        "TEXT-NOTE": 7,
        "H-SECTION": 8,
        "SYM-WELD": 1,
    }
    layers.update(extra_layers or {})
    for name, color in layers.items():
        ensure_layer(doc, name, color)
    add_title_block(doc)
    add_weld_symbol_block(doc)
    add_frame_mark_block(doc)
    return doc


def add_title_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("TITLE_BLOCK")
    block.add_lwpolyline([(0, 0), (90, 0), (90, 28), (0, 28), (0, 0)], dxfattribs={"layer": "TITLE"})
    block.add_line((0, 18), (90, 18), dxfattribs={"layer": "TITLE"})
    block.add_line((20, 0), (20, 28), dxfattribs={"layer": "TITLE"})
    block.add_attdef("DRAWING_NO", (24, 21), dxfattribs={"layer": "TITLE", "height": 2.5})
    block.add_attdef("REVISION", (24, 14), dxfattribs={"layer": "TITLE", "height": 2.5})
    block.add_attdef("SCALE", (24, 7), dxfattribs={"layer": "TITLE", "height": 2.5})


def add_weld_symbol_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("WELD_SYMBOL")
    block.add_line((0, 0), (10, 0), dxfattribs={"layer": "SYM-WELD"})
    block.add_line((4, 0), (2, -3), dxfattribs={"layer": "SYM-WELD"})
    block.add_line((4, 0), (6, -3), dxfattribs={"layer": "SYM-WELD"})
    block.add_attdef("WELD_CODE", (12, -1), dxfattribs={"layer": "SYM-WELD", "height": 1.8})


def add_frame_mark_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("FRAME_MARK")
    block.add_circle((0, 0), 3, dxfattribs={"layer": "S-FRAME"})
    block.add_attdef("FRAME_NO", (-2, -1), dxfattribs={"layer": "S-FRAME", "height": 1.6})


def add_penetration_tag_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("PENETRATION_TAG")
    block.add_circle((0, 0), 4, dxfattribs={"layer": "PIPE-PENETRATION"})
    block.add_line((-5, 0), (5, 0), dxfattribs={"layer": "PIPE-CL"})
    block.add_line((0, -5), (0, 5), dxfattribs={"layer": "PIPE-CL"})
    block.add_attdef("PEN_ID", (6, -1), dxfattribs={"layer": "PIPE-PENETRATION", "height": 1.8})


def add_section_mark_block(doc: ezdxf.EzDxf) -> None:
    block = doc.blocks.new("SECTION_MARK")
    block.add_lwpolyline([(0, 0), (8, 3), (8, -3), (0, 0)], dxfattribs={"layer": "SYM-SECTION"})
    block.add_line((8, 0), (18, 0), dxfattribs={"layer": "SYM-SECTION"})
    block.add_attdef("SEC_ID", (20, -1.5), dxfattribs={"layer": "SYM-SECTION", "height": 2.0})


def add_title(msp: ezdxf.layouts.Modelspace, drawing_no: str, revision: str = "V1", scale: str = "1:50") -> None:
    insert = msp.add_blockref("TITLE_BLOCK", (250, -45), dxfattribs={"layer": "TITLE"})
    insert.add_attrib("DRAWING_NO", drawing_no, insert=(274, -24), dxfattribs={"layer": "TITLE", "height": 2.5})
    insert.add_attrib("REVISION", revision, insert=(274, -31), dxfattribs={"layer": "TITLE", "height": 2.5})
    insert.add_attrib("SCALE", scale, insert=(274, -38), dxfattribs={"layer": "TITLE", "height": 2.5})
    msp.add_text("ShipCAD synthetic parser baseline", dxfattribs={"layer": "TITLE", "height": 2.5}).set_placement((253, -15))


def add_dimension(
    msp: ezdxf.layouts.Modelspace,
    base: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    angle: float = 0,
    layer: str = "DIM-MAIN",
) -> None:
    dimension = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dxfattribs={"layer": layer})
    dimension.render()


def add_hatch(msp: ezdxf.layouts.Modelspace, points: list[tuple[float, float]]) -> None:
    hatch = msp.add_hatch(color=8, dxfattribs={"layer": "H-SECTION"})
    hatch.paths.add_polyline_path(points, is_closed=True)


def add_weld_symbol(
    msp: ezdxf.layouts.Modelspace,
    insert: tuple[float, float],
    code: str | None,
    rotation: float = 0,
) -> None:
    ref = msp.add_blockref("WELD_SYMBOL", insert, dxfattribs={"layer": "SYM-WELD", "rotation": rotation})
    if code is not None:
        ref.add_attrib("WELD_CODE", code, insert=(insert[0] + 12, insert[1] - 1), dxfattribs={"layer": "SYM-WELD", "height": 1.8})


def add_frame_mark(msp: ezdxf.layouts.Modelspace, insert: tuple[float, float], frame_no: str) -> None:
    ref = msp.add_blockref("FRAME_MARK", insert, dxfattribs={"layer": "S-FRAME"})
    ref.add_attrib("FRAME_NO", frame_no, insert=(insert[0] - 2, insert[1] - 1), dxfattribs={"layer": "S-FRAME", "height": 1.6})


def add_penetration_tag(msp: ezdxf.layouts.Modelspace, insert: tuple[float, float], tag: str) -> None:
    ref = msp.add_blockref("PENETRATION_TAG", insert, dxfattribs={"layer": "PIPE-PENETRATION"})
    ref.add_attrib("PEN_ID", tag, insert=(insert[0] + 6, insert[1] - 1), dxfattribs={"layer": "PIPE-PENETRATION", "height": 1.8})


def add_section_mark(
    msp: ezdxf.layouts.Modelspace,
    insert: tuple[float, float],
    section_id: str | None,
    rotation: float = 0,
    layer: str = "SYM-SECTION",
) -> None:
    ref = msp.add_blockref("SECTION_MARK", insert, dxfattribs={"layer": layer, "rotation": rotation})
    if section_id is not None:
        ref.add_attrib("SEC_ID", section_id, insert=(insert[0] + 20, insert[1] - 1.5), dxfattribs={"layer": layer, "height": 2.0})


def build_complex_ship_section(path: Path) -> None:
    doc = base_doc({"S-HULL": 1, "S-CENTER": 6, "E-OUTLINE": 140})
    msp = doc.modelspace()

    hull = [(0, 0), (24, 18), (78, 27), (145, 26), (202, 18), (230, 0), (205, -18), (118, -27), (32, -18), (0, 0)]
    msp.add_lwpolyline(hull, dxfattribs={"layer": "S-HULL"})
    msp.add_lwpolyline([(18, -10), (55, 9), (112, 15), (176, 10), (215, -9)], dxfattribs={"layer": "S-STIFFENER"})
    msp.add_arc((115, 0), 72, 16, 164, dxfattribs={"layer": "S-HULL"})
    msp.add_line((0, 0), (230, 0), dxfattribs={"layer": "S-CENTER"})
    msp.add_line((115, -30), (115, 32), dxfattribs={"layer": "S-CENTER"})

    for index, x in enumerate(range(20, 221, 20), start=1):
        msp.add_line((x, -17), (x, 22), dxfattribs={"layer": "S-FRAME"})
        add_frame_mark(msp, (x, 31), f"F{index:02d}")
    for y in (-16, -8, 8, 16):
        msp.add_line((18, y), (212, y), dxfattribs={"layer": "S-STIFFENER"})
    for x in range(35, 210, 35):
        msp.add_circle((x, 0), 3.5, dxfattribs={"layer": "E-OUTLINE"})

    add_hatch(msp, [(18, -10), (56, 8), (112, 14), (176, 9), (212, -8), (198, -16), (115, -24), (32, -16)])
    add_hatch(msp, [(90, -5), (140, -5), (140, 5), (90, 5)])

    for index, x in enumerate(range(35, 210, 35), start=1):
        add_weld_symbol(msp, (x - 8, 20), f"FW{index}", rotation=0)

    add_dimension(msp, (0, -42), (0, 0), (230, 0), 0)
    add_dimension(msp, (-16, 0), (0, -27), (0, 27), 90)
    add_dimension(msp, (115, 42), (20, 22), (220, 22), 0)
    msp.add_text("MAIN DECK", dxfattribs={"layer": "TEXT-NOTE", "height": 3.0}).set_placement((92, 23))
    msp.add_text("CENTERLINE", dxfattribs={"layer": "TEXT-NOTE", "height": 2.4}).set_placement((119, 2))
    msp.add_mtext("Synthetic section: frames, stiffeners, hatch and weld symbols", dxfattribs={"layer": "TEXT-NOTE", "char_height": 2.2}).set_location((12, -36))
    add_title(msp, "SYN-SECTION-001")
    save_deterministic(doc, path)


def build_dense_deck_grid(path: Path) -> None:
    doc = base_doc({"S-HULL": 1, "S-BULKHEAD": 5, "E-OUTLINE": 140})
    msp = doc.modelspace()

    msp.add_lwpolyline([(0, 0), (360, 0), (360, 160), (0, 160), (0, 0)], dxfattribs={"layer": "S-HULL"})
    for x in range(0, 361, 12):
        layer = "S-FRAME" if x % 24 == 0 else "S-STIFFENER"
        msp.add_line((x, 0), (x, 160), dxfattribs={"layer": layer})
    for y in range(0, 161, 10):
        layer = "S-BULKHEAD" if y % 40 == 0 else "S-STIFFENER"
        msp.add_line((0, y), (360, y), dxfattribs={"layer": layer})
    for x in range(24, 349, 36):
        add_frame_mark(msp, (x, 170), f"D{x:03d}")
    for x in range(30, 340, 40):
        for y in range(25, 145, 40):
            msp.add_circle((x, y), 4.0, dxfattribs={"layer": "E-OUTLINE"})
            add_weld_symbol(msp, (x + 7, y + 7), "FW", rotation=45)
    for x in range(18, 330, 60):
        add_hatch(msp, [(x, 18), (x + 42, 18), (x + 42, 48), (x, 48)])
    for x in range(18, 330, 60):
        msp.add_lwpolyline([(x, 92), (x + 42, 92), (x + 42, 128), (x, 128), (x, 92)], dxfattribs={"layer": "S-HULL"})

    add_dimension(msp, (0, -22), (0, 0), (360, 0), 0)
    add_dimension(msp, (-24, 0), (0, 0), (0, 160), 90)
    add_dimension(msp, (0, 184), (0, 160), (360, 160), 0)
    add_dimension(msp, (384, 0), (360, 0), (360, 160), 90)
    for index, y in enumerate(range(20, 151, 30), start=1):
        msp.add_text(f"DECK LONGITUDINAL {index}", dxfattribs={"layer": "TEXT-NOTE", "height": 2.2}).set_placement((8, y + 2))
    msp.add_mtext("Synthetic deck grid: dense frames, equipment openings, hatch panels and repeated symbols", dxfattribs={"layer": "TEXT-NOTE", "char_height": 2.4}).set_location((110, -34))
    add_title(msp, "SYN-DECK-002", scale="1:100")
    save_deterministic(doc, path)


def build_bulkhead_penetration_plan(path: Path, inject_review_failures: bool = False) -> None:
    doc = base_doc({"S-BULKHEAD": 5, "S-CENTER": 6})
    for name, color in {
        "PIPE-PENETRATION": 30,
        "PIPE-CL": 6,
        "SYM-SECTION": 2,
        "REINF-DOUBLER": 4,
    }.items():
        ensure_layer(doc, name, color)
    add_penetration_tag_block(doc)
    add_section_mark_block(doc)
    msp = doc.modelspace()

    msp.add_lwpolyline([(0, 0), (320, 0), (320, 180), (0, 180), (0, 0)], dxfattribs={"layer": "S-BULKHEAD"})
    msp.add_line((160, 0), (160, 180), dxfattribs={"layer": "S-CENTER"})
    msp.add_line((0, 90), (320, 90), dxfattribs={"layer": "S-CENTER"})

    for x in range(20, 321, 30):
        layer = "S-FRAME" if x % 60 == 20 else "S-STIFFENER"
        msp.add_line((x, 0), (x, 180), dxfattribs={"layer": layer})
        if x % 60 == 20:
            add_frame_mark(msp, (x, 190), f"B{x:03d}")
    for y in range(20, 181, 20):
        layer = "S-BULKHEAD" if y % 40 == 20 else "S-STIFFENER"
        msp.add_line((0, y), (320, y), dxfattribs={"layer": layer})

    penetrations = [
        (50, 45, 8, "P01"),
        (95, 72, 6, "P02"),
        (130, 122, 10, "P03"),
        (178, 52, 7, "P04"),
        (218, 110, 9, "P05"),
        (268, 72, 6, "P06"),
        (288, 138, 8, "P07"),
        (68, 138, 7, "P08"),
    ]
    for index, (x, y, radius, tag) in enumerate(penetrations):
        msp.add_circle((x, y), radius, dxfattribs={"layer": "PIPE-PENETRATION"})
        msp.add_circle((x, y), radius + 5, dxfattribs={"layer": "REINF-DOUBLER"})
        msp.add_line((x - radius - 6, y - radius - 6), (x - radius - 1, y - radius - 1), dxfattribs={"layer": "REINF-DOUBLER"})
        msp.add_line((x + radius + 1, y + radius + 1), (x + radius + 6, y + radius + 6), dxfattribs={"layer": "REINF-DOUBLER"})
        msp.add_line((x - radius - 10, y), (x + radius + 10, y), dxfattribs={"layer": "PIPE-CL"})
        msp.add_line((x, y - radius - 10), (x, y + radius + 10), dxfattribs={"layer": "PIPE-CL"})
        add_hatch(
            msp,
            [
                (x - radius - 8, y - radius - 8),
                (x + radius + 8, y - radius - 8),
                (x + radius + 8, y + radius + 8),
                (x - radius - 8, y + radius + 8),
            ],
        )
        add_penetration_tag(msp, (x + radius + 14, y + radius + 6), tag)
        weld_code = None if inject_review_failures and index == 0 else "FW"
        add_weld_symbol(msp, (x - radius - 14, y - radius - 8), weld_code, rotation=0)

    for y in (42, 90, 138):
        msp.add_lwpolyline([(15, y - 6), (305, y - 6), (305, y + 6), (15, y + 6), (15, y - 6)], dxfattribs={"layer": "PIPE-CL"})
    add_section_mark(msp, (-18, 90), "A-A", rotation=0)
    add_section_mark(msp, (338, 90), None if inject_review_failures else "A-A", rotation=180)
    add_section_mark(msp, (160, 204), "B-B", rotation=270)
    if inject_review_failures:
        add_section_mark(msp, (160, -12), "C-C", rotation=90, layer="S-BULKHEAD")

    add_dimension(msp, (0, -22), (0, 0), (320, 0), 0)
    add_dimension(msp, (-24, 0), (0, 0), (0, 180), 90)
    add_dimension(msp, (0, 202), (0, 180), (320, 180), 0)
    add_dimension(msp, (344, 0), (320, 0), (320, 180), 90)
    add_dimension(
        msp,
        (50, 24),
        (50, 45),
        (95, 72),
        0,
        layer="S-BULKHEAD" if inject_review_failures else "DIM-MAIN",
    )

    msp.add_text("W.T. BULKHEAD PENETRATION PLAN", dxfattribs={"layer": "TEXT-NOTE", "height": 3.0}).set_placement((70, 188))
    msp.add_text("PIPE SLEEVE COLLARS TO BE CONTINUOUS WELDED", dxfattribs={"layer": "TEXT-NOTE", "height": 2.4}).set_placement((18, -35))
    msp.add_mtext("Synthetic bulkhead fixture: penetrations, reinforcement collars, pipe centerlines, section marks and weld symbols", dxfattribs={"layer": "TEXT-NOTE", "char_height": 2.2}).set_location((20, -48))
    if inject_review_failures:
        msp.add_text("TBD PENETRATION MATERIAL", dxfattribs={"layer": "TEXT-NOTE", "height": 2.4}).set_placement((185, -35))
    add_title(msp, "SYN-BULKHEAD-004" if inject_review_failures else "SYN-BULKHEAD-003", scale="1:75")
    save_deterministic(doc, path)


def build_bulkhead_multi_defect_review(path: Path) -> None:
    build_bulkhead_penetration_plan(path, inject_review_failures=True)


CASES = [
    ParserCase(
        case_id="complex_ship_section",
        file_name="complex_ship_section.dxf",
        title="Complex Ship Section",
        description="Synthetic mid-complexity ship section with hull contour, frames, stiffeners, hatches, dimensions, title attributes and weld symbols.",
        builder=build_complex_ship_section,
        parser_expectations={
            "minEntityCount": 70,
            "requiredLayers": ["TITLE", "S-HULL", "S-FRAME", "S-STIFFENER", "S-CENTER", "DIM-MAIN", "TEXT-NOTE", "H-SECTION", "SYM-WELD", "E-OUTLINE"],
            "requiredBlocks": ["TITLE_BLOCK", "FRAME_MARK", "WELD_SYMBOL"],
            "requiredEntityTypes": ["LINE", "LWPOLYLINE", "ARC", "CIRCLE", "HATCH", "INSERT", "ATTRIB", "DIMENSION", "TEXT", "MTEXT"],
            "minTypeCounts": {"LINE": 17, "INSERT": 17, "ATTRIB": 19, "DIMENSION": 3, "HATCH": 2},
            "requiredTexts": ["MAIN DECK", "CENTERLINE", "Synthetic section"],
            "bounds": {"minWidth": 280, "minHeight": 70},
        },
        preview_expectations={
            "dxfViewerParser": "required",
            "minDxfViewerEntities": 55,
            "minLayerCount": 10,
            "requiresWebglSmoke": True,
        },
    ),
    ParserCase(
        case_id="dense_deck_grid",
        file_name="dense_deck_grid.dxf",
        title="Dense Deck Grid",
        description="Synthetic dense deck plan with repeated frames, longitudinal members, block references, equipment outlines, hatch panels, dimensions and notes.",
        builder=build_dense_deck_grid,
        parser_expectations={
            "minEntityCount": 150,
            "requiredLayers": ["TITLE", "S-HULL", "S-FRAME", "S-STIFFENER", "S-BULKHEAD", "DIM-MAIN", "TEXT-NOTE", "H-SECTION", "SYM-WELD", "E-OUTLINE"],
            "requiredBlocks": ["TITLE_BLOCK", "FRAME_MARK", "WELD_SYMBOL"],
            "requiredEntityTypes": ["LINE", "LWPOLYLINE", "CIRCLE", "HATCH", "INSERT", "ATTRIB", "DIMENSION", "TEXT", "MTEXT"],
            "minTypeCounts": {"LINE": 48, "CIRCLE": 20, "INSERT": 35, "ATTRIB": 37, "DIMENSION": 4, "HATCH": 6},
            "requiredTexts": ["DECK LONGITUDINAL", "Synthetic deck grid"],
            "bounds": {"minWidth": 400, "minHeight": 220},
        },
        preview_expectations={
            "dxfViewerParser": "required",
            "minDxfViewerEntities": 130,
            "minLayerCount": 10,
            "requiresWebglSmoke": True,
        },
    ),
    ParserCase(
        case_id="bulkhead_penetration_plan",
        file_name="bulkhead_penetration_plan.dxf",
        title="Bulkhead Penetration Plan",
        description="Synthetic watertight bulkhead plan with pipe penetrations, reinforcement collars, centerlines, section marks, dimensions, title attributes and weld symbols.",
        builder=build_bulkhead_penetration_plan,
        parser_expectations={
            "minEntityCount": 100,
            "requiredLayers": ["TITLE", "S-BULKHEAD", "S-FRAME", "S-STIFFENER", "S-CENTER", "DIM-MAIN", "TEXT-NOTE", "H-SECTION", "SYM-WELD", "PIPE-PENETRATION", "PIPE-CL", "SYM-SECTION", "REINF-DOUBLER"],
            "requiredBlocks": ["TITLE_BLOCK", "FRAME_MARK", "WELD_SYMBOL", "PENETRATION_TAG", "SECTION_MARK"],
            "requiredEntityTypes": ["LINE", "LWPOLYLINE", "CIRCLE", "HATCH", "INSERT", "ATTRIB", "DIMENSION", "TEXT", "MTEXT"],
            "minTypeCounts": {"LINE": 45, "CIRCLE": 16, "INSERT": 23, "ATTRIB": 25, "DIMENSION": 5, "HATCH": 8},
            "requiredTexts": ["W.T. BULKHEAD", "PIPE SLEEVE", "Synthetic bulkhead"],
            "bounds": {"minWidth": 380, "minHeight": 240},
        },
        preview_expectations={
            "dxfViewerParser": "required",
            "minDxfViewerEntities": 100,
            "minLayerCount": 13,
            "requiresWebglSmoke": True,
        },
    ),
    ParserCase(
        case_id="bulkhead_multi_defect_review",
        file_name="bulkhead_multi_defect_review.dxf",
        title="Bulkhead Multi-Defect Review",
        description="Synthetic watertight bulkhead plan with five controlled deterministic review defects.",
        builder=build_bulkhead_multi_defect_review,
        parser_expectations={
            "minEntityCount": 100,
            "requiredLayers": ["TITLE", "S-BULKHEAD", "S-FRAME", "S-STIFFENER", "S-CENTER", "DIM-MAIN", "TEXT-NOTE", "H-SECTION", "SYM-WELD", "PIPE-PENETRATION", "PIPE-CL", "SYM-SECTION", "REINF-DOUBLER"],
            "requiredBlocks": ["TITLE_BLOCK", "FRAME_MARK", "WELD_SYMBOL", "PENETRATION_TAG", "SECTION_MARK"],
            "requiredEntityTypes": ["LINE", "LWPOLYLINE", "CIRCLE", "HATCH", "INSERT", "ATTRIB", "DIMENSION", "TEXT", "MTEXT"],
            "minTypeCounts": {"LINE": 45, "CIRCLE": 16, "INSERT": 24, "ATTRIB": 24, "DIMENSION": 5, "HATCH": 8},
            "requiredTexts": ["W.T. BULKHEAD", "PIPE SLEEVE", "TBD PENETRATION MATERIAL"],
            "bounds": {"minWidth": 360, "minHeight": 240},
        },
        preview_expectations={
            "dxfViewerParser": "required",
            "minDxfViewerEntities": 100,
            "minLayerCount": 13,
            "requiresWebglSmoke": True,
        },
    ),
]


def build_manifest() -> dict[str, object]:
    preserved_samples = _preserved_manifest_samples()
    samples = []
    for case in CASES:
        file_path = CASE_DIR / case.file_name
        samples.append(
            {
                "id": case.case_id,
                "file": f"cases/{case.file_name}",
                "format": "dxf",
                "title": case.title,
                "description": case.description,
                "source": "Self-created synthetic CAD fixture generated inside this repository.",
                "license": "AGPL-3.0-only",
                "generatedBy": "tools/generate_complex_dxf_dataset.py",
                "generationProfile": case.case_id,
                "sha256": sha256(file_path),
                "parserExpectations": case.parser_expectations,
                "previewExpectations": case.preview_expectations,
            }
        )
    return {
        "datasetVersion": "0.3.0",
        "generatedBy": "multiple deterministic generators",
        "samples": samples + preserved_samples,
    }


def _preserved_manifest_samples() -> list[dict[str, object]]:
    if not MANIFEST_PATH.exists():
        return []
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return [
        sample
        for sample in manifest.get("samples", [])
        if sample.get("generatedBy") != "tools/generate_complex_dxf_dataset.py"
    ]


def main() -> None:
    CASE_DIR.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        case.builder(CASE_DIR / case.file_name)
    MANIFEST_PATH.write_text(json.dumps(build_manifest(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated {len(CASES)} complex parser cases in {DATASET_DIR}")


if __name__ == "__main__":
    main()

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from .types import Bounds


CLASS_COLORS = {
    "welding_symbol": "#dc2626",
    "section_marker": "#2563eb",
    "title_block": "#16a34a",
    "revision_block": "#9333ea",
}


def write_box_preview(
    source_path: Path,
    output_path: Path,
    boxes: list[tuple[str, Bounds]],
) -> None:
    with Image.open(source_path) as opened:
        image = opened.convert("RGB")
    drawing = ImageDraw.Draw(image)
    for class_name, bounds in boxes:
        color = CLASS_COLORS.get(class_name, "#111827")
        coordinates = (
            round(bounds.min_x),
            round(bounds.min_y),
            round(bounds.max_x),
            round(bounds.max_y),
        )
        drawing.rectangle(coordinates, outline=color, width=3)
        drawing.text(
            (coordinates[0] + 3, coordinates[1] + 3),
            class_name,
            fill=color,
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")

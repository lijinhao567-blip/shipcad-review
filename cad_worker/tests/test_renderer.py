from pathlib import Path

import ezdxf
from PIL import Image

from cad_worker.app.renderer import render_dxf_to_png


def test_render_valid_sample_to_png(tmp_path: Path) -> None:
    output = tmp_path / "render.png"

    metadata = render_dxf_to_png(Path("samples/dxf/valid_ship_section.dxf"), output, width=800, height=600)

    assert metadata["renderer"] == "ezdxf-matplotlib"
    assert metadata["width"] == 800
    assert metadata["height"] == 600
    assert metadata["modelBounds"]["minX"] < metadata["modelBounds"]["maxX"]
    assert metadata["modelBounds"]["minY"] < metadata["modelBounds"]["maxY"]
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert output.stat().st_size > 1000


def test_render_aci7_entities_on_white_background(tmp_path: Path) -> None:
    source = tmp_path / "aci7-line.dxf"
    output = tmp_path / "render.png"
    doc = ezdxf.new("R2010")
    doc.modelspace().add_line((0, 0), (100, 100))
    doc.saveas(source)

    render_dxf_to_png(source, output, width=800, height=600)

    with Image.open(output) as image:
        grayscale = image.convert("L")
        assert sum(grayscale.histogram()[:250]) > 0

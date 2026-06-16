from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

from cad_worker.app.renderer import render_dxf_to_png


def render_source_variants(
    source_path: Path,
    output_dir: Path,
    *,
    width: int,
    height: int,
    count: int,
    seed: int,
) -> tuple[dict, list[Path]]:
    if count <= 0:
        raise ValueError("render variant count must be positive")

    output_dir.mkdir(parents=True, exist_ok=True)
    base_path = output_dir / "full-v00.png"
    metadata = render_dxf_to_png(
        source_path,
        base_path,
        width=width,
        height=height,
    )
    paths = [base_path]
    with Image.open(base_path) as opened:
        base = opened.convert("RGB")
    for index in range(1, count):
        output_path = output_dir / f"full-v{index:02d}.png"
        _variant(base, seed, index).save(output_path, format="PNG")
        paths.append(output_path)
    return metadata, paths


def _variant(base: Image.Image, seed: int, index: int) -> Image.Image:
    profile = index % 3
    if profile == 1:
        adjusted = ImageEnhance.Contrast(base).enhance(0.82)
        return ImageEnhance.Brightness(adjusted).enhance(0.97)
    if profile == 2:
        adjusted = base.filter(ImageFilter.GaussianBlur(radius=0.55))
        return ImageEnhance.Sharpness(adjusted).enhance(0.75)
    return _add_deterministic_noise(base, seed + index * 1009)


def _add_deterministic_noise(base: Image.Image, seed: int) -> Image.Image:
    rng = random.Random(seed)
    noise = Image.new("RGB", (64, 64))
    noise.putdata(
        [
            (value, value, value)
            for value in (rng.randint(96, 160) for _ in range(64 * 64))
        ]
    )
    overlay = noise.resize(base.size, Image.Resampling.BILINEAR)
    return Image.blend(base, overlay, 0.035)

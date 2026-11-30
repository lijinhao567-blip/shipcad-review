from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.vision_dataset.config import load_generation_config
from tools.vision_dataset.generator import generate_dataset, safe_clean_output


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate the deterministic ShipCAD Phase 1 YOLO dataset."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("datasets/vision/generation.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".run/vision-dataset"),
    )
    parser.add_argument("--source-limit", type=int)
    parser.add_argument("--minimum-observations-per-class", type=int)
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()

    output = args.output.resolve()
    if args.clean:
        safe_clean_output(output)
    elif output.exists() and any(output.iterdir()):
        parser.error("output directory is not empty; pass --clean to replace it")

    config = load_generation_config(args.config)
    statistics = generate_dataset(
        config,
        output,
        source_limit=args.source_limit,
        minimum_observations_per_class=args.minimum_observations_per_class,
    )
    print(
        "Generated vision dataset: "
        f"{sum(statistics['sourceGroups'].values())} source groups, "
        f"{sum(statistics['imagesByChannel'].values())} images, "
        f"{statistics['negativeImages']} negative images"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Vision dataset generation failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

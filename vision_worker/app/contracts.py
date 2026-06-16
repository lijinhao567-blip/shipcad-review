from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class TileMetadata:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    xyxy: tuple[float, float, float, float]
    inference_path: str
    tile: TileMetadata | None

    def to_api(self) -> dict:
        return {
            "classId": self.class_id,
            "className": self.class_name,
            "confidence": self.confidence,
            "xyxy": list(self.xyxy),
            "inferencePath": self.inference_path,
            "tile": asdict(self.tile) if self.tile else None,
        }


@dataclass(frozen=True)
class ModelMetadata:
    model_id: str
    sha256: str
    class_names: tuple[str, ...]

    def to_api(self) -> dict:
        return {
            "modelId": self.model_id,
            "sha256": self.sha256,
            "classNames": list(self.class_names),
        }

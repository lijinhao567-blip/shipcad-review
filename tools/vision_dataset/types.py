from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Bounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float

    @property
    def area(self) -> float:
        return max(0.0, self.max_x - self.min_x) * max(
            0.0, self.max_y - self.min_y
        )


@dataclass(frozen=True)
class VisionTarget:
    target_id: str
    class_id: int
    class_name: str
    cad_bounds: Bounds
    source_ref: str


@dataclass(frozen=True)
class GeneratedSource:
    group_id: str
    scenario_id: str
    seed: int
    template: str
    dxf_path: str
    targets: tuple[VisionTarget, ...]

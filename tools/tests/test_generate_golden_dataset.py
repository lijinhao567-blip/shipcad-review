from cad_worker.app.parser import parse_dxf
from tools.datasets.generate_golden_dataset import CASES


def test_partial_reinforcement_case_has_one_matched_and_one_unmatched_penetration(tmp_path) -> None:
    cases = {case.case_id: case for case in CASES}
    case = cases["penetration_partial_reinforcement"]
    path = tmp_path / case.file_name
    case.builder(path)

    entities = parse_dxf(path)["entities"]
    penetrations = [
        entity
        for entity in entities
        if entity["entityType"] == "CIRCLE" and entity["layer"] == "PIPE-PENETRATION"
    ]
    reinforcements = [
        entity
        for entity in entities
        if entity["entityType"] == "CIRCLE" and entity["layer"] == "REINF-DOUBLER"
    ]

    assert len(penetrations) == 2
    assert len(reinforcements) == 1
    assert reinforcements[0]["geometry"]["center"] == penetrations[0]["geometry"]["center"]
    assert penetrations[1]["geometry"]["center"] == [95.0, 42.0]

from cad_worker.app.parser import parse_dxf
from tools.generate_complex_dxf_dataset import CASES


def test_complex_dataset_includes_bulkhead_penetration_plan_profile() -> None:
    profiles = {case.case_id: case for case in CASES}

    case = profiles["bulkhead_penetration_plan"]

    assert case.file_name == "bulkhead_penetration_plan.dxf"
    required_layers = set(case.parser_expectations["requiredLayers"])
    assert {"S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "SYM-SECTION"}.issubset(required_layers)
    assert case.parser_expectations["minEntityCount"] >= 100
    assert case.preview_expectations["dxfViewerParser"] == "required"


def test_complex_scenarios_have_no_unused_or_nonstandard_business_layers(tmp_path) -> None:
    allowed_prefixes = (
        "S-",
        "P-",
        "PIPE-",
        "REINF-",
        "SYM-",
        "E-",
        "H-",
        "M-",
        "A-",
        "DIM-",
        "TEXT-",
        "TITLE",
    )
    system_layers = {"0", "Defpoints"}

    for case in CASES:
        path = tmp_path / case.file_name
        case.builder(path)
        summary = parse_dxf(path)["summary"]

        assert set(summary["emptyLayers"]) <= system_layers, case.case_id
        invalid_layers = [
            layer
            for layer in summary["layers"]
            if layer not in system_layers and not layer.startswith(allowed_prefixes)
        ]
        assert invalid_layers == [], case.case_id

from tools.generate_complex_dxf_dataset import CASES


def test_complex_dataset_includes_bulkhead_penetration_plan_profile() -> None:
    profiles = {case.case_id: case for case in CASES}

    case = profiles["bulkhead_penetration_plan"]

    assert case.file_name == "bulkhead_penetration_plan.dxf"
    required_layers = set(case.parser_expectations["requiredLayers"])
    assert {"S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "SYM-SECTION"}.issubset(required_layers)
    assert case.parser_expectations["minEntityCount"] >= 100
    assert case.preview_expectations["dxfViewerParser"] == "required"

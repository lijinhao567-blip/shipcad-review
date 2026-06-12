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


def test_multi_defect_bulkhead_scenario_has_five_independent_defects(tmp_path) -> None:
    profiles = {case.case_id: case for case in CASES}
    case = profiles["bulkhead_multi_defect_review"]
    path = tmp_path / case.file_name
    case.builder(path)

    entities = parse_dxf(path)["entities"]
    inserts = [entity for entity in entities if entity["entityType"] == "INSERT"]
    attributes = [entity for entity in entities if entity["entityType"] == "ATTRIB"]

    placeholder_texts = [
        entity
        for entity in entities
        if entity["entityType"] in {"TEXT", "MTEXT"} and "TBD" in entity["text"]
    ]
    invalid_dimensions = [
        entity
        for entity in entities
        if entity["entityType"] == "DIMENSION" and not entity["layer"].startswith("DIM-")
    ]
    invalid_symbols = [
        entity
        for entity in inserts
        if entity["blockName"] == "SECTION_MARK" and not entity["layer"].startswith("SYM-")
    ]

    def populated_attribute_handles(block_name: str, accepted_tags: set[str]) -> set[str]:
        return {
            str(entity["geometry"].get("parentHandle") or "").upper()
            for entity in attributes
            if entity["blockName"] == block_name
            and str(entity["geometry"].get("tag") or "").upper() in accepted_tags
            and entity["text"].strip()
        }

    weld_handles = {
        entity["handle"].upper()
        for entity in inserts
        if entity["blockName"] == "WELD_SYMBOL"
    }
    coded_weld_handles = populated_attribute_handles("WELD_SYMBOL", {"WELD_CODE"})
    section_handles = {
        entity["handle"].upper()
        for entity in inserts
        if entity["blockName"] == "SECTION_MARK"
    }
    identified_section_handles = populated_attribute_handles(
        "SECTION_MARK",
        {"SEC_ID", "SECTION_ID", "SEC_NO", "SECTION_NO"},
    )

    assert len(placeholder_texts) == 1
    assert placeholder_texts[0]["layer"] == "TEXT-NOTE"
    assert len(invalid_dimensions) == 1
    assert invalid_dimensions[0]["layer"] == "S-BULKHEAD"
    assert len(invalid_symbols) == 1
    assert invalid_symbols[0]["layer"] == "S-BULKHEAD"
    assert len(weld_handles - coded_weld_handles) == 1
    assert len(coded_weld_handles) >= 1
    assert len(section_handles - identified_section_handles) == 1
    assert len(identified_section_handles) >= 1

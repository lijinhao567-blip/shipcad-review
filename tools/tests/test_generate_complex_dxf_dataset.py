from cad_worker.app.parser import parse_dxf
from tools.datasets.generate_complex_dxf_dataset import CASES, build_manifest, normalize_class_section


def test_complex_dataset_includes_bulkhead_penetration_plan_profile() -> None:
    profiles = {case.case_id: case for case in CASES}

    case = profiles["bulkhead_penetration_plan"]

    assert case.file_name == "bulkhead_penetration_plan.dxf"
    required_layers = set(case.parser_expectations["requiredLayers"])
    assert {"S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "SYM-SECTION"}.issubset(required_layers)
    assert case.parser_expectations["minEntityCount"] >= 100
    assert case.preview_expectations["dxfViewerParser"] == "required"


def test_normalize_class_section_orders_classes_by_name() -> None:
    content = "\n".join(
        [
            "0",
            "SECTION",
            "2",
            "CLASSES",
            "0",
            "CLASS",
            "1",
            "LAYOUT",
            "2",
            "AcDbLayout",
            "0",
            "CLASS",
            "1",
            "ACDBPLACEHOLDER",
            "2",
            "AcDbPlaceHolder",
            "0",
            "ENDSEC",
        ]
    )

    normalized = normalize_class_section(content)

    assert normalized.index("ACDBPLACEHOLDER") < normalized.index("LAYOUT")


def test_normalize_class_section_orders_padded_dxf_group_codes() -> None:
    content = "\n".join(
        [
            "  0",
            "SECTION",
            "  2",
            "CLASSES",
            "  0",
            "CLASS",
            "  1",
            "LAYOUT",
            "  2",
            "AcDbLayout",
            "  0",
            "CLASS",
            "  1",
            "ACDBPLACEHOLDER",
            "  2",
            "AcDbPlaceHolder",
            "  0",
            "ENDSEC",
        ]
    )

    normalized = normalize_class_section(content)

    assert normalized.index("ACDBPLACEHOLDER") < normalized.index("LAYOUT")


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


def test_complex_manifest_preserves_factory_owned_entries(monkeypatch, tmp_path) -> None:
    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    factory_file = cases_dir / "factory_bulkhead_revision_v1.dxf"
    factory_file.write_text("0\nEOF\n", encoding="utf-8")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        """
        {
          "datasetVersion": "0.2.0",
          "generatedBy": "tools/generate_complex_dxf_dataset.py",
          "samples": [
            {
              "id": "factory_bulkhead_revision_v1",
              "file": "cases/factory_bulkhead_revision_v1.dxf",
              "format": "dxf",
              "title": "Factory V1",
              "description": "Factory-owned deterministic sample.",
              "source": "Dataset factory",
              "license": "AGPL-3.0-only",
              "generatedBy": "tools/generate_dataset_factory.py",
              "sha256": "factory-owned",
              "parserExpectations": {},
              "previewExpectations": {}
            },
            {
              "id": "complex_ship_section",
              "file": "cases/complex_ship_section.dxf",
              "format": "dxf",
              "title": "Old Complex",
              "description": "Old complex entry.",
              "source": "Old complex generator",
              "license": "AGPL-3.0-only",
              "generatedBy": "tools/generate_complex_dxf_dataset.py",
              "sha256": "old-complex",
              "parserExpectations": {},
              "previewExpectations": {}
            }
          ]
        }
        """,
        encoding="utf-8",
    )
    monkeypatch.setattr("tools.datasets.generate_complex_dxf_dataset.MANIFEST_PATH", manifest_path)

    manifest = build_manifest()

    samples = {sample["id"]: sample for sample in manifest["samples"]}
    assert manifest["datasetVersion"] == "0.3.0"
    assert manifest["generatedBy"] == "multiple deterministic generators"
    assert manifest["samples"][-1]["id"] == "factory_bulkhead_revision_v1"
    assert samples["factory_bulkhead_revision_v1"]["generatedBy"] == "tools/generate_dataset_factory.py"
    assert samples["factory_bulkhead_revision_v1"]["sha256"] == "factory-owned"
    assert samples["complex_ship_section"]["generatedBy"] == "tools/generate_complex_dxf_dataset.py"

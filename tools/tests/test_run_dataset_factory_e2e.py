from tools.e2e.run_dataset_factory_e2e import validate_version_outcome


def test_accepts_expected_revision_rule() -> None:
    errors = validate_version_outcome(
        {
            "versionNo": "V2",
            "expectedRuleCodes": ["REVISION_RECORD_CHANGE_REQUIRED"],
            "expectedIssueCount": 1,
        },
        [
            {
                "id": "issue_revision",
                "ruleCode": "REVISION_RECORD_CHANGE_REQUIRED",
                "evidences": [{"evidenceType": "RULE_RESULT"}],
            }
        ],
    )

    assert errors == []


def test_rejects_unexpected_rule() -> None:
    errors = validate_version_outcome(
        {"versionNo": "V1", "expectedRuleCodes": [], "expectedIssueCount": 0},
        [{"id": "issue_revision", "ruleCode": "REVISION_RECORD_CHANGE_REQUIRED"}],
    )

    assert "V1: unexpected rule codes" in errors[0]

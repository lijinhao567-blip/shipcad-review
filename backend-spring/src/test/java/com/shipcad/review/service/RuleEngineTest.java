package com.shipcad.review.service;

import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.EvidenceLocation;
import com.shipcad.review.domain.EvidenceType;
import com.shipcad.review.domain.KnowledgeClause;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.domain.ReviewEvidence;
import com.shipcad.review.domain.ReviewIssue;
import com.shipcad.review.domain.ReviewRule;
import com.shipcad.review.domain.Severity;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class RuleEngineTest {
    @Test
    void detectsCommercialMvpRules() {
        DrawingVersion version = new DrawingVersion();
        version.id = "version_test";
        version.versionNo = "draft";

        ParsedEntity entity = new ParsedEntity();
        entity.id = "entity_test";
        entity.layerName = "bad-layer";
        entity.textValue = "TBD 待定开孔";

        WorkerSummary summary = new WorkerSummary(
                2,
                Map.of("LINE", 1, "TEXT", 1),
                Map.of("bad-layer", 2),
                List.of("bad-layer", "EMPTY-OLD"),
                List.of("EMPTY-OLD"),
                List.of("TBD 待定开孔"),
                List.of(),
                Map.of(),
                "ezdxf",
                "1.4.4"
        );

        List<ReviewRule> rules = List.of(
                rule("LAYER_NAME_STANDARD", Severity.MEDIUM),
                rule("EMPTY_LAYER_CHECK", Severity.LOW),
                rule("TITLE_BLOCK_REQUIRED", Severity.HIGH),
                rule("VERSION_FORMAT", Severity.MEDIUM),
                rule("TEXT_PLACEHOLDER", Severity.MEDIUM),
                rule("ENTITY_DENSITY", Severity.HIGH)
        );

        List<ReviewIssue> issues = new RuleEngine().run("task_test", version, summary, List.of(entity), rules);

        assertThat(issues).extracting(issue -> issue.ruleCode)
                .contains("LAYER_NAME_STANDARD", "EMPTY_LAYER_CHECK", "TITLE_BLOCK_REQUIRED", "VERSION_FORMAT", "TEXT_PLACEHOLDER", "ENTITY_DENSITY");
        assertThat(issues).filteredOn(issue -> "LAYER_NAME_STANDARD".equals(issue.ruleCode) && "entity_test".equals(issue.entityRef))
                .hasSize(1);
        assertThat(issues).filteredOn(issue -> "TEXT_PLACEHOLDER".equals(issue.ruleCode)).singleElement()
                .satisfies(issue -> assertThat(issue.entityRef).isEqualTo("entity_test"));
        assertThat(issues).allSatisfy(issue -> {
            assertThat(issue.evidences).isNotEmpty();
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void ignoresDxfSystemLayersForLayerRules() {
        DrawingVersion version = new DrawingVersion();
        version.id = "version_system_layers";
        version.versionNo = "V1";

        WorkerSummary summary = new WorkerSummary(
                3,
                Map.of("LINE", 3),
                Map.of("S-HULL", 3),
                List.of("0", "Defpoints", "S-HULL"),
                List.of("0", "Defpoints"),
                List.of(),
                List.of("TITLE_BLOCK"),
                Map.of(),
                "ezdxf",
                "1.4.4"
        );

        List<ReviewRule> rules = List.of(
                rule("LAYER_NAME_STANDARD", Severity.MEDIUM),
                rule("EMPTY_LAYER_CHECK", Severity.LOW)
        );

        List<ReviewIssue> issues = new RuleEngine().run("task_system_layers", version, summary, List.of(), rules);

        assertThat(issues).isEmpty();
    }

    @Test
    void detectsTitleAttributeAndDimensionLayerRules() {
        DrawingVersion version = version("version_title_attr", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "A22-001");
        ParsedEntity dimension = entity("entity_dimension", "DIMENSION", "S-HULL", "120.0", "", "{}");
        WorkerSummary summary = summary(
                6,
                Map.of("INSERT", 1, "ATTRIB", 1, "DIMENSION", 1, "LINE", 3),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_title_attr",
                version,
                summary,
                List.of(drawingNo, dimension),
                List.of(
                        rule("TITLE_ATTRIBUTE_REQUIRED", Severity.HIGH),
                        rule("DIMENSION_LAYER_STANDARD", Severity.MEDIUM)
                )
        );

        assertThat(issues).extracting(issue -> issue.ruleCode)
                .containsExactlyInAnyOrder("TITLE_ATTRIBUTE_REQUIRED", "DIMENSION_LAYER_STANDARD");
        assertThat(issues).filteredOn(issue -> "DIMENSION_LAYER_STANDARD".equals(issue.ruleCode)).singleElement()
                .satisfies(issue -> {
                    assertThat(issue.layerName).isEqualTo("S-HULL");
                    assertThat(issue.entityRef).isEqualTo("entity_dimension");
                    assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                            .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
                });
    }

    @Test
    void detectsTitleRevisionMismatch() {
        DrawingVersion version = version("version_revision", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "A22-001");
        ParsedEntity revision = attribute("entity_revision", "REVISION", "V2");
        WorkerSummary summary = summary(
                6,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_revision",
                version,
                summary,
                List.of(drawingNo, revision),
                List.of(rule("VERSION_TITLE_CONSISTENCY", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("VERSION_TITLE_CONSISTENCY");
            assertThat(issue.entityRef).isEqualTo("entity_revision");
            assertThat(issue.layerName).isEqualTo("TITLE");
        });
    }

    @Test
    void flagsInvalidTitleDrawingNumberFormat() {
        DrawingVersion version = version("version_drawing_no", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "TEMP001");
        ParsedEntity revision = attribute("entity_revision", "REVISION", "V1");
        WorkerSummary summary = summary(
                6,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_drawing_no",
                version,
                summary,
                List.of(drawingNo, revision),
                List.of(rule("TITLE_DRAWING_NO_FORMAT", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("TITLE_DRAWING_NO_FORMAT");
            assertThat(issue.entityRef).isEqualTo("entity_drawing_no");
            assertThat(issue.layerName).isEqualTo("TITLE");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void requiresDimensionsForStructuredDrawing() {
        DrawingVersion version = version("version_missing_dimension", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "A22-001");
        ParsedEntity revision = attribute("entity_revision", "REVISION", "V1");
        WorkerSummary summary = summary(
                5,
                Map.of("INSERT", 1, "ATTRIB", 2, "LINE", 2),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_missing_dimension",
                version,
                summary,
                List.of(drawingNo, revision),
                List.of(rule("DIMENSION_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("DIMENSION_REQUIRED");
            assertThat(issue.entityRef).isEmpty();
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_SUMMARY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void attachesKnowledgeClauseEvidenceWhenRuleIsBound() {
        DrawingVersion version = version("version_missing_dimension_basis", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "A22-001");
        ParsedEntity revision = attribute("entity_revision", "REVISION", "V1");
        WorkerSummary summary = summary(
                5,
                Map.of("INSERT", 1, "ATTRIB", 2, "LINE", 2),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );
        ReviewRule rule = rule("DIMENSION_REQUIRED", Severity.MEDIUM);
        rule.knowledgeClauseCode = "BASIS_DIMENSION_EVIDENCE";
        KnowledgeClause clause = clause("BASIS_DIMENSION_EVIDENCE", "尺寸标注审查依据");

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_missing_dimension_basis",
                version,
                summary,
                List.of(drawingNo, revision),
                List.of(rule),
                List.of(clause)
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("DIMENSION_REQUIRED");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.KNOWLEDGE_CLAUSE);
            assertThat(issue.evidences).filteredOn(evidence -> evidence.evidenceType == EvidenceType.KNOWLEDGE_CLAUSE)
                    .singleElement()
                    .satisfies(evidence -> {
                        assertThat(evidence.sourceId).isEqualTo("BASIS_DIMENSION_EVIDENCE");
                        assertThat(evidence.summary).contains("尺寸标注审查依据");
                    });
        });
    }

    @Test
    void acceptsCompleteTitleAndDimensionEvidence() {
        DrawingVersion version = version("version_clean", "V1");
        ParsedEntity drawingNo = attribute("entity_drawing_no", "DRAWING_NO", "A22-001");
        ParsedEntity revision = attribute("entity_revision", "REVISION", "V1");
        ParsedEntity dimension = entity("entity_dimension", "DIMENSION", "DIM-MAIN", "120.0", "", "{}");
        WorkerSummary summary = summary(
                6,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_clean",
                version,
                summary,
                List.of(drawingNo, revision, dimension),
                List.of(
                        rule("TITLE_ATTRIBUTE_REQUIRED", Severity.HIGH),
                        rule("VERSION_TITLE_CONSISTENCY", Severity.MEDIUM),
                        rule("DIMENSION_REQUIRED", Severity.MEDIUM),
                        rule("DIMENSION_LAYER_STANDARD", Severity.MEDIUM)
                )
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void flagsTextEntitiesOutsideAnnotationLayers() {
        DrawingVersion version = version("version_text_layer", "V1");
        ParsedEntity misplacedText = entity("entity_text_note", "TEXT", "S-HULL", "CHECK BRACKET", "", "{}");
        WorkerSummary summary = summary(
                6,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "TEXT", 1, "LINE", 1),
                List.of("TITLE", "S-HULL", "TEXT-NOTE", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_text_layer",
                version,
                summary,
                List.of(attribute("entity_drawing_no", "DRAWING_NO", "A22-001"), attribute("entity_revision", "REVISION", "V1"), misplacedText),
                List.of(rule("TEXT_LAYER_STANDARD", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("TEXT_LAYER_STANDARD");
            assertThat(issue.layerName).isEqualTo("S-HULL");
            assertThat(issue.entityRef).isEqualTo("entity_text_note");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void flagsSymbolBlocksOutsideSymbolLayers() {
        DrawingVersion version = version("version_symbol_layer", "V1");
        ParsedEntity weldSymbol = entity("entity_weld_symbol", "INSERT", "S-HULL", "", "WELD_SYMBOL", "{}");
        WorkerSummary summary = summary(
                7,
                Map.of("INSERT", 2, "ATTRIB", 2, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-WELD", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "WELD_SYMBOL")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_symbol_layer",
                version,
                summary,
                List.of(attribute("entity_drawing_no", "DRAWING_NO", "A22-001"), attribute("entity_revision", "REVISION", "V1"), weldSymbol),
                List.of(rule("SYMBOL_LAYER_STANDARD", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("SYMBOL_LAYER_STANDARD");
            assertThat(issue.layerName).isEqualTo("S-HULL");
            assertThat(issue.entityRef).isEqualTo("entity_weld_symbol");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void flagsWeldSymbolsWhenNoWeldCodeEvidenceExists() {
        DrawingVersion version = version("version_weld_code", "V1");
        ParsedEntity weldSymbol = entity("entity_weld_symbol", "INSERT", "SYM-WELD", "", "WELD_SYMBOL", "{}");
        WorkerSummary summary = summary(
                7,
                Map.of("INSERT", 2, "ATTRIB", 2, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-WELD", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "WELD_SYMBOL")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_weld_code",
                version,
                summary,
                List.of(attribute("entity_drawing_no", "DRAWING_NO", "A22-001"), attribute("entity_revision", "REVISION", "V1"), weldSymbol),
                List.of(rule("WELD_SYMBOL_CODE_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("WELD_SYMBOL_CODE_REQUIRED");
            assertThat(issue.layerName).isEqualTo("SYM-WELD");
            assertThat(issue.entityRef).isEqualTo("entity_weld_symbol");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void acceptsWeldSymbolsWhenWeldCodeEvidenceExists() {
        DrawingVersion version = version("version_weld_code_clean", "V1");
        ParsedEntity weldSymbol = entity("entity_weld_symbol", "INSERT", "SYM-WELD", "", "WELD_SYMBOL", "{}");
        ParsedEntity weldCode = entity(
                "entity_weld_code",
                "ATTRIB",
                "SYM-WELD",
                "FW-6",
                "WELD_SYMBOL",
                "{\"geometry\":{\"tag\":\"WELD_CODE\"}}"
        );
        WorkerSummary summary = summary(
                8,
                Map.of("INSERT", 2, "ATTRIB", 3, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-WELD", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "WELD_SYMBOL")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_weld_code_clean",
                version,
                summary,
                List.of(
                        attribute("entity_drawing_no", "DRAWING_NO", "A22-001"),
                        attribute("entity_revision", "REVISION", "V1"),
                        weldSymbol,
                        weldCode
                ),
                List.of(rule("WELD_SYMBOL_CODE_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void flagsOnlyWeldSymbolWithoutMatchingCodeAttribute() {
        DrawingVersion version = version("version_weld_code_mixed", "V1");
        ParsedEntity codedSymbol = entity("entity_weld_coded", "INSERT", "SYM-WELD", "", "WELD_SYMBOL", "{}");
        codedSymbol.cadHandle = "A1";
        ParsedEntity missingSymbol = entity("entity_weld_missing", "INSERT", "SYM-WELD", "", "WELD_SYMBOL", "{}");
        missingSymbol.cadHandle = "A2";
        ParsedEntity weldCode = entity(
                "entity_weld_code",
                "ATTRIB",
                "SYM-WELD",
                "FW-6",
                "WELD_SYMBOL",
                "{\"geometry\":{\"tag\":\"WELD_CODE\",\"parentHandle\":\"A1\"}}"
        );
        WorkerSummary summary = summary(
                9,
                Map.of("INSERT", 3, "ATTRIB", 3, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-WELD", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "WELD_SYMBOL")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_weld_code_mixed",
                version,
                summary,
                List.of(
                        attribute("entity_drawing_no", "DRAWING_NO", "A22-001"),
                        attribute("entity_revision", "REVISION", "V1"),
                        codedSymbol,
                        missingSymbol,
                        weldCode
                ),
                List.of(rule("WELD_SYMBOL_CODE_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("WELD_SYMBOL_CODE_REQUIRED");
            assertThat(issue.entityRef).isEqualTo("entity_weld_missing");
            assertThat(issue.layerName).isEqualTo("SYM-WELD");
        });
    }

    @Test
    void flagsOnlySectionMarkWithoutMatchingIdentifier() {
        DrawingVersion version = version("version_section_mark_mixed", "V1");
        ParsedEntity codedSection = entity("entity_section_coded", "INSERT", "SYM-SECTION", "", "SECTION_MARK", "{}");
        codedSection.cadHandle = "B1";
        ParsedEntity missingSection = entity("entity_section_missing", "INSERT", "SYM-SECTION", "", "SECTION_MARK", "{}");
        missingSection.cadHandle = "B2";
        ParsedEntity sectionId = entity(
                "entity_section_id",
                "ATTRIB",
                "SYM-SECTION",
                "A-A",
                "SECTION_MARK",
                "{\"geometry\":{\"tag\":\"SEC_ID\",\"parentHandle\":\"B1\"}}"
        );
        WorkerSummary summary = summary(
                9,
                Map.of("INSERT", 3, "ATTRIB", 3, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-SECTION", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "SECTION_MARK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_section_mark_mixed",
                version,
                summary,
                List.of(
                        attribute("entity_drawing_no", "DRAWING_NO", "A22-001"),
                        attribute("entity_revision", "REVISION", "V1"),
                        codedSection,
                        missingSection,
                        sectionId
                ),
                List.of(rule("SECTION_MARK_ID_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("SECTION_MARK_ID_REQUIRED");
            assertThat(issue.entityRef).isEqualTo("entity_section_missing");
            assertThat(issue.layerName).isEqualTo("SYM-SECTION");
        });
    }

    @Test
    void acceptsSectionMarkIdentifierAlias() {
        DrawingVersion version = version("version_section_mark_alias", "V1");
        ParsedEntity section = entity("entity_section", "INSERT", "SYM-SECTION", "", "SECTION_MARK", "{}");
        section.cadHandle = "B1";
        ParsedEntity sectionNo = entity(
                "entity_section_no",
                "ATTRIB",
                "SYM-SECTION",
                "B-B",
                "SECTION_MARK",
                "{\"geometry\":{\"tag\":\"Section-No\",\"parentHandle\":\"B1\"}}"
        );
        WorkerSummary summary = summary(
                8,
                Map.of("INSERT", 2, "ATTRIB", 3, "DIMENSION", 1, "LINE", 2),
                List.of("TITLE", "S-HULL", "SYM-SECTION", "DIM-MAIN"),
                List.of("TITLE_BLOCK", "SECTION_MARK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_section_mark_alias",
                version,
                summary,
                List.of(
                        attribute("entity_drawing_no", "DRAWING_NO", "A22-001"),
                        attribute("entity_revision", "REVISION", "V1"),
                        section,
                        sectionNo
                ),
                List.of(rule("SECTION_MARK_ID_REQUIRED", Severity.MEDIUM))
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void detectsPipePenetrationsWithoutReinforcementEvidence() {
        DrawingVersion version = version("version_penetration", "V1");
        ParsedEntity penetration = entity("entity_penetration", "CIRCLE", "PIPE-PENETRATION", "", "", "{}");
        WorkerSummary summary = summary(
                8,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "CIRCLE", 1, "LINE", 3),
                List.of("TITLE", "S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration",
                version,
                summary,
                List.of(attribute("entity_drawing_no", "DRAWING_NO", "A22-001"), attribute("entity_revision", "REVISION", "V1"), penetration),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("PENETRATION_REINFORCEMENT_REQUIRED");
            assertThat(issue.layerName).isEqualTo("PIPE-PENETRATION");
            assertThat(issue.entityRef).isEqualTo("entity_penetration");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.CAD_ENTITY, EvidenceType.RULE_RESULT);
        });
    }

    @Test
    void acceptsPipePenetrationsWithReinforcementAndDomainLayers() {
        DrawingVersion version = version("version_penetration_clean", "V1");
        ParsedEntity penetration = entity("entity_penetration", "CIRCLE", "PIPE-PENETRATION", "", "", "{}");
        ParsedEntity reinforcement = entity("entity_reinf", "CIRCLE", "REINF-DOUBLER", "", "", "{}");
        WorkerSummary summary = summary(
                9,
                Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "CIRCLE", 2, "LINE", 3),
                List.of("TITLE", "S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "REINF-DOUBLER", "SYM-SECTION", "DIM-MAIN"),
                List.of("TITLE_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_clean",
                version,
                summary,
                List.of(attribute("entity_drawing_no", "DRAWING_NO", "A22-001"), attribute("entity_revision", "REVISION", "V1"), penetration, reinforcement),
                List.of(
                        rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH),
                        rule("LAYER_NAME_STANDARD", Severity.MEDIUM)
                )
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void reportsOnlyThePenetrationWithoutSpatiallyMatchedReinforcement() {
        DrawingVersion version = version("version_penetration_mixed", "V1");
        ParsedEntity matched = circle("entity_penetration_matched", "PIPE-PENETRATION", 20, 20, 5);
        ParsedEntity unmatched = circle("entity_penetration_unmatched", "PIPE-PENETRATION", 80, 20, 5);
        ParsedEntity reinforcement = circle("entity_reinf_matched", "REINF-DOUBLER", 20, 20, 9);

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_mixed",
                version,
                summary(
                        10,
                        Map.of("INSERT", 1, "ATTRIB", 2, "DIMENSION", 1, "CIRCLE", 3, "LINE", 3),
                        List.of("TITLE", "S-BULKHEAD", "PIPE-PENETRATION", "PIPE-CL", "REINF-DOUBLER", "DIM-MAIN"),
                        List.of("TITLE_BLOCK")
                ),
                List.of(
                        attribute("entity_drawing_no", "DRAWING_NO", "A22-001"),
                        attribute("entity_revision", "REVISION", "V1"),
                        matched,
                        unmatched,
                        reinforcement
                ),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("PENETRATION_REINFORCEMENT_REQUIRED");
            assertThat(issue.entityRef).isEqualTo("entity_penetration_unmatched");
            assertThat(issue.layerName).isEqualTo("PIPE-PENETRATION");
        });
    }

    @Test
    void rejectsDistantReinforcementGeometry() {
        DrawingVersion version = version("version_penetration_distant", "V1");
        ParsedEntity penetration = circle("entity_penetration", "PIPE-PENETRATION", 20, 20, 5);
        ParsedEntity distantReinforcement = circle("entity_reinf_distant", "REINF-DOUBLER", 80, 20, 9);

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_distant",
                version,
                summary(8, Map.of("CIRCLE", 2), List.of("PIPE-PENETRATION", "REINF-DOUBLER"), List.of()),
                List.of(penetration, distantReinforcement),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).singleElement().satisfies(issue ->
                assertThat(issue.entityRef).isEqualTo("entity_penetration"));
    }

    @Test
    void acceptsConcentricLargerReinforcementCircle() {
        DrawingVersion version = version("version_penetration_concentric", "V1");
        ParsedEntity penetration = circle("entity_penetration", "PIPE-PENETRATION", 20, 20, 5);
        ParsedEntity reinforcement = circle("entity_reinf", "REINF-DOUBLER", 20.2, 20.1, 9);

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_concentric",
                version,
                summary(8, Map.of("CIRCLE", 2), List.of("PIPE-PENETRATION", "REINF-DOUBLER"), List.of()),
                List.of(penetration, reinforcement),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void acceptsReinforcementBoundsThatEncloseThePenetration() {
        DrawingVersion version = version("version_penetration_plate", "V1");
        ParsedEntity penetration = circle("entity_penetration", "PIPE-PENETRATION", 20, 20, 5);
        ParsedEntity reinforcement = entity(
                "entity_reinf_plate",
                "LWPOLYLINE",
                "REINF-DOUBLER",
                "",
                "",
                "{\"geometry\":{\"kind\":\"polyline\",\"bounds\":{\"minX\":10,\"minY\":10,\"maxX\":30,\"maxY\":30}}}"
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_plate",
                version,
                summary(8, Map.of("CIRCLE", 1, "LWPOLYLINE", 1), List.of("PIPE-PENETRATION", "REINF-DOUBLER"), List.of()),
                List.of(penetration, reinforcement),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void doesNotClaimMissingReinforcementWhenCandidateGeometryIsUnavailable() {
        DrawingVersion version = version("version_penetration_unknown_reinf", "V1");
        ParsedEntity penetration = circle("entity_penetration", "PIPE-PENETRATION", 20, 20, 5);
        ParsedEntity unknownReinforcement = entity("entity_reinf_unknown", "CIRCLE", "REINF-DOUBLER", "", "", "{}");

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_penetration_unknown_reinf",
                version,
                summary(8, Map.of("CIRCLE", 2), List.of("PIPE-PENETRATION", "REINF-DOUBLER"), List.of()),
                List.of(penetration, unknownReinforcement),
                List.of(rule("PENETRATION_REINFORCEMENT_REQUIRED", Severity.HIGH))
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void consumesOcrPlaceholderEvidence() {
        DrawingVersion version = version("version_ocr_placeholder", "V1");
        ReviewRule rule = rule("OCR_PLACEHOLDER_TEXT", Severity.MEDIUM);
        rule.knowledgeClauseCode = "BASIS_OCR_TEXT_EVIDENCE";
        ReviewEvidence ocr = evidence(
                "evidence_ocr_tbd",
                EvidenceType.OCR_TEXT,
                "ocr:text#0",
                "ocr_worker.tesseract",
                "{\"text\":\"TBD bracket detail\",\"confidence\":0.91,\"xyxy\":[10,20,80,34],\"engine\":\"tesseract\"}"
        );
        ocr.location = EvidenceLocations.rasterBox(
                ocr.sourceId,
                List.of(10.0, 20.0, 80.0, 34.0),
                800,
                600,
                "rendered-version-image",
                Map.of("minX", 0.0, "minY", 0.0, "maxX", 160.0, "maxY", 120.0)
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_ocr_placeholder",
                version,
                summary(5, Map.of("LINE", 5), List.of("S-HULL"), List.of("TITLE_BLOCK")),
                List.of(),
                List.of(rule),
                List.of(clause("BASIS_OCR_TEXT_EVIDENCE", "OCR文字证据审查依据")),
                List.of(ocr)
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("OCR_PLACEHOLDER_TEXT");
            assertThat(issue.description).contains("TBD bracket detail");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.RULE_RESULT, EvidenceType.OCR_TEXT, EvidenceType.KNOWLEDGE_CLAUSE);
            assertThat(issue.evidences).filteredOn(evidence -> evidence.evidenceType == EvidenceType.OCR_TEXT)
                    .singleElement()
                    .satisfies(evidence -> {
                        assertThat(evidence.sourceId).isEqualTo("ocr:text#0");
                        assertThat(evidence.payloadJson).contains("\"sourceEvidenceId\":\"evidence_ocr_tbd\"");
                        assertThat(evidence.payloadJson).contains("\"text\":\"TBD bracket detail\"");
                        assertThat(evidence.location).isEqualTo(ocr.location);
                        assertThat(evidence.location.transform().targetSpace()).isEqualTo(EvidenceLocation.SPACE_CAD_MODEL);
                        EvidenceLocation.Bounds mapped = EvidenceLocations.mapRasterBoundsToCad(evidence.location);
                        assertThat(mapped.minX()).isEqualTo(2.0);
                        assertThat(mapped.minY()).isEqualTo(113.2);
                        assertThat(mapped.maxX()).isEqualTo(16.0);
                        assertThat(mapped.maxY()).isEqualTo(116.0);
                    });
        });
    }

    @Test
    void crossChecksYoloTitleBlockAgainstCadParsing() {
        DrawingVersion version = version("version_yolo_title", "V1");
        ReviewEvidence titleBlock = evidence(
                "evidence_yolo_title",
                EvidenceType.YOLO_SYMBOL,
                "symbol:title_block#0",
                "vision_worker.yolov8",
                "{\"className\":\"title_block\",\"confidence\":0.88,\"xyxy\":[100,200,600,380],\"engine\":\"ultralytics-yolov8\"}"
        );
        titleBlock.location = EvidenceLocations.rasterBox(
                titleBlock.sourceId,
                List.of(100.0, 200.0, 600.0, 380.0),
                1000,
                500,
                "rendered-version-image",
                Map.of("minX", 0.0, "minY", 0.0, "maxX", 200.0, "maxY", 100.0)
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_yolo_title",
                version,
                summary(5, Map.of("LINE", 5), List.of("S-HULL"), List.of()),
                List.of(),
                List.of(
                        rule("TITLE_BLOCK_REQUIRED", Severity.HIGH),
                        rule("YOLO_TITLE_BLOCK_CAD_MISSING", Severity.MEDIUM)
                ),
                List.of(),
                List.of(titleBlock)
        );

        assertThat(issues).extracting(issue -> issue.ruleCode)
                .containsExactly("YOLO_TITLE_BLOCK_CAD_MISSING");
        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.description).contains("title_block");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.RULE_RESULT, EvidenceType.YOLO_SYMBOL);
            assertThat(issue.evidences).filteredOn(evidence -> evidence.evidenceType == EvidenceType.YOLO_SYMBOL)
                    .singleElement()
                    .satisfies(evidence -> {
                        assertThat(evidence.payloadJson).contains("\"sourceEvidenceId\":\"evidence_yolo_title\"");
                        assertThat(evidence.location).isEqualTo(titleBlock.location);
                        assertThat(EvidenceLocations.mapRasterBoundsToCad(evidence.location))
                                .isEqualTo(new EvidenceLocation.Bounds(20.0, 24.0, 120.0, 60.0));
                    });
        });
    }

    @Test
    void revisionRecordRuleDoesNotRunWithoutPreviousContext() {
        DrawingVersion currentVersion = version("version_v2", "V2");
        WorkerSummary currentSummary = summary(
                5,
                Map.of("LINE", 2, "CIRCLE", 2, "ATTRIB", 1),
                List.of("S-BULKHEAD", "PIPE-PENETRATION", "SYM-REVISION"),
                List.of("REVISION_BLOCK")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_v2",
                currentVersion,
                currentSummary,
                List.of(circle("new_opening", "PIPE-PENETRATION", 260, 95, 8)),
                List.of(rule("REVISION_RECORD_CHANGE_REQUIRED", Severity.MEDIUM)),
                List.of(),
                List.of(),
                null
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void detectsMaterialChangeWithoutMatchingRevisionRecord() {
        DrawingVersion previousVersion = version("version_v1", "V1");
        DrawingVersion currentVersion = version("version_v2", "V2");
        WorkerSummary previousSummary = summary(
                3,
                Map.of("LINE", 2, "ATTRIB", 1),
                List.of("S-BULKHEAD", "TITLE"),
                List.of("TITLE_BLOCK")
        );
        WorkerSummary currentSummary = summary(
                5,
                Map.of("LINE", 2, "CIRCLE", 2, "ATTRIB", 1),
                List.of("S-BULKHEAD", "PIPE-PENETRATION", "TITLE", "SYM-REVISION"),
                List.of("TITLE_BLOCK", "REVISION_BLOCK")
        );
        PreviousVersionReviewContext previous = new PreviousVersionReviewContext(
                previousVersion,
                previousSummary,
                List.of(entity(
                        "old_line",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ))
        );
        ParsedEntity revisionBlock = blockReference("revision_block", "REVISION_BLOCK", "SYM-REVISION", "A1");
        List<ParsedEntity> currentEntities = List.of(
                entity(
                        "old_line_new",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ),
                circle("new_opening", "PIPE-PENETRATION", 260, 95, 8),
                revisionBlock,
                ownedAttribute("revision_v1", "REVISION_BLOCK", "REVISION", "V1", "A1")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_v2",
                currentVersion,
                currentSummary,
                currentEntities,
                List.of(rule("REVISION_RECORD_CHANGE_REQUIRED", Severity.MEDIUM)),
                List.of(),
                List.of(),
                previous
        );

        assertThat(issues).singleElement().satisfies(issue -> {
            assertThat(issue.ruleCode).isEqualTo("REVISION_RECORD_CHANGE_REQUIRED");
            assertThat(issue.description).contains("V1", "V2");
            assertThat(issue.evidences).extracting(evidence -> evidence.evidenceType)
                    .contains(EvidenceType.RULE_RESULT, EvidenceType.CAD_SUMMARY);
        });
    }

    @Test
    void ignoresTitleAndRevisionOnlyChangesForRevisionRecordRule() {
        DrawingVersion previousVersion = version("version_v1", "V1");
        DrawingVersion currentVersion = version("version_v2", "V2");
        PreviousVersionReviewContext previous = new PreviousVersionReviewContext(
                previousVersion,
                summary(2, Map.of("LINE", 1, "ATTRIB", 1), List.of("S-BULKHEAD", "TITLE"), List.of("TITLE_BLOCK")),
                List.of(entity(
                        "old_line",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ))
        );
        List<ParsedEntity> currentEntities = List.of(
                entity(
                        "old_line_new",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ),
                blockReference("revision_block", "REVISION_BLOCK", "SYM-REVISION", "A1"),
                ownedAttribute("revision_v1", "REVISION_BLOCK", "REVISION", "V1", "A1")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_v2",
                currentVersion,
                summary(3, Map.of("LINE", 1, "INSERT", 1, "ATTRIB", 1), List.of("S-BULKHEAD", "SYM-REVISION"), List.of("REVISION_BLOCK")),
                currentEntities,
                List.of(rule("REVISION_RECORD_CHANGE_REQUIRED", Severity.MEDIUM)),
                List.of(),
                List.of(),
                previous
        );

        assertThat(issues).isEmpty();
    }

    @Test
    void matchingCurrentRevisionRecordSuppressesMaterialChangeIssue() {
        DrawingVersion previousVersion = version("version_v1", "V1");
        DrawingVersion currentVersion = version("version_v2", "V2");
        PreviousVersionReviewContext previous = new PreviousVersionReviewContext(
                previousVersion,
                summary(1, Map.of("LINE", 1), List.of("S-BULKHEAD"), List.of()),
                List.of(entity(
                        "old_line",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ))
        );
        List<ParsedEntity> currentEntities = List.of(
                entity(
                        "old_line_new",
                        "LINE",
                        "S-BULKHEAD",
                        "",
                        "",
                        "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}"
                ),
                circle("new_opening", "PIPE-PENETRATION", 260, 95, 8),
                blockReference("revision_block", "REVISION_BLOCK", "SYM-REVISION", "A1"),
                ownedAttribute("revision_v2", "REVISION_BLOCK", "REVISION", "V2", "A1")
        );

        List<ReviewIssue> issues = new RuleEngine().run(
                "task_v2",
                currentVersion,
                summary(4, Map.of("LINE", 1, "CIRCLE", 1, "INSERT", 1, "ATTRIB", 1), List.of("S-BULKHEAD", "PIPE-PENETRATION", "SYM-REVISION"), List.of("REVISION_BLOCK")),
                currentEntities,
                List.of(rule("REVISION_RECORD_CHANGE_REQUIRED", Severity.MEDIUM)),
                List.of(),
                List.of(),
                previous
        );

        assertThat(issues).isEmpty();
    }

    private DrawingVersion version(String id, String versionNo) {
        DrawingVersion version = new DrawingVersion();
        version.id = id;
        version.versionNo = versionNo;
        return version;
    }

    private ParsedEntity attribute(String id, String tag, String value) {
        return entity(id, "ATTRIB", "TITLE", value, "TITLE_BLOCK", "{\"geometry\":{\"tag\":\"" + tag + "\"}}");
    }

    private ParsedEntity entity(String id, String type, String layer, String text, String block, String rawJson) {
        ParsedEntity entity = new ParsedEntity();
        entity.id = id;
        entity.entityType = type;
        entity.layerName = layer;
        entity.textValue = text;
        entity.blockName = block;
        entity.rawJson = rawJson;
        return entity;
    }

    private ParsedEntity circle(String id, String layer, double x, double y, double radius) {
        ParsedEntity entity = entity(
                id,
                "CIRCLE",
                layer,
                "",
                "",
                "{\"geometry\":{\"kind\":\"circle\",\"center\":[" + x + "," + y + "],\"radius\":" + radius
                        + ",\"bounds\":{\"minX\":" + (x - radius) + ",\"minY\":" + (y - radius)
                        + ",\"maxX\":" + (x + radius) + ",\"maxY\":" + (y + radius) + "}}}"
        );
        entity.x = x;
        entity.y = y;
        return entity;
    }

    private ParsedEntity blockReference(String id, String block, String layer, String handle) {
        ParsedEntity entity = entity(id, "INSERT", layer, "", block, "{\"geometry\":{\"insert\":[0,0]}}");
        entity.cadHandle = handle;
        return entity;
    }

    private ParsedEntity ownedAttribute(
            String id,
            String block,
            String tag,
            String text,
            String parentHandle
    ) {
        return entity(
                id,
                "ATTRIB",
                block.contains("REVISION") ? "SYM-REVISION" : "TITLE",
                text,
                block,
                "{\"geometry\":{\"tag\":\"" + tag + "\",\"parentHandle\":\"" + parentHandle + "\"}}"
        );
    }

    private WorkerSummary summary(int entityCount, Map<String, Integer> typeCounts, List<String> layers, List<String> blocks) {
        return new WorkerSummary(
                entityCount,
                typeCounts,
                Map.of(),
                layers,
                List.of(),
                List.of(),
                blocks,
                Map.of(),
                "ezdxf",
                "1.4.4"
        );
    }

    private ReviewRule rule(String code, Severity severity) {
        ReviewRule rule = new ReviewRule();
        rule.id = "rule_" + code;
        rule.code = code;
        rule.name = code;
        rule.description = code;
        rule.severity = severity;
        rule.enabled = true;
        return rule;
    }

    private ReviewEvidence evidence(String id, EvidenceType type, String sourceId, String sourceLabel, String payloadJson) {
        ReviewEvidence evidence = new ReviewEvidence();
        evidence.id = id;
        evidence.issueId = null;
        evidence.taskId = null;
        evidence.versionId = "version_test";
        evidence.ruleCode = type == EvidenceType.OCR_TEXT ? "OCR_RECOGNITION" : "VISION_DETECTION";
        evidence.evidenceType = type;
        evidence.sourceId = sourceId;
        evidence.sourceLabel = sourceLabel;
        evidence.summary = sourceLabel + " evidence";
        evidence.payloadJson = payloadJson;
        evidence.confidence = 0.9;
        evidence.createdAt = Ids.now();
        return evidence;
    }

    private KnowledgeClause clause(String code, String title) {
        KnowledgeClause clause = new KnowledgeClause();
        clause.id = "clause_" + code;
        clause.code = code;
        clause.title = title;
        clause.content = "结构图纸应保留关键尺寸标注，且尺寸实体应放置在约定的尺寸图层。";
        clause.source = "TEST_BASIS";
        clause.tags = "dimension,review";
        clause.remediationHint = "补充关键结构尺寸。";
        return clause;
    }
}

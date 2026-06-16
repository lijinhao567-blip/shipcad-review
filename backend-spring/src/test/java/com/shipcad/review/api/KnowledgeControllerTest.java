package com.shipcad.review.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.shipcad.review.domain.AppUser;
import com.shipcad.review.domain.EvidenceType;
import com.shipcad.review.domain.KnowledgeClause;
import com.shipcad.review.domain.ReviewEvidence;
import com.shipcad.review.domain.ReviewIssue;
import com.shipcad.review.domain.ReviewRule;
import com.shipcad.review.domain.Severity;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphResponse;
import com.shipcad.review.repo.KnowledgeClauseRepository;
import com.shipcad.review.repo.ReviewEvidenceRepository;
import com.shipcad.review.repo.ReviewRuleRepository;
import com.shipcad.review.service.AuthService;
import com.shipcad.review.service.ProjectAccessService;
import java.util.List;
import org.junit.jupiter.api.Test;

class KnowledgeControllerTest {
    @Test
    void graphReturnsRuleClauseIssueAndEvidenceRelationships() {
        AuthService auth = mock(AuthService.class);
        KnowledgeClauseRepository clauses = mock(KnowledgeClauseRepository.class);
        ReviewRuleRepository rules = mock(ReviewRuleRepository.class);
        ProjectAccessService projectAccess = mock(ProjectAccessService.class);
        ReviewEvidenceRepository evidences = mock(ReviewEvidenceRepository.class);
        KnowledgeController controller = new KnowledgeController(auth, clauses, rules, projectAccess, evidences);
        AppUser actor = new AppUser();

        KnowledgeClause clause = clause("BASIS_OCR_TEXT_EVIDENCE", "OCR文字证据依据");
        ReviewRule rule = rule("OCR_PLACEHOLDER_TEXT", "OCR占位文本检查", clause.code);
        ReviewRule missingClauseRule = rule("UNBOUND_RULE", "未绑定依据规则", "");
        ReviewIssue issue = issue("issue_1", "OCR_PLACEHOLDER_TEXT");
        ReviewEvidence ocrEvidence = evidence("evidence_ocr", issue, EvidenceType.OCR_TEXT);
        ReviewEvidence clauseEvidence = evidence("evidence_clause", issue, EvidenceType.KNOWLEDGE_CLAUSE);

        when(auth.requireUser("Bearer token")).thenReturn(actor);
        when(clauses.findAll()).thenReturn(List.of(clause));
        when(rules.findAll()).thenReturn(List.of(rule, missingClauseRule));
        when(projectAccess.listIssues(actor, null, null)).thenReturn(List.of(issue));
        when(evidences.findByIssueIdIn(List.of("issue_1"))).thenReturn(List.of(ocrEvidence, clauseEvidence));

        KnowledgeGraphResponse graph = controller.graph("Bearer token");

        assertThat(graph.ruleCount()).isEqualTo(2);
        assertThat(graph.clauseCount()).isEqualTo(1);
        assertThat(graph.issueCount()).isEqualTo(1);
        assertThat(graph.evidenceCount()).isEqualTo(2);
        assertThat(graph.ruleCoveragePercent()).isEqualTo(50);
        assertThat(graph.rulesWithoutClause()).containsExactly("UNBOUND_RULE");
        assertThat(graph.clausesWithoutRule()).isEmpty();
        assertThat(graph.qualityNotes()).contains("1条规则缺少有效知识依据");
        assertThat(graph.evidenceTypes()).containsExactlyInAnyOrder("OCR_TEXT", "KNOWLEDGE_CLAUSE");
        assertThat(graph.nodes()).extracting("id")
                .contains("rule:OCR_PLACEHOLDER_TEXT", "clause:BASIS_OCR_TEXT_EVIDENCE", "issue:issue_1", "evidenceType:OCR_TEXT");
        assertThat(graph.nodes()).anySatisfy(node -> {
            assertThat(node.id()).isEqualTo("rule:OCR_PLACEHOLDER_TEXT");
            assertThat(node.metrics()).containsEntry("clauseCode", "BASIS_OCR_TEXT_EVIDENCE");
            assertThat(node.metrics()).containsEntry("issueCount", 1L);
        });
        assertThat(graph.nodes()).anySatisfy(node -> {
            assertThat(node.id()).isEqualTo("clause:BASIS_OCR_TEXT_EVIDENCE");
            assertThat(node.metrics()).containsEntry("tags", "ocr,text");
            assertThat(node.metrics()).containsEntry("remediationHint", "澶嶆牳OCR瀹氫綅鍖哄煙锛屽皢鍗犱綅鏂囨湰鏇挎崲涓烘寮忚璁¤鏄庯細");
        });
        assertThat(graph.edges()).anySatisfy(edge -> {
            assertThat(edge.from()).isEqualTo("rule:OCR_PLACEHOLDER_TEXT");
            assertThat(edge.to()).isEqualTo("clause:BASIS_OCR_TEXT_EVIDENCE");
            assertThat(edge.relation()).isEqualTo("BASED_ON");
        });
        assertThat(graph.edges()).anySatisfy(edge -> {
            assertThat(edge.from()).isEqualTo("issue:issue_1");
            assertThat(edge.to()).isEqualTo("rule:OCR_PLACEHOLDER_TEXT");
            assertThat(edge.relation()).isEqualTo("TRIGGERED_BY");
        });
        assertThat(graph.edges()).anySatisfy(edge -> {
            assertThat(edge.from()).isEqualTo("issue:issue_1");
            assertThat(edge.to()).isEqualTo("evidenceType:OCR_TEXT");
            assertThat(edge.relation()).isEqualTo("SUPPORTED_BY");
        });
    }

    private KnowledgeClause clause(String code, String title) {
        KnowledgeClause clause = new KnowledgeClause();
        clause.id = "clause_1";
        clause.code = code;
        clause.title = title;
        clause.source = "MVP internal basis";
        clause.tags = "ocr,text";
        clause.remediationHint = "澶嶆牳OCR瀹氫綅鍖哄煙锛屽皢鍗犱綅鏂囨湰鏇挎崲涓烘寮忚璁¤鏄庯細";
        return clause;
    }

    private ReviewRule rule(String code, String name, String clauseCode) {
        ReviewRule rule = new ReviewRule();
        rule.id = "rule_1";
        rule.code = code;
        rule.name = name;
        rule.severity = Severity.MEDIUM;
        rule.enabled = true;
        rule.knowledgeClauseCode = clauseCode;
        return rule;
    }

    private ReviewIssue issue(String id, String ruleCode) {
        ReviewIssue issue = new ReviewIssue();
        issue.id = id;
        issue.ruleCode = ruleCode;
        issue.title = "OCR识别到未完成占位文本";
        return issue;
    }

    private ReviewEvidence evidence(String id, ReviewIssue issue, EvidenceType type) {
        ReviewEvidence evidence = new ReviewEvidence();
        evidence.id = id;
        evidence.issueId = issue.id;
        evidence.ruleCode = issue.ruleCode;
        evidence.evidenceType = type;
        evidence.summary = type.name();
        return evidence;
    }
}

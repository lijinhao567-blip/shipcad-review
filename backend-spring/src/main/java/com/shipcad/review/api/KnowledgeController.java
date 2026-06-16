package com.shipcad.review.api;

import com.shipcad.review.domain.KnowledgeClause;
import com.shipcad.review.domain.ReviewEvidence;
import com.shipcad.review.domain.ReviewIssue;
import com.shipcad.review.domain.ReviewRule;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphEdge;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphNode;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphResponse;
import com.shipcad.review.repo.KnowledgeClauseRepository;
import com.shipcad.review.repo.ReviewEvidenceRepository;
import com.shipcad.review.repo.ReviewRuleRepository;
import com.shipcad.review.service.AuthService;
import com.shipcad.review.service.ProjectAccessService;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/knowledge-clauses")
public class KnowledgeController extends BaseController {
    private final KnowledgeClauseRepository clauses;
    private final ReviewRuleRepository rules;
    private final ProjectAccessService projectAccess;
    private final ReviewEvidenceRepository evidences;

    public KnowledgeController(AuthService auth, KnowledgeClauseRepository clauses, ReviewRuleRepository rules,
                               ProjectAccessService projectAccess, ReviewEvidenceRepository evidences) {
        super(auth);
        this.clauses = clauses;
        this.rules = rules;
        this.projectAccess = projectAccess;
        this.evidences = evidences;
    }

    @GetMapping
    public List<KnowledgeClause> clauses(@RequestHeader("Authorization") String authorization) {
        user(authorization);
        return clauses.findAll();
    }

    @GetMapping("/graph")
    public KnowledgeGraphResponse graph(@RequestHeader("Authorization") String authorization) {
        var actor = user(authorization);
        List<KnowledgeClause> clauseItems = clauses.findAll();
        List<ReviewRule> ruleItems = rules.findAll();
        List<ReviewIssue> issueItems = projectAccess.listIssues(actor, null, null);
        List<String> issueIds = issueItems.stream().map(issue -> issue.id).toList();
        List<ReviewEvidence> evidenceItems = issueIds.isEmpty() ? List.of() : evidences.findByIssueIdIn(issueIds);

        Map<String, KnowledgeClause> clausesByCode = clauseItems.stream()
                .filter(clause -> clause.code != null && !clause.code.isBlank())
                .collect(Collectors.toMap(clause -> clause.code, Function.identity(), (left, right) -> left, LinkedHashMap::new));
        Map<String, ReviewRule> rulesByCode = ruleItems.stream()
                .filter(rule -> rule.code != null && !rule.code.isBlank())
                .collect(Collectors.toMap(rule -> rule.code, Function.identity(), (left, right) -> left, LinkedHashMap::new));
        Map<String, Long> issuesByRule = issueItems.stream()
                .filter(issue -> issue.ruleCode != null && !issue.ruleCode.isBlank())
                .collect(Collectors.groupingBy(issue -> issue.ruleCode, LinkedHashMap::new, Collectors.counting()));
        Map<String, Long> rulesByClause = ruleItems.stream()
                .filter(rule -> rule.knowledgeClauseCode != null && !rule.knowledgeClauseCode.isBlank())
                .collect(Collectors.groupingBy(rule -> rule.knowledgeClauseCode, LinkedHashMap::new, Collectors.counting()));
        List<String> rulesWithoutClause = ruleItems.stream()
                .filter(rule -> rule.code != null && !rule.code.isBlank())
                .filter(rule -> rule.knowledgeClauseCode == null || rule.knowledgeClauseCode.isBlank()
                        || !clausesByCode.containsKey(rule.knowledgeClauseCode))
                .map(rule -> rule.code)
                .sorted()
                .toList();
        List<String> clausesWithoutRule = clauseItems.stream()
                .filter(clause -> clause.code != null && !clause.code.isBlank())
                .filter(clause -> !rulesByClause.containsKey(clause.code))
                .map(clause -> clause.code)
                .sorted()
                .toList();
        int ruleCoveragePercent = ruleItems.isEmpty()
                ? 100
                : Math.round(((ruleItems.size() - rulesWithoutClause.size()) * 100f) / ruleItems.size());
        Map<String, Long> issuesByClause = issueItems.stream()
                .filter(issue -> rulesByCode.containsKey(issue.ruleCode))
                .map(issue -> rulesByCode.get(issue.ruleCode).knowledgeClauseCode)
                .filter(code -> code != null && !code.isBlank())
                .collect(Collectors.groupingBy(Function.identity(), LinkedHashMap::new, Collectors.counting()));
        Map<String, List<ReviewEvidence>> evidenceByIssue = evidenceItems.stream()
                .filter(evidence -> evidence.issueId != null && !evidence.issueId.isBlank())
                .collect(Collectors.groupingBy(evidence -> evidence.issueId, LinkedHashMap::new, Collectors.toList()));

        List<KnowledgeGraphNode> nodes = new ArrayList<>();
        List<KnowledgeGraphEdge> edges = new ArrayList<>();
        Set<String> evidenceTypes = new LinkedHashSet<>();

        for (ReviewRule rule : ruleItems) {
            nodes.add(node("rule:" + rule.code, "RULE", rule.code, rule.name, Map.of(
                    "enabled", rule.enabled,
                    "severity", rule.severity == null ? "" : rule.severity.name(),
                    "clauseCode", rule.knowledgeClauseCode == null ? "" : rule.knowledgeClauseCode,
                    "issueCount", issuesByRule.getOrDefault(rule.code, 0L)
            )));
            if (rule.knowledgeClauseCode != null && clausesByCode.containsKey(rule.knowledgeClauseCode)) {
                edges.add(edge("rule:" + rule.code, "clause:" + rule.knowledgeClauseCode, "BASED_ON", "规则依据"));
            }
        }
        for (KnowledgeClause clause : clauseItems) {
            nodes.add(node("clause:" + clause.code, "CLAUSE", clause.code, clause.title, Map.of(
                    "source", clause.source == null ? "" : clause.source,
                    "tags", clause.tags == null ? "" : clause.tags,
                    "remediationHint", clause.remediationHint == null ? "" : clause.remediationHint,
                    "ruleCount", rulesByClause.getOrDefault(clause.code, 0L),
                    "issueCount", issuesByClause.getOrDefault(clause.code, 0L)
            )));
        }
        for (ReviewIssue issue : issueItems) {
            nodes.add(node("issue:" + issue.id, "ISSUE", issue.ruleCode, issue.title, Map.of(
                    "status", issue.status == null ? "" : issue.status.name(),
                    "severity", issue.severity == null ? "" : issue.severity.name()
            )));
            if (rulesByCode.containsKey(issue.ruleCode)) {
                edges.add(edge("issue:" + issue.id, "rule:" + issue.ruleCode, "TRIGGERED_BY", "命中规则"));
            }
            for (ReviewEvidence evidence : evidenceByIssue.getOrDefault(issue.id, List.of())) {
                if (evidence.evidenceType == null) {
                    continue;
                }
                String type = evidence.evidenceType.name();
                evidenceTypes.add(type);
                edges.add(edge("issue:" + issue.id, "evidenceType:" + type, "SUPPORTED_BY", "证据支撑"));
                if ("KNOWLEDGE_CLAUSE".equals(type) && evidence.sourceId != null && clausesByCode.containsKey(evidence.sourceId)) {
                    edges.add(edge("issue:" + issue.id, "clause:" + evidence.sourceId, "CITES", "引用条款"));
                }
            }
        }
        for (String type : evidenceTypes) {
            nodes.add(node("evidenceType:" + type, "EVIDENCE_TYPE", type, evidenceTypeDetail(type), Map.of()));
        }

        nodes.sort(Comparator.comparing(KnowledgeGraphNode::type).thenComparing(KnowledgeGraphNode::id));
        edges.sort(Comparator.comparing(KnowledgeGraphEdge::from)
                .thenComparing(KnowledgeGraphEdge::relation)
                .thenComparing(KnowledgeGraphEdge::to));

        return new KnowledgeGraphResponse(
                nodes,
                edges,
                ruleItems.size(),
                clauseItems.size(),
                issueItems.size(),
                evidenceItems.size(),
                evidenceTypes.stream().sorted().toList(),
                ruleCoveragePercent,
                rulesWithoutClause,
                clausesWithoutRule,
                qualityNotes(ruleItems.size(), issueItems.size(), evidenceItems.size(), ruleCoveragePercent, rulesWithoutClause, clausesWithoutRule)
        );
    }

    private KnowledgeGraphNode node(String id, String type, String label, String detail, Map<String, Object> metrics) {
        return new KnowledgeGraphNode(id, type, label == null ? "" : label, detail == null ? "" : detail, metrics);
    }

    private KnowledgeGraphEdge edge(String from, String to, String relation, String label) {
        return new KnowledgeGraphEdge(from, to, relation, label);
    }

    private String evidenceTypeDetail(String type) {
        return switch (type) {
            case "CAD_ENTITY" -> "CAD结构化图元证据";
            case "CAD_LAYER" -> "CAD图层证据";
            case "CAD_SUMMARY" -> "CAD解析摘要证据";
            case "RULE_RESULT" -> "确定性规则命中证据";
            case "KNOWLEDGE_CLAUSE" -> "知识条款或审查依据证据";
            case "YOLO_SYMBOL" -> "YOLOv8视觉符号证据";
            case "OCR_TEXT" -> "OCR文字区域证据";
            default -> "审查证据";
        };
    }

    private List<String> qualityNotes(
            int ruleCount,
            int issueCount,
            int evidenceCount,
            int ruleCoveragePercent,
            List<String> rulesWithoutClause,
            List<String> clausesWithoutRule
    ) {
        List<String> notes = new ArrayList<>();
        if (!rulesWithoutClause.isEmpty()) {
            notes.add(rulesWithoutClause.size() + "条规则缺少有效知识依据");
        }
        if (!clausesWithoutRule.isEmpty()) {
            notes.add(clausesWithoutRule.size() + "条知识条款尚未绑定审查规则");
        }
        if (ruleCount > 0 && ruleCoveragePercent >= 90) {
            notes.add("规则依据覆盖率已达到演示可讲解水平");
        }
        if (issueCount == 0) {
            notes.add("当前还没有命中问题，导入演示样例后图谱更完整");
        }
        if (issueCount > 0 && evidenceCount == 0) {
            notes.add("当前问题缺少证据引用，需检查审查任务证据生成链路");
        }
        return notes;
    }
}

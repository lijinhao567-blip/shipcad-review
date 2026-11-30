package com.shipcad.review.api;

import com.shipcad.review.domain.KnowledgeClause;
import com.shipcad.review.domain.ReviewRule;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphEdge;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphNode;
import com.shipcad.review.dto.ApiDtos.KnowledgeGraphResponse;
import com.shipcad.review.repo.KnowledgeClauseRepository;
import com.shipcad.review.repo.ReviewRuleRepository;
import com.shipcad.review.service.AuthService;
import com.shipcad.review.service.ProjectAccessService;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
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

    public KnowledgeController(AuthService auth, KnowledgeClauseRepository clauses, ReviewRuleRepository rules,
                               ProjectAccessService projectAccess) {
        super(auth);
        this.clauses = clauses;
        this.rules = rules;
        this.projectAccess = projectAccess;
    }

    @GetMapping
    public List<KnowledgeClause> clauses(@RequestHeader("Authorization") String authorization) {
        user(authorization);
        return clauses.findAll();
    }

    @GetMapping("/graph")
    public KnowledgeGraphResponse graph(@RequestHeader("Authorization") String authorization) {
        var actor = user(authorization);
        projectAccess.listIssues(actor, null, null);

        List<KnowledgeClause> clauseItems = clauses.findAll();
        List<ReviewRule> ruleItems = rules.findAll();

        Map<String, KnowledgeClause> clausesByCode = clauseItems.stream()
                .filter(clause -> clause.code != null && !clause.code.isBlank())
                .collect(Collectors.toMap(clause -> clause.code, Function.identity(), (left, right) -> left, LinkedHashMap::new));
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

        List<KnowledgeGraphNode> nodes = new ArrayList<>();
        List<KnowledgeGraphEdge> edges = new ArrayList<>();

        for (ReviewRule rule : ruleItems) {
            nodes.add(node("rule:" + rule.code, "RULE", rule.code, rule.name, Map.of(
                    "enabled", rule.enabled,
                    "severity", rule.severity == null ? "" : rule.severity.name(),
                    "clauseCode", rule.knowledgeClauseCode == null ? "" : rule.knowledgeClauseCode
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
                    "ruleCount", rulesByClause.getOrDefault(clause.code, 0L)
            )));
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
                0,
                0,
                List.of(),
                ruleCoveragePercent,
                rulesWithoutClause,
                clausesWithoutRule,
                qualityNotes(ruleItems.size(), ruleCoveragePercent, rulesWithoutClause, clausesWithoutRule)
        );
    }

    private KnowledgeGraphNode node(String id, String type, String label, String detail, Map<String, Object> metrics) {
        return new KnowledgeGraphNode(id, type, label == null ? "" : label, detail == null ? "" : detail, metrics);
    }

    private KnowledgeGraphEdge edge(String from, String to, String relation, String label) {
        return new KnowledgeGraphEdge(from, to, relation, label);
    }

    private List<String> qualityNotes(
            int ruleCount,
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
        return notes;
    }
}

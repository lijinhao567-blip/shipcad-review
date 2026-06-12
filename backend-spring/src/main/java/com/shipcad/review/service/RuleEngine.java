package com.shipcad.review.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.EvidenceType;
import com.shipcad.review.domain.IssueStatus;
import com.shipcad.review.domain.KnowledgeClause;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.domain.ReviewEvidence;
import com.shipcad.review.domain.ReviewIssue;
import com.shipcad.review.domain.ReviewRule;
import com.shipcad.review.domain.Severity;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.jeasy.rules.annotation.Action;
import org.jeasy.rules.annotation.Condition;
import org.jeasy.rules.annotation.Rule;
import org.jeasy.rules.api.Facts;
import org.jeasy.rules.api.Rules;
import org.jeasy.rules.api.RulesEngine;
import org.jeasy.rules.core.DefaultRulesEngine;
import org.springframework.stereotype.Service;

@Service
public class RuleEngine {
    private static final List<String> ALLOWED_LAYER_PREFIXES = List.of("S-", "P-", "PIPE-", "REINF-", "SYM-", "E-", "H-", "M-", "A-", "DIM-", "TEXT-", "TITLE", "0");
    private static final Set<String> SYSTEM_LAYERS = Set.of("0", "Defpoints");
    private static final List<String> REQUIRED_TITLE_ATTRIBUTES = List.of("DRAWING_NO", "REVISION");
    private static final Pattern VERSION_PATTERN = Pattern.compile("^(V\\d+|[A-Z]|R\\d+)$");
    private static final Pattern DRAWING_NO_PATTERN = Pattern.compile("^[A-Z0-9]+(?:-[A-Z0-9]+)+$");
    private static final List<String> SYMBOL_BLOCK_TOKENS = List.of("SYMBOL", "WELD", "SECTION_MARK", "REVISION_BLOCK");
    private static final List<String> PLACEHOLDERS = List.of("TBD", "TODO", "XXX", "待定", "未定");
    private static final Set<String> WELD_CODE_TAGS = Set.of("WELD_CODE");
    private static final Set<String> SECTION_ID_TAGS = Set.of("SEC_ID", "SECTION_ID", "SEC_NO", "SECTION_NO");
    private static final Set<String> REVISION_ID_TAGS = Set.of("REVISION", "REV", "REVID", "REVNO");
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public List<ReviewIssue> run(String taskId, DrawingVersion version, WorkerSummary summary, List<ParsedEntity> entities, List<ReviewRule> rules) {
        return run(taskId, version, summary, entities, rules, List.of());
    }

    public List<ReviewIssue> run(String taskId, DrawingVersion version, WorkerSummary summary, List<ParsedEntity> entities, List<ReviewRule> rules, List<KnowledgeClause> clauses) {
        return run(taskId, version, summary, entities, rules, clauses, List.of());
    }

    public List<ReviewIssue> run(
            String taskId,
            DrawingVersion version,
            WorkerSummary summary,
            List<ParsedEntity> entities,
            List<ReviewRule> rules,
            List<KnowledgeClause> clauses,
            List<ReviewEvidence> versionEvidences
    ) {
        return run(taskId, version, summary, entities, rules, clauses, versionEvidences, null);
    }

    public List<ReviewIssue> run(
            String taskId,
            DrawingVersion version,
            WorkerSummary summary,
            List<ParsedEntity> entities,
            List<ReviewRule> rules,
            List<KnowledgeClause> clauses,
            List<ReviewEvidence> versionEvidences,
            PreviousVersionReviewContext previousVersion
    ) {
        ReviewContext context = new ReviewContext(
                taskId,
                version,
                summary,
                entities,
                versionEvidences == null ? List.of() : versionEvidences,
                previousVersion,
                rules.stream().filter(rule -> rule.enabled).collect(Collectors.toMap(rule -> rule.code, rule -> rule)),
                clauses.stream()
                        .filter(clause -> clause.code != null && !clause.code.isBlank())
                        .collect(Collectors.toMap(clause -> clause.code, clause -> clause, (left, right) -> left)),
                new ArrayList<>()
        );
        Facts facts = new Facts();
        facts.put("context", context);

        Rules easyRules = new Rules();
        easyRules.register(new LayerNameRule());
        easyRules.register(new EmptyLayerRule());
        easyRules.register(new TitleBlockRule());
        easyRules.register(new VersionFormatRule());
        easyRules.register(new PlaceholderTextRule());
        easyRules.register(new EntityDensityRule());
        easyRules.register(new TitleAttributeRule());
        easyRules.register(new TitleDrawingNoFormatRule());
        easyRules.register(new VersionTitleConsistencyRule());
        easyRules.register(new RevisionRecordChangeRule());
        easyRules.register(new DimensionRequiredRule());
        easyRules.register(new DimensionLayerRule());
        easyRules.register(new TextLayerRule());
        easyRules.register(new SymbolLayerRule());
        easyRules.register(new WeldSymbolCodeRule());
        easyRules.register(new SectionMarkIdentityRule());
        easyRules.register(new OcrPlaceholderTextRule());
        easyRules.register(new YoloTitleBlockCrossCheckRule());
        easyRules.register(new PenetrationReinforcementRule());

        RulesEngine engine = new DefaultRulesEngine();
        engine.fire(easyRules, facts);
        return context.issues();
    }

    private record ReviewContext(
            String taskId,
            DrawingVersion version,
            WorkerSummary summary,
            List<ParsedEntity> entities,
            List<ReviewEvidence> versionEvidences,
            PreviousVersionReviewContext previousVersion,
            Map<String, ReviewRule> enabledRules,
            Map<String, KnowledgeClause> knowledgeClauses,
            List<ReviewIssue> issues
    ) {
    }

    private abstract static class BaseReviewRule {
        protected ReviewContext context(Facts facts) {
            return facts.get("context");
        }

        protected boolean enabled(Facts facts, String code) {
            return context(facts).enabledRules().containsKey(code);
        }

        protected List<String> safe(List<String> values) {
            return values == null ? List.of() : values;
        }

        protected ParsedEntity firstEntityOnLayer(Facts facts, String layer) {
            return context(facts).entities().stream()
                    .filter(entity -> layer != null && layer.equals(entity.layerName))
                    .findFirst()
                    .orElse(null);
        }

        protected boolean hasTitleBlock(Facts facts) {
            String blocks = String.join(" ", safe(context(facts).summary().blocks()));
            return blocks.toUpperCase(Locale.ROOT).contains("TITLE");
        }

        protected boolean isType(ParsedEntity entity, String type) {
            return type.equalsIgnoreCase(entity.entityType == null ? "" : entity.entityType);
        }

        protected int typeCount(Facts facts, String type) {
            Map<String, Integer> typeCounts = context(facts).summary().typeCounts();
            return typeCounts == null ? 0 : typeCounts.getOrDefault(type, 0);
        }

        protected List<ParsedEntity> titleAttributes(Facts facts) {
            return context(facts).entities().stream()
                    .filter(entity -> isType(entity, "ATTRIB"))
                    .filter(entity -> containsIgnoreCase(entity.blockName, "TITLE"))
                    .toList();
        }

        protected Map<String, ParsedEntity> titleAttributesByTag(Facts facts) {
            return titleAttributes(facts).stream()
                    .filter(entity -> !attributeTag(entity).isBlank())
                    .collect(Collectors.toMap(this::attributeTag, entity -> entity, (left, right) -> left));
        }

        protected String attributeTag(ParsedEntity entity) {
            return geometryString(entity, "tag").toUpperCase(Locale.ROOT);
        }

        protected String attributeParentHandle(ParsedEntity entity) {
            return geometryString(entity, "parentHandle").trim().toUpperCase(Locale.ROOT);
        }

        protected String normalizeAttributeTag(String tag) {
            return tag == null ? "" : tag.toUpperCase(Locale.ROOT).replaceAll("[^A-Z0-9]", "");
        }

        protected List<ParsedEntity> blockReferencesMissingOwnedAttributes(
                Facts facts,
                String blockToken,
                Set<String> acceptedTags
        ) {
            String normalizedBlockToken = blockToken.toUpperCase(Locale.ROOT);
            Set<String> normalizedTags = acceptedTags.stream()
                    .map(this::normalizeAttributeTag)
                    .collect(Collectors.toSet());
            List<ParsedEntity> blockReferences = context(facts).entities().stream()
                    .filter(entity -> isType(entity, "INSERT"))
                    .filter(entity -> {
                        String blockName = entity.blockName == null ? "" : entity.blockName.toUpperCase(Locale.ROOT);
                        return blockName.contains(normalizedBlockToken);
                    })
                    .toList();
            List<ParsedEntity> populatedAttributes = context(facts).entities().stream()
                    .filter(entity -> isType(entity, "ATTRIB"))
                    .filter(entity -> {
                        String blockName = entity.blockName == null ? "" : entity.blockName.toUpperCase(Locale.ROOT);
                        return blockName.contains(normalizedBlockToken);
                    })
                    .filter(entity -> normalizedTags.contains(normalizeAttributeTag(attributeTag(entity))))
                    .filter(entity -> entity.textValue != null && !entity.textValue.isBlank())
                    .toList();

            if (populatedAttributes.stream().anyMatch(entity -> attributeParentHandle(entity).isBlank())) {
                return populatedAttributes.isEmpty() ? blockReferences : List.of();
            }
            Set<String> populatedParentHandles = populatedAttributes.stream()
                    .map(this::attributeParentHandle)
                    .collect(Collectors.toSet());
            return blockReferences.stream()
                    .filter(entity -> {
                        String handle = entity.cadHandle == null ? "" : entity.cadHandle.trim().toUpperCase(Locale.ROOT);
                        return handle.isBlank() || !populatedParentHandles.contains(handle);
                    })
                    .toList();
        }

        protected String normalizeVersion(String value) {
            return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
        }

        protected boolean validVersion(String value) {
            return VERSION_PATTERN.matcher(normalizeVersion(value)).matches();
        }

        protected boolean validDrawingNo(String value) {
            String drawingNo = value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
            return DRAWING_NO_PATTERN.matcher(drawingNo).matches();
        }

        protected boolean materialCadChanged(Facts facts) {
            PreviousVersionReviewContext previous = context(facts).previousVersion();
            if (previous == null) {
                return false;
            }
            return !materialSignatures(previous.entities()).equals(materialSignatures(context(facts).entities()));
        }

        protected boolean hasCurrentRevisionRecord(Facts facts) {
            String current = normalizeVersion(context(facts).version().versionNo);
            Set<String> revisionBlockHandles = context(facts).entities().stream()
                    .filter(entity -> isType(entity, "INSERT"))
                    .filter(entity -> containsIgnoreCase(entity.blockName, "REVISION_BLOCK"))
                    .map(entity -> normalizeVersion(entity.cadHandle))
                    .collect(Collectors.toSet());
            List<ParsedEntity> matchingAttributes = context(facts).entities().stream()
                    .filter(entity -> isType(entity, "ATTRIB"))
                    .filter(entity -> containsIgnoreCase(entity.blockName, "REVISION_BLOCK"))
                    .filter(entity -> REVISION_ID_TAGS.contains(normalizeAttributeTag(attributeTag(entity))))
                    .filter(entity -> current.equals(normalizeVersion(entity.textValue)))
                    .toList();
            if (matchingAttributes.stream().anyMatch(entity -> attributeParentHandle(entity).isBlank())) {
                return true;
            }
            return matchingAttributes.stream()
                    .anyMatch(entity -> revisionBlockHandles.contains(attributeParentHandle(entity)));
        }

        private List<String> materialSignatures(List<ParsedEntity> entities) {
            return entities.stream()
                    .filter(this::isMaterialEntity)
                    .map(this::materialSignature)
                    .sorted()
                    .toList();
        }

        private boolean isMaterialEntity(ParsedEntity entity) {
            String layer = value(entity.layerName).toUpperCase(Locale.ROOT);
            String block = value(entity.blockName).toUpperCase(Locale.ROOT);
            return !layer.startsWith("TITLE")
                    && !layer.startsWith("TEXT-REVISION")
                    && !layer.startsWith("SYM-REVISION")
                    && !block.contains("TITLE_BLOCK")
                    && !block.contains("REVISION_BLOCK");
        }

        private String materialSignature(ParsedEntity entity) {
            return String.join(
                    "|",
                    value(entity.entityType).toUpperCase(Locale.ROOT),
                    value(entity.layerName).toUpperCase(Locale.ROOT),
                    value(entity.blockName).toUpperCase(Locale.ROOT),
                    value(entity.textValue).trim(),
                    entity.x == null ? "" : String.format(Locale.ROOT, "%.6f", entity.x),
                    entity.y == null ? "" : String.format(Locale.ROOT, "%.6f", entity.y),
                    normalizedGeometry(entity.rawJson)
            );
        }

        @SuppressWarnings("unchecked")
        private String normalizedGeometry(String rawJson) {
            if (rawJson == null || rawJson.isBlank()) {
                return "";
            }
            try {
                Map<String, Object> raw = MAPPER.readValue(rawJson, Map.class);
                return MAPPER.writeValueAsString(normalizeGeometryValue(raw.get("geometry")));
            } catch (JsonProcessingException ignored) {
                return "";
            }
        }

        private Object normalizeGeometryValue(Object value) {
            if (value instanceof Map<?, ?> map) {
                Map<String, Object> normalized = new java.util.TreeMap<>();
                map.forEach((key, item) -> {
                    String name = String.valueOf(key);
                    if (!"parentHandle".equalsIgnoreCase(name) && !"cadHandle".equalsIgnoreCase(name)) {
                        normalized.put(name, normalizeGeometryValue(item));
                    }
                });
                return normalized;
            }
            if (value instanceof List<?> list) {
                return list.stream().map(this::normalizeGeometryValue).toList();
            }
            return value;
        }

        protected List<ReviewEvidence> versionEvidences(Facts facts, EvidenceType type) {
            return context(facts).versionEvidences().stream()
                    .filter(evidence -> type.equals(evidence.evidenceType))
                    .toList();
        }

        protected List<ReviewEvidence> yoloClassEvidences(Facts facts, String className) {
            return versionEvidences(facts, EvidenceType.YOLO_SYMBOL).stream()
                    .filter(evidence -> className.equalsIgnoreCase(payloadString(evidence, "className")))
                    .toList();
        }

        protected boolean hasYoloClass(Facts facts, String className) {
            return !yoloClassEvidences(facts, className).isEmpty();
        }

        protected String payloadString(ReviewEvidence evidence, String key) {
            Object value = payload(evidence).get(key);
            return value == null ? "" : value.toString();
        }

        protected boolean hasPlaceholderText(String text) {
            String value = text == null ? "" : text;
            String upper = value.toUpperCase(Locale.ROOT);
            return PLACEHOLDERS.stream().anyMatch(flag -> upper.contains(flag) || value.contains(flag));
        }

        private boolean containsIgnoreCase(String value, String part) {
            return value != null && value.toUpperCase(Locale.ROOT).contains(part.toUpperCase(Locale.ROOT));
        }

        @SuppressWarnings("unchecked")
        protected Map<String, Object> payload(ReviewEvidence evidence) {
            if (evidence.payloadJson == null || evidence.payloadJson.isBlank()) {
                return Map.of();
            }
            try {
                return MAPPER.readValue(evidence.payloadJson, Map.class);
            } catch (JsonProcessingException ignored) {
                return Map.of();
            }
        }

        @SuppressWarnings("unchecked")
        protected String geometryString(ParsedEntity entity, String key) {
            if (entity.rawJson == null || entity.rawJson.isBlank()) {
                return "";
            }
            try {
                Map<String, Object> raw = MAPPER.readValue(entity.rawJson, Map.class);
                Object geometry = raw.get("geometry");
                if (geometry instanceof Map<?, ?> geometryMap) {
                    Object value = geometryMap.get(key);
                    return value == null ? "" : value.toString();
                }
            } catch (JsonProcessingException ignored) {
                return "";
            }
            return "";
        }

        protected void add(Facts facts, String code, String title, String description, String layer, String entityRef, String suggestion) {
            add(facts, code, title, description, layer, entityRef, suggestion, null);
        }

        protected void add(Facts facts, String code, String title, String description, String layer, String entityRef, String suggestion, ReviewEvidence sourceEvidence) {
            ReviewContext context = context(facts);
            ReviewRule rule = context.enabledRules().get(code);
            if (rule == null) {
                return;
            }
            ReviewIssue issue = new ReviewIssue();
            issue.id = Ids.next("issue");
            issue.taskId = context.taskId();
            issue.versionId = context.version().id;
            issue.ruleCode = code;
            issue.title = title;
            issue.description = description;
            issue.severity = rule.severity == null ? Severity.MEDIUM : rule.severity;
            issue.status = IssueStatus.OPEN;
            issue.layerName = layer;
            issue.entityRef = entityRef;
            issue.suggestion = suggestion;
            issue.createdAt = Ids.now();
            issue.updatedAt = issue.createdAt;
            issue.assignee = "";
            issue.evidences.add(ruleEvidence(context, issue));
            if (sourceEvidence != null) {
                issue.evidences.add(versionEvidenceReference(context, issue, sourceEvidence));
            } else if (notBlank(entityRef)) {
                issue.evidences.add(cadEntityEvidence(context, issue, entityRef));
            } else if (notBlank(layer)) {
                issue.evidences.add(cadLayerEvidence(context, issue, layer));
            } else {
                issue.evidences.add(cadSummaryEvidence(context, issue));
            }
            ReviewEvidence knowledgeEvidence = knowledgeClauseEvidence(context, issue, rule);
            if (knowledgeEvidence != null) {
                issue.evidences.add(knowledgeEvidence);
            }
            context.issues().add(issue);
        }

        private ReviewEvidence ruleEvidence(ReviewContext context, ReviewIssue issue) {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("ruleCode", issue.ruleCode);
            payload.put("severity", issue.severity);
            payload.put("description", issue.description);
            payload.put("suggestion", issue.suggestion);
            putIfPresent(payload, "layerName", issue.layerName);
            putIfPresent(payload, "entityRef", issue.entityRef);
            return evidence(
                    context,
                    issue,
                    EvidenceType.RULE_RESULT,
                    issue.ruleCode,
                    "rule_engine",
                    "Rule " + issue.ruleCode + " generated this review issue.",
                    payload
            );
        }

        private ReviewEvidence cadEntityEvidence(ReviewContext context, ReviewIssue issue, String entityRef) {
            ParsedEntity entity = context.entities().stream()
                    .filter(candidate -> entityRef.equals(candidate.id))
                    .findFirst()
                    .orElse(null);
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("entityRef", entityRef);
            if (entity != null) {
                putIfPresent(payload, "entityType", entity.entityType);
                putIfPresent(payload, "layerName", entity.layerName);
                putIfPresent(payload, "textValue", entity.textValue);
                putIfPresent(payload, "blockName", entity.blockName);
                if (entity.x != null) {
                    payload.put("x", entity.x);
                }
                if (entity.y != null) {
                    payload.put("y", entity.y);
                }
            }
            String summary = entity == null
                    ? "CAD entity " + entityRef + " was referenced but is not present in current parsed entities."
                    : "CAD entity " + entityRef + " on layer " + value(entity.layerName) + " supports this issue.";
            ReviewEvidence evidence = evidence(context, issue, EvidenceType.CAD_ENTITY, entityRef, "cad_worker.ezdxf", summary, payload);
            evidence.location = EvidenceLocations.cadEntity(entity, entityRef);
            return evidence;
        }

        private ReviewEvidence cadLayerEvidence(ReviewContext context, ReviewIssue issue, String layer) {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("layerName", layer);
            Map<String, Integer> layerCounts = context.summary().layerCounts();
            if (layerCounts != null && layerCounts.containsKey(layer)) {
                payload.put("entityCountOnLayer", layerCounts.get(layer));
            }
            ReviewEvidence evidence = evidence(
                    context,
                    issue,
                    EvidenceType.CAD_LAYER,
                    layer,
                    "cad_worker.ezdxf",
                    "CAD layer " + layer + " supports this issue.",
                    payload
            );
            evidence.location = EvidenceLocations.cadLayer(layer);
            return evidence;
        }

        private ReviewEvidence cadSummaryEvidence(ReviewContext context, ReviewIssue issue) {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("versionId", context.version().id);
            payload.put("versionNo", context.version().versionNo);
            payload.put("entityCount", context.summary().entityCount());
            payload.put("parser", context.summary().parser());
            payload.put("ezdxfVersion", context.summary().ezdxfVersion());
            ReviewEvidence evidence = evidence(
                    context,
                    issue,
                    EvidenceType.CAD_SUMMARY,
                    context.version().id,
                    "cad_worker.ezdxf",
                    "CAD parse summary supports this version-level issue.",
                    payload
            );
            evidence.location = EvidenceLocations.cadSummary(context.version().id, context.summary());
            return evidence;
        }

        private ReviewEvidence versionEvidenceReference(ReviewContext context, ReviewIssue issue, ReviewEvidence source) {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("sourceEvidenceId", source.id);
            payload.put("sourceEvidenceType", source.evidenceType);
            payload.put("sourceRuleCode", source.ruleCode);
            payload.put("sourceId", source.sourceId);
            payload.put("sourceLabel", source.sourceLabel);
            payload.put("sourcePayload", payload(source));
            ReviewEvidence evidence = evidence(
                    context,
                    issue,
                    source.evidenceType,
                    value(source.sourceId).isBlank() ? source.id : source.sourceId,
                    value(source.sourceLabel),
                    value(source.summary).isBlank()
                            ? "Version-level " + source.evidenceType + " evidence supports this issue."
                            : source.summary,
                    payload
            );
            evidence.confidence = source.confidence == null ? 1.0 : source.confidence;
            evidence.location = source.location;
            return evidence;
        }

        private ReviewEvidence knowledgeClauseEvidence(ReviewContext context, ReviewIssue issue, ReviewRule rule) {
            if (rule.knowledgeClauseCode == null || rule.knowledgeClauseCode.isBlank()) {
                return null;
            }
            KnowledgeClause clause = context.knowledgeClauses().get(rule.knowledgeClauseCode);
            if (clause == null) {
                return null;
            }
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("code", clause.code);
            payload.put("title", clause.title);
            payload.put("content", clause.content);
            payload.put("source", clause.source);
            payload.put("tags", clause.tags);
            payload.put("remediationHint", clause.remediationHint);
            return evidence(
                    context,
                    issue,
                    EvidenceType.KNOWLEDGE_CLAUSE,
                    clause.code,
                    value(clause.source),
                    value(clause.title) + ": " + shorten(value(clause.content), 160),
                    payload
            );
        }

        private ReviewEvidence evidence(
                ReviewContext context,
                ReviewIssue issue,
                EvidenceType type,
                String sourceId,
                String sourceLabel,
                String summary,
                Map<String, Object> payload
        ) {
            ReviewEvidence evidence = new ReviewEvidence();
            evidence.id = Ids.next("evidence");
            evidence.issueId = issue.id;
            evidence.taskId = context.taskId();
            evidence.versionId = context.version().id;
            evidence.ruleCode = issue.ruleCode;
            evidence.evidenceType = type;
            evidence.sourceId = value(sourceId);
            evidence.sourceLabel = value(sourceLabel);
            evidence.summary = summary;
            evidence.payloadJson = toJson(payload);
            evidence.confidence = 1.0;
            evidence.createdAt = issue.createdAt;
            return evidence;
        }

        private void putIfPresent(Map<String, Object> payload, String key, Object value) {
            if (value != null && !value.toString().isBlank()) {
                payload.put(key, value);
            }
        }

        private boolean notBlank(String value) {
            return value != null && !value.isBlank();
        }

        private String value(Object value) {
            return value == null ? "" : value.toString();
        }

        private String shorten(String value, int maxLength) {
            if (value.length() <= maxLength) {
                return value;
            }
            return value.substring(0, maxLength - 3) + "...";
        }

        private String toJson(Map<String, Object> payload) {
            try {
                return MAPPER.writeValueAsString(payload);
            } catch (JsonProcessingException e) {
                return "{}";
            }
        }
    }

    @Rule(name = "图层命名规范检查", priority = 1)
    public static class LayerNameRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "LAYER_NAME_STANDARD") && safe(context(facts).summary().layers()).stream().anyMatch(this::invalidLayer);
        }

        @Action
        public void then(Facts facts) {
            safe(context(facts).summary().layers()).stream()
                    .filter(this::invalidLayer)
                    .forEach(layer -> {
                        ParsedEntity entity = firstEntityOnLayer(facts, layer);
                        add(facts, "LAYER_NAME_STANDARD", "图层命名不规范：" + layer,
                                "图层 " + layer + " 未使用推荐前缀。", layer, entity == null ? "" : entity.id, "建议使用 S-/P-/E-/H-/M-/A-/DIM-/TEXT-/TITLE 等前缀。");
                    });
        }

        private boolean invalidLayer(String layer) {
            if (SYSTEM_LAYERS.contains(layer)) {
                return false;
            }
            return ALLOWED_LAYER_PREFIXES.stream().noneMatch(layer::startsWith);
        }
    }

    @Rule(name = "空图层检查", priority = 2)
    public static class EmptyLayerRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "EMPTY_LAYER_CHECK") && safe(context(facts).summary().emptyLayers()).stream().anyMatch(layer -> !SYSTEM_LAYERS.contains(layer));
        }

        @Action
        public void then(Facts facts) {
            safe(context(facts).summary().emptyLayers()).stream()
                    .filter(layer -> !SYSTEM_LAYERS.contains(layer))
                    .forEach(layer -> add(facts, "EMPTY_LAYER_CHECK", "存在空图层：" + layer,
                            "该图层已声明但没有实体。", layer, "", "确认是否为历史残留图层，必要时清理。"));
        }
    }

    @Rule(name = "标题栏检查", priority = 3)
    public static class TitleBlockRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            if (!enabled(facts, "TITLE_BLOCK_REQUIRED")) {
                return false;
            }
            String texts = String.join(" ", safe(context(facts).summary().texts()));
            String blocks = String.join(" ", safe(context(facts).summary().blocks()));
            return !hasYoloClass(facts, "title_block")
                    && !blocks.toUpperCase(Locale.ROOT).contains("TITLE")
                    && !texts.contains("图号")
                    && !texts.contains("版次");
        }

        @Action
        public void then(Facts facts) {
            add(facts, "TITLE_BLOCK_REQUIRED", "缺少可识别标题栏信息",
                    "未检测到标题栏块，且文本中缺少图号/版次关键字。", "", "", "建议补充标准标题栏。");
        }
    }

    @Rule(name = "版次格式检查", priority = 4)
    public static class VersionFormatRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "VERSION_FORMAT") && !validVersion(context(facts).version().versionNo);
        }

        @Action
        public void then(Facts facts) {
            add(facts, "VERSION_FORMAT", "版次格式不规范",
                    "当前版次 " + context(facts).version().versionNo + " 不符合 V1/V2/A/B/R1 等可追溯格式。", "", "", "建议统一版本编码。");
        }
    }

    @Rule(name = "占位文本检查", priority = 5)
    public static class PlaceholderTextRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "TEXT_PLACEHOLDER") && context(facts).entities().stream().anyMatch(this::hasPlaceholder);
        }

        @Action
        public void then(Facts facts) {
            context(facts).entities().stream().filter(this::hasPlaceholder).forEach(entity -> add(facts, "TEXT_PLACEHOLDER", "存在未完成占位文本",
                    "文本实体包含占位内容：" + entity.textValue, entity.layerName, entity.id, "提交审图前请替换为正式设计标注。"));
        }

        private boolean hasPlaceholder(ParsedEntity entity) {
            return hasPlaceholderText(entity.textValue);
        }
    }

    @Rule(name = "实体数量异常检查", priority = 6)
    public static class EntityDensityRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "ENTITY_DENSITY") && context(facts).summary().entityCount() < 3;
        }

        @Action
        public void then(Facts facts) {
            add(facts, "ENTITY_DENSITY", "图纸实体数量异常偏少",
                    "仅解析到 " + context(facts).summary().entityCount() + " 个实体，可能为空图或上传错误文件。", "", "", "请确认上传文件是否为正确的模型空间DXF。");
        }
    }

    @Rule(name = "标题栏属性完整性检查", priority = 7)
    public static class TitleAttributeRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            if (!enabled(facts, "TITLE_ATTRIBUTE_REQUIRED") || !hasTitleBlock(facts) || context(facts).summary().entityCount() < 3) {
                return false;
            }
            Map<String, ParsedEntity> attributes = titleAttributesByTag(facts);
            return REQUIRED_TITLE_ATTRIBUTES.stream().anyMatch(attribute -> !attributes.containsKey(attribute));
        }

        @Action
        public void then(Facts facts) {
            Map<String, ParsedEntity> attributes = titleAttributesByTag(facts);
            REQUIRED_TITLE_ATTRIBUTES.stream()
                    .filter(attribute -> !attributes.containsKey(attribute))
                    .forEach(attribute -> add(facts, "TITLE_ATTRIBUTE_REQUIRED", "标题栏属性缺失：" + attribute,
                            "标题栏块中缺少 " + attribute + " 属性，后续版本追踪和报告生成可能无法可靠关联。",
                            "TITLE", "", "建议在标题栏块属性中补充 " + attribute + "。"));
        }
    }

    @Rule(name = "标题栏图号格式检查", priority = 8)
    public static class TitleDrawingNoFormatRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            if (!enabled(facts, "TITLE_DRAWING_NO_FORMAT") || !hasTitleBlock(facts)) {
                return false;
            }
            ParsedEntity drawingNo = titleAttributesByTag(facts).get("DRAWING_NO");
            return drawingNo != null && !validDrawingNo(drawingNo.textValue);
        }

        @Action
        public void then(Facts facts) {
            ParsedEntity drawingNo = titleAttributesByTag(facts).get("DRAWING_NO");
            add(facts, "TITLE_DRAWING_NO_FORMAT", "标题栏图号格式不规范",
                    "标题栏 DRAWING_NO 为 " + drawingNo.textValue + "，不符合可追溯图号格式。",
                    drawingNo.layerName, drawingNo.id, "建议使用大写字母/数字和短横线分段的图号，例如 A22-SEC-001。");
        }
    }

    @Rule(name = "标题栏版次一致性检查", priority = 9)
    public static class VersionTitleConsistencyRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            if (!enabled(facts, "VERSION_TITLE_CONSISTENCY") || !validVersion(context(facts).version().versionNo)) {
                return false;
            }
            ParsedEntity revision = titleAttributesByTag(facts).get("REVISION");
            return revision != null && !normalizeVersion(revision.textValue).equals(normalizeVersion(context(facts).version().versionNo));
        }

        @Action
        public void then(Facts facts) {
            ParsedEntity revision = titleAttributesByTag(facts).get("REVISION");
            add(facts, "VERSION_TITLE_CONSISTENCY", "标题栏版次与上传版次不一致",
                    "标题栏 REVISION 为 " + revision.textValue + "，但系统上传版次为 " + context(facts).version().versionNo + "。",
                    revision.layerName, revision.id, "建议统一标题栏版次与系统版本记录。");
        }
    }

    @Rule(name = "Revision record change traceability", priority = 10)
    public static class RevisionRecordChangeRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "REVISION_RECORD_CHANGE_REQUIRED")
                    && context(facts).previousVersion() != null
                    && materialCadChanged(facts)
                    && !hasCurrentRevisionRecord(facts);
        }

        @Action
        public void then(Facts facts) {
            PreviousVersionReviewContext previous = context(facts).previousVersion();
            add(
                    facts,
                    "REVISION_RECORD_CHANGE_REQUIRED",
                    "Revision record missing for material CAD change",
                    "Material CAD entities changed from " + previous.version().versionNo
                            + " to " + context(facts).version().versionNo
                            + ", but REVISION_BLOCK has no matching current revision record.",
                    "",
                    "",
                    "Add the current revision, change description, and traceability note to the revision block."
            );
        }
    }

    @Rule(name = "Dimension required", priority = 11)
    public static class DimensionRequiredRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "DIMENSION_REQUIRED")
                    && context(facts).summary().entityCount() >= 3
                    && typeCount(facts, "DIMENSION") == 0;
        }

        @Action
        public void then(Facts facts) {
            add(facts, "DIMENSION_REQUIRED", "缺少尺寸标注",
                    "当前图纸未解析到 DIMENSION 尺寸标注，结构图纸可能缺少尺寸审查依据。",
                    "", "", "建议补充关键结构尺寸，或确认尺寸是否以非标准方式表达。");
        }
    }

    @Rule(name = "尺寸标注图层规范检查", priority = 11)
    public static class DimensionLayerRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "DIMENSION_LAYER_STANDARD") && context(facts).entities().stream().anyMatch(this::invalidDimensionLayer);
        }

        @Action
        public void then(Facts facts) {
            context(facts).entities().stream()
                    .filter(this::invalidDimensionLayer)
                    .forEach(entity -> add(facts, "DIMENSION_LAYER_STANDARD", "尺寸标注图层不规范：" + entity.layerName,
                            "DIMENSION 实体应放在 DIM-* 图层，当前位于 " + entity.layerName + "。",
                            entity.layerName, entity.id, "建议将尺寸标注移动到 DIM-* 图层。"));
        }

        private boolean invalidDimensionLayer(ParsedEntity entity) {
            String layer = entity.layerName == null ? "" : entity.layerName;
            return isType(entity, "DIMENSION") && !layer.startsWith("DIM-");
        }
    }

    @Rule(name = "文字标注图层规范检查", priority = 12)
    public static class TextLayerRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "TEXT_LAYER_STANDARD") && context(facts).entities().stream().anyMatch(this::invalidTextLayer);
        }

        @Action
        public void then(Facts facts) {
            context(facts).entities().stream()
                    .filter(this::invalidTextLayer)
                    .forEach(entity -> add(facts, "TEXT_LAYER_STANDARD", "文字标注图层不规范：" + entity.layerName,
                            entity.entityType + " 实体应放在 TEXT-*、TITLE、DIM-* 或 A-* 图层，当前位于 " + entity.layerName + "。",
                            entity.layerName, entity.id, "建议将说明文字、批注或标注文字移动到 TEXT-*、TITLE、DIM-* 或 A-* 图层。"));
        }

        private boolean invalidTextLayer(ParsedEntity entity) {
            if (!isType(entity, "TEXT") && !isType(entity, "MTEXT")) {
                return false;
            }
            String layer = entity.layerName == null ? "" : entity.layerName.toUpperCase(Locale.ROOT);
            return !(layer.startsWith("TEXT-") || layer.startsWith("TITLE") || layer.startsWith("DIM-") || layer.startsWith("A-"));
        }
    }

    @Rule(name = "符号块图层规范检查", priority = 13)
    public static class SymbolLayerRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "SYMBOL_LAYER_STANDARD")
                    && context(facts).entities().stream().anyMatch(this::invalidSymbolLayer);
        }

        @Action
        public void then(Facts facts) {
            context(facts).entities().stream()
                    .filter(this::invalidSymbolLayer)
                    .forEach(entity -> add(facts, "SYMBOL_LAYER_STANDARD", "符号块图层不规范：" + entity.blockName,
                            "符号块 " + entity.blockName + " 应放在 SYM-* 图层，当前位于 " + entity.layerName + "。",
                            entity.layerName, entity.id, "建议将焊接符号、剖面标记等符号块移动到 SYM-* 专用图层。"));
        }

        private boolean invalidSymbolLayer(ParsedEntity entity) {
            if (!isType(entity, "INSERT") || !looksLikeSymbolBlock(entity.blockName)) {
                return false;
            }
            String layer = entity.layerName == null ? "" : entity.layerName.toUpperCase(Locale.ROOT);
            return !layer.startsWith("SYM-");
        }

        private boolean looksLikeSymbolBlock(String blockName) {
            String name = blockName == null ? "" : blockName.toUpperCase(Locale.ROOT);
            return SYMBOL_BLOCK_TOKENS.stream().anyMatch(name::contains);
        }
    }

    @Rule(name = "焊接符号编码完整性检查", priority = 14)
    public static class WeldSymbolCodeRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "WELD_SYMBOL_CODE_REQUIRED")
                    && !missingCodes(facts).isEmpty();
        }

        @Action
        public void then(Facts facts) {
            missingCodes(facts).forEach(entity ->
                    add(facts, "WELD_SYMBOL_CODE_REQUIRED", "焊接符号缺少焊接编码",
                            "检测到 WELD_SYMBOL 块，但未解析到属于该块参照的非空 WELD_CODE 属性证据。",
                            entity.layerName, entity.id,
                            "请在焊接符号块中补充 WELD_CODE 属性，并填写可追溯的焊接类型或工艺编码。")
            );
        }

        private List<ParsedEntity> missingCodes(Facts facts) {
            return blockReferencesMissingOwnedAttributes(facts, "WELD_SYMBOL", WELD_CODE_TAGS);
        }
    }

    @Rule(name = "剖面标记编号完整性检查", priority = 15)
    public static class SectionMarkIdentityRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "SECTION_MARK_ID_REQUIRED")
                    && !missingIdentifiers(facts).isEmpty();
        }

        @Action
        public void then(Facts facts) {
            missingIdentifiers(facts).forEach(entity ->
                    add(facts, "SECTION_MARK_ID_REQUIRED", "剖面标记缺少剖面编号",
                            "检测到 SECTION_MARK 块，但未解析到属于该块参照的非空剖面标识属性。",
                            entity.layerName, entity.id,
                            "请在剖面标记块中补充 SEC_ID、SECTION_ID、SEC_NO 或 SECTION_NO 属性，并填写可追溯的剖面编号。")
            );
        }

        private List<ParsedEntity> missingIdentifiers(Facts facts) {
            return blockReferencesMissingOwnedAttributes(facts, "SECTION_MARK", SECTION_ID_TAGS);
        }
    }

    @Rule(name = "OCR占位文本检查", priority = 16)
    public static class OcrPlaceholderTextRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "OCR_PLACEHOLDER_TEXT")
                    && versionEvidences(facts, EvidenceType.OCR_TEXT).stream().anyMatch(this::hasPlaceholder);
        }

        @Action
        public void then(Facts facts) {
            versionEvidences(facts, EvidenceType.OCR_TEXT).stream()
                    .filter(this::hasPlaceholder)
                    .forEach(evidence -> {
                        String text = payloadString(evidence, "text");
                        add(facts, "OCR_PLACEHOLDER_TEXT", "OCR识别到未完成占位文本",
                                "OCR文字证据包含占位内容：" + text,
                                "", "", "请结合图纸截图位置复核该文字，并在提交审查前替换为正式设计说明。", evidence);
                    });
        }

        private boolean hasPlaceholder(ReviewEvidence evidence) {
            return hasPlaceholderText(payloadString(evidence, "text"));
        }
    }

    @Rule(name = "YOLO标题栏与CAD结构化解析交叉校验", priority = 17)
    public static class YoloTitleBlockCrossCheckRule extends BaseReviewRule {
        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "YOLO_TITLE_BLOCK_CAD_MISSING")
                    && !hasTitleBlock(facts)
                    && hasYoloClass(facts, "title_block");
        }

        @Action
        public void then(Facts facts) {
            yoloClassEvidences(facts, "title_block").forEach(evidence ->
                    add(facts, "YOLO_TITLE_BLOCK_CAD_MISSING", "视觉识别到标题栏但CAD解析未提取标题栏块",
                            "YOLO视觉证据识别到 title_block，但CAD结构化解析摘要中未发现标题栏块，可能存在块命名不规范、导出方式异常或解析遗漏。",
                            "", "", "请复核标题栏块命名和DXF导出方式，必要时补充标准标题栏块或调整解析适配。", evidence)
            );
        }
    }

    @Rule(name = "管路穿舱开孔加强证据检查", priority = 18)
    public static class PenetrationReinforcementRule extends BaseReviewRule {
        private static final double GEOMETRY_EPSILON = 1e-6;

        @Condition
        public boolean when(Facts facts) {
            return enabled(facts, "PENETRATION_REINFORCEMENT_REQUIRED")
                    && !unmatchedPenetrations(facts).isEmpty();
        }

        @Action
        public void then(Facts facts) {
            unmatchedPenetrations(facts).forEach(penetration ->
                    add(facts, "PENETRATION_REINFORCEMENT_REQUIRED", "管路穿舱开孔缺少加强圈证据",
                            "检测到管路/舱壁开孔实体，但未找到与该开孔空间关联的 REINF-* 加强圈或补强板 CAD 证据。",
                            penetration.layerName, penetration.id,
                            "请复核该开孔周边是否已有加强圈、补强板或等效结构说明，并在图纸中使用 REINF-* 图层表达。")
            );
        }

        private List<ParsedEntity> unmatchedPenetrations(Facts facts) {
            List<ParsedEntity> penetrations = context(facts).entities().stream()
                    .filter(this::isPenetration)
                    .toList();
            if (penetrations.isEmpty()) {
                return List.of();
            }

            List<ParsedEntity> reinforcements = context(facts).entities().stream()
                    .filter(this::isReinforcement)
                    .toList();
            if (reinforcements.isEmpty()) {
                List<ParsedEntity> reliablePenetrations = penetrations.stream()
                        .filter(entity -> geometry(entity).reliable())
                        .toList();
                return reliablePenetrations.isEmpty()
                        ? List.of(penetrations.get(0))
                        : reliablePenetrations;
            }

            List<EntityGeometry> reinforcementGeometries = reinforcements.stream()
                    .map(this::geometry)
                    .filter(EntityGeometry::reliable)
                    .toList();
            if (reinforcementGeometries.isEmpty()) {
                return List.of();
            }

            List<ParsedEntity> unmatched = new ArrayList<>();
            for (ParsedEntity penetration : penetrations) {
                EntityGeometry penetrationGeometry = geometry(penetration);
                if (!penetrationGeometry.reliable()) {
                    continue;
                }
                boolean matched = reinforcementGeometries.stream()
                        .anyMatch(reinforcement -> matches(penetrationGeometry, reinforcement));
                if (!matched) {
                    unmatched.add(penetration);
                }
            }
            return unmatched;
        }

        private boolean matches(EntityGeometry penetration, EntityGeometry reinforcement) {
            if (penetration.center() != null
                    && penetration.radius() != null
                    && reinforcement.center() != null
                    && reinforcement.radius() != null) {
                double centerTolerance = Math.max(0.5, penetration.radius() * 0.10);
                double centerDistance = Math.hypot(
                        penetration.center().x() - reinforcement.center().x(),
                        penetration.center().y() - reinforcement.center().y()
                );
                if (centerDistance <= centerTolerance
                        && reinforcement.radius() > penetration.radius() + GEOMETRY_EPSILON) {
                    return true;
                }
            }
            return encloses(penetration.bounds(), reinforcement.bounds());
        }

        private boolean encloses(GeometryBounds penetration, GeometryBounds reinforcement) {
            if (penetration == null || reinforcement == null) {
                return false;
            }
            return reinforcement.minX() < penetration.minX() - GEOMETRY_EPSILON
                    && reinforcement.minY() < penetration.minY() - GEOMETRY_EPSILON
                    && reinforcement.maxX() > penetration.maxX() + GEOMETRY_EPSILON
                    && reinforcement.maxY() > penetration.maxY() + GEOMETRY_EPSILON;
        }

        @SuppressWarnings("unchecked")
        private EntityGeometry geometry(ParsedEntity entity) {
            Map<String, Object> geometry = Map.of();
            if (entity.rawJson != null && !entity.rawJson.isBlank()) {
                try {
                    Map<String, Object> raw = MAPPER.readValue(entity.rawJson, Map.class);
                    Object value = raw.get("geometry");
                    if (value instanceof Map<?, ?> map) {
                        geometry = (Map<String, Object>) map;
                    }
                } catch (JsonProcessingException ignored) {
                    geometry = Map.of();
                }
            }

            GeometryPoint center = point(geometry.get("center"));
            if (center == null && entity.x != null && entity.y != null) {
                center = new GeometryPoint(entity.x, entity.y);
            }
            Double radius = number(geometry.get("radius"));
            GeometryBounds bounds = bounds(geometry.get("bounds"));
            if (bounds == null && center != null && radius != null && radius > 0) {
                bounds = new GeometryBounds(
                        center.x() - radius,
                        center.y() - radius,
                        center.x() + radius,
                        center.y() + radius
                );
            }
            return new EntityGeometry(center, positive(radius), bounds);
        }

        private GeometryPoint point(Object value) {
            if (!(value instanceof List<?> coordinates) || coordinates.size() < 2) {
                return null;
            }
            Double x = number(coordinates.get(0));
            Double y = number(coordinates.get(1));
            return x == null || y == null ? null : new GeometryPoint(x, y);
        }

        private GeometryBounds bounds(Object value) {
            if (!(value instanceof Map<?, ?> map)) {
                return null;
            }
            Double minX = number(map.get("minX"));
            Double minY = number(map.get("minY"));
            Double maxX = number(map.get("maxX"));
            Double maxY = number(map.get("maxY"));
            if (minX == null || minY == null || maxX == null || maxY == null) {
                return null;
            }
            double normalizedMinX = Math.min(minX, maxX);
            double normalizedMinY = Math.min(minY, maxY);
            double normalizedMaxX = Math.max(minX, maxX);
            double normalizedMaxY = Math.max(minY, maxY);
            if (normalizedMaxX - normalizedMinX <= GEOMETRY_EPSILON
                    || normalizedMaxY - normalizedMinY <= GEOMETRY_EPSILON) {
                return null;
            }
            return new GeometryBounds(normalizedMinX, normalizedMinY, normalizedMaxX, normalizedMaxY);
        }

        private Double number(Object value) {
            return value instanceof Number number ? number.doubleValue() : null;
        }

        private Double positive(Double value) {
            return value != null && value > GEOMETRY_EPSILON ? value : null;
        }

        private boolean isPenetration(ParsedEntity entity) {
            return layerContains(entity, "PIPE-PENETRATION") || layerContains(entity, "PENETRATION");
        }

        private boolean isReinforcement(ParsedEntity entity) {
            String layer = entity.layerName == null ? "" : entity.layerName.toUpperCase(Locale.ROOT);
            return layer.startsWith("REINF-") || layer.contains("DOUBLER");
        }

        private boolean layerContains(ParsedEntity entity, String token) {
            return entity.layerName != null && entity.layerName.toUpperCase(Locale.ROOT).contains(token);
        }

        private record GeometryPoint(double x, double y) {
        }

        private record GeometryBounds(double minX, double minY, double maxX, double maxY) {
        }

        private record EntityGeometry(GeometryPoint center, Double radius, GeometryBounds bounds) {
            private boolean reliable() {
                return bounds != null || (center != null && radius != null);
            }
        }
    }
}

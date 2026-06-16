package com.shipcad.review.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.shipcad.review.domain.AppUser;
import com.shipcad.review.domain.Drawing;
import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.domain.Project;
import com.shipcad.review.domain.ReviewEvidence;
import com.shipcad.review.domain.ReviewTaskStep;
import com.shipcad.review.domain.ReviewTask;
import com.shipcad.review.domain.UserRole;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import com.shipcad.review.repo.DrawingRepository;
import com.shipcad.review.repo.DrawingVersionRepository;
import com.shipcad.review.repo.KnowledgeClauseRepository;
import com.shipcad.review.repo.ParsedEntityRepository;
import com.shipcad.review.repo.ProjectRepository;
import com.shipcad.review.repo.RemediationRecordRepository;
import com.shipcad.review.repo.ReportDocumentRepository;
import com.shipcad.review.repo.ReviewEvidenceRepository;
import com.shipcad.review.repo.ReviewIssueRepository;
import com.shipcad.review.repo.ReviewRuleRepository;
import com.shipcad.review.repo.ReviewTaskRepository;
import com.shipcad.review.repo.ReviewTaskStepRepository;
import com.shipcad.review.storage.LocalObjectStorageService;
import com.shipcad.review.storage.ObjectStorageService;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.ArgumentCaptor;

class ReviewPlatformServiceTest {
    @Test
    void importDemoSampleCreatesTwoUploadedVersionsAndQueuesTwoReviews(@TempDir Path storageRoot) throws Exception {
        ProjectAccessService access = mock(ProjectAccessService.class);
        ReviewTaskRepository tasks = mock(ReviewTaskRepository.class);
        ReviewTaskQueue queue = mock(ReviewTaskQueue.class);
        AuditService audit = mock(AuditService.class);
        ObjectStorageService storage = new LocalObjectStorageService(storageRoot.toString());
        ReviewPlatformService service = service(access, tasks, queue, audit, storage);
        AppUser actor = actor();
        when(access.requireProject(eq(actor), anyString())).thenAnswer(invocation -> {
            Project project = new Project();
            project.id = invocation.getArgument(1);
            return project;
        });
        when(access.requireDrawing(eq(actor), anyString())).thenAnswer(invocation -> {
            Drawing drawing = new Drawing();
            drawing.id = invocation.getArgument(1);
            return drawing;
        });
        when(access.requireVersion(eq(actor), anyString())).thenAnswer(invocation -> {
            DrawingVersion version = new DrawingVersion();
            version.id = invocation.getArgument(1);
            return version;
        });

        var response = service.importDemoSample(actor);

        assertThat(response.project().name).isEqualTo("演示审图项目");
        assertThat(response.drawing().drawingNo).isEqualTo("DEMO-HULL-SECTION-001");
        assertThat(response.leftVersion().versionNo).isEqualTo("V1");
        assertThat(response.leftVersion().fileName).isEqualTo("invalid_ship_section.dxf");
        assertThat(response.rightVersion().versionNo).isEqualTo("V2");
        assertThat(response.rightVersion().fileName).isEqualTo("valid_ship_section.dxf");
        assertThat(response.leftVersion().fileSha256).isNotBlank();
        assertThat(response.rightVersion().fileSha256).isNotBlank();
        assertThat(Files.isRegularFile(Path.of(response.leftVersion().filePath))).isTrue();
        assertThat(Files.isRegularFile(Path.of(response.rightVersion().filePath))).isTrue();
        assertThat(response.leftTask().versionId).isEqualTo(response.leftVersion().id);
        assertThat(response.rightTask().versionId).isEqualTo(response.rightVersion().id);
        verify(queue).enqueue(response.leftTask().id, actor.username);
        verify(queue).enqueue(response.rightTask().id, actor.username);
    }

    @Test
    void retryReviewTaskRejectsNonFailedTasks() {
        ProjectAccessService access = mock(ProjectAccessService.class);
        ReviewTaskRepository tasks = mock(ReviewTaskRepository.class);
        ReviewTaskQueue queue = mock(ReviewTaskQueue.class);
        AuditService audit = mock(AuditService.class);
        ReviewPlatformService service = service(access, tasks, queue, audit);
        AppUser actor = actor();
        ReviewTask finished = task("task_done", "version_1", "FINISHED");
        when(access.requireTask(actor, "task_done")).thenReturn(finished);

        assertThatThrownBy(() -> service.retryReviewTask("task_done", actor))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("FAILED");

        verify(tasks, never()).save(any());
        verify(queue, never()).enqueue(anyString(), anyString());
        verify(audit, never()).record(eq(actor.username), eq("REVIEW_RETRY"), anyString(), anyString(), any());
    }

    @Test
    void retryReviewTaskCreatesNewQueuedTaskWithOriginalOptions() {
        ProjectAccessService access = mock(ProjectAccessService.class);
        ReviewTaskRepository tasks = mock(ReviewTaskRepository.class);
        ReviewTaskQueue queue = mock(ReviewTaskQueue.class);
        AuditService audit = mock(AuditService.class);
        ReviewPlatformService service = service(access, tasks, queue, audit);
        AppUser actor = actor();
        ReviewTask failed = task("task_old", "version_1", "FAILED");
        failed.autoVision = true;
        failed.autoOcr = false;
        failed.forceRender = true;
        failed.visionConfidence = 0.42;
        failed.ocrConfidence = null;
        when(access.requireTask(actor, "task_old")).thenReturn(failed);
        when(access.requireVersion(actor, "version_1")).thenReturn(new DrawingVersion());

        ReviewTask retry = service.retryReviewTask("task_old", actor);

        ArgumentCaptor<ReviewTask> taskCaptor = ArgumentCaptor.forClass(ReviewTask.class);
        verify(tasks).save(taskCaptor.capture());
        ReviewTask saved = taskCaptor.getValue();
        assertThat(retry).isSameAs(saved);
        assertThat(saved.id).startsWith("task_").isNotEqualTo("task_old");
        assertThat(saved.versionId).isEqualTo("version_1");
        assertThat(saved.status).isEqualTo("PENDING");
        assertThat(saved.stage).isEqualTo("QUEUED");
        assertThat(saved.autoVision).isTrue();
        assertThat(saved.autoOcr).isFalse();
        assertThat(saved.forceRender).isTrue();
        assertThat(saved.visionConfidence).isEqualTo(0.42);
        assertThat(saved.ocrConfidence).isEqualTo(0.5);
        assertThat(saved.errorMessage).isEmpty();

        verify(queue).enqueue(saved.id, actor.username);
        verify(audit).record(eq(actor.username), eq("REVIEW_QUEUED"), eq("task"), eq(saved.id), any());
        ArgumentCaptor<Object> detailCaptor = ArgumentCaptor.forClass(Object.class);
        verify(audit).record(eq(actor.username), eq("REVIEW_RETRY"), eq("task"), eq(saved.id), detailCaptor.capture());
        assertThat(detailCaptor.getValue()).isInstanceOf(Map.class);
        Map<?, ?> detail = (Map<?, ?>) detailCaptor.getValue();
        assertThat(detail.get("sourceTaskId")).isEqualTo("task_old");
        assertThat(detail.get("versionId")).isEqualTo("version_1");
    }

    @Test
    void runQueuedReviewTaskPassesPreviousVersionContextToRules() {
        ProjectAccessService access = mock(ProjectAccessService.class);
        ReviewTaskRepository tasks = mock(ReviewTaskRepository.class);
        ReviewTaskStepRepository taskSteps = mock(ReviewTaskStepRepository.class);
        DrawingVersionRepository versions = mock(DrawingVersionRepository.class);
        ParsedEntityRepository entities = mock(ParsedEntityRepository.class);
        ReviewEvidenceRepository evidences = mock(ReviewEvidenceRepository.class);
        ReviewRuleRepository rules = mock(ReviewRuleRepository.class);
        KnowledgeClauseRepository clauses = mock(KnowledgeClauseRepository.class);
        RuleEngine ruleEngine = mock(RuleEngine.class);
        PreviousVersionReviewContextService previousContexts = mock(PreviousVersionReviewContextService.class);
        ReviewPlatformService service = service(
                access,
                tasks,
                taskSteps,
                versions,
                entities,
                evidences,
                rules,
                clauses,
                ruleEngine,
                previousContexts
        );
        ReviewTask task = task("task_v2", "version_v2", "PENDING");
        task.autoVision = false;
        task.autoOcr = false;
        DrawingVersion current = parsedVersion("version_v2", "drawing_1", "V2", "2026-06-12T02:00:00Z");
        DrawingVersion previousVersion = parsedVersion("version_v1", "drawing_1", "V1", "2026-06-12T01:00:00Z");
        PreviousVersionReviewContext previous = new PreviousVersionReviewContext(
                previousVersion,
                summary(),
                List.of(entity("old_line"))
        );
        List<ParsedEntity> parsedEntities = List.of(entity("new_line"));
        List<ReviewEvidence> versionEvidences = List.of();

        when(tasks.findById("task_v2")).thenReturn(Optional.of(task));
        when(versions.findById("version_v2")).thenReturn(Optional.of(current));
        when(taskSteps.save(any(ReviewTaskStep.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(entities.findByVersionId("version_v2")).thenReturn(parsedEntities);
        when(evidences.findByVersionId("version_v2")).thenReturn(versionEvidences);
        when(rules.findByEnabledTrue()).thenReturn(List.of());
        when(clauses.findAll()).thenReturn(List.of());
        when(previousContexts.resolve(current)).thenReturn(Optional.of(previous));
        when(ruleEngine.run(
                eq("task_v2"),
                same(current),
                any(WorkerSummary.class),
                eq(parsedEntities),
                eq(List.of()),
                eq(List.of()),
                eq(versionEvidences),
                same(previous)
        )).thenReturn(List.of());

        service.runQueuedReviewTask("task_v2", "admin");

        verify(previousContexts).resolve(same(current));
        verify(ruleEngine).run(
                eq("task_v2"),
                same(current),
                any(WorkerSummary.class),
                eq(parsedEntities),
                eq(List.of()),
                eq(List.of()),
                eq(versionEvidences),
                same(previous)
        );
        ArgumentCaptor<ReviewTaskStep> stepCaptor = ArgumentCaptor.forClass(ReviewTaskStep.class);
        verify(taskSteps, atLeastOnce()).save(stepCaptor.capture());
        ReviewTaskStep ruleStep = stepCaptor.getAllValues().stream()
                .filter(step -> "RULES".equals(step.stepCode))
                .filter(step -> "SUCCESS".equals(step.status))
                .findFirst()
                .orElseThrow();
        assertThat(ruleStep.detailJson).contains("\"previousVersionId\":\"version_v1\"");
    }

    private ReviewPlatformService service(
            ProjectAccessService access,
            ReviewTaskRepository tasks,
            ReviewTaskQueue queue,
            AuditService audit
    ) {
        return service(access, tasks, queue, audit, mock(ObjectStorageService.class));
    }

    private ReviewPlatformService service(
            ProjectAccessService access,
            ReviewTaskRepository tasks,
            ReviewTaskQueue queue,
            AuditService audit,
            ObjectStorageService objectStorage
    ) {
        return new ReviewPlatformService(
                mock(ProjectRepository.class),
                mock(DrawingRepository.class),
                mock(DrawingVersionRepository.class),
                mock(ParsedEntityRepository.class),
                mock(ReviewRuleRepository.class),
                tasks,
                mock(ReviewTaskStepRepository.class),
                mock(ReviewIssueRepository.class),
                mock(ReviewEvidenceRepository.class),
                mock(KnowledgeClauseRepository.class),
                mock(RemediationRecordRepository.class),
                mock(ReportDocumentRepository.class),
                mock(CadWorkerClient.class),
                mock(VisionWorkerClient.class),
                mock(OcrWorkerClient.class),
                mock(RuleEngine.class),
                mock(ReviewReportBuilder.class),
                mock(VersionCompareService.class),
                mock(AiGateway.class),
                access,
                audit,
                new ObjectMapper(),
                queue,
                objectStorage,
                mock(PreviousVersionReviewContextService.class)
        );
    }

    private ReviewPlatformService service(
            ProjectAccessService access,
            ReviewTaskRepository tasks,
            ReviewTaskStepRepository taskSteps,
            DrawingVersionRepository versions,
            ParsedEntityRepository entities,
            ReviewEvidenceRepository evidences,
            ReviewRuleRepository rules,
            KnowledgeClauseRepository clauses,
            RuleEngine ruleEngine,
            PreviousVersionReviewContextService previousContexts
    ) {
        return new ReviewPlatformService(
                mock(ProjectRepository.class),
                mock(DrawingRepository.class),
                versions,
                entities,
                rules,
                tasks,
                taskSteps,
                mock(ReviewIssueRepository.class),
                evidences,
                clauses,
                mock(RemediationRecordRepository.class),
                mock(ReportDocumentRepository.class),
                mock(CadWorkerClient.class),
                mock(VisionWorkerClient.class),
                mock(OcrWorkerClient.class),
                ruleEngine,
                mock(ReviewReportBuilder.class),
                mock(VersionCompareService.class),
                mock(AiGateway.class),
                access,
                mock(AuditService.class),
                new ObjectMapper(),
                mock(ReviewTaskQueue.class),
                mock(ObjectStorageService.class),
                previousContexts
        );
    }

    private AppUser actor() {
        AppUser actor = new AppUser();
        actor.id = "user_admin";
        actor.username = "admin";
        actor.role = UserRole.ADMIN;
        actor.enabled = true;
        return actor;
    }

    private ReviewTask task(String id, String versionId, String status) {
        ReviewTask task = new ReviewTask();
        task.id = id;
        task.versionId = versionId;
        task.status = status;
        return task;
    }

    private DrawingVersion parsedVersion(String id, String drawingId, String versionNo, String uploadedAt) {
        DrawingVersion version = new DrawingVersion();
        version.id = id;
        version.drawingId = drawingId;
        version.versionNo = versionNo;
        version.uploadedAt = Instant.parse(uploadedAt);
        version.parseStatus = "SUCCESS";
        version.parseSummaryJson = """
                {"entityCount":1,"typeCounts":{"LINE":1},"layerCounts":{"S-HULL":1},
                 "layers":["S-HULL"],"emptyLayers":[],"texts":[],"blocks":[],"bounds":{},
                 "parser":"ezdxf","ezdxfVersion":"1.4.4"}
                """;
        return version;
    }

    private WorkerSummary summary() {
        return new WorkerSummary(
                1,
                Map.of("LINE", 1),
                Map.of("S-HULL", 1),
                List.of("S-HULL"),
                List.of(),
                List.of(),
                List.of(),
                Map.of(),
                "ezdxf",
                "1.4.4"
        );
    }

    private ParsedEntity entity(String id) {
        ParsedEntity entity = new ParsedEntity();
        entity.id = id;
        entity.entityType = "LINE";
        entity.layerName = "S-HULL";
        entity.rawJson = "{\"geometry\":{\"start\":[0,0],\"end\":[10,0]}}";
        return entity;
    }
}

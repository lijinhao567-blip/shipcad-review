package com.shipcad.review.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.shipcad.review.domain.AppUser;
import com.shipcad.review.domain.Drawing;
import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.Permission;
import com.shipcad.review.domain.Project;
import com.shipcad.review.domain.ReviewTask;
import com.shipcad.review.dto.ApiDtos.DemoImportResponse;
import com.shipcad.review.service.AuthService;
import com.shipcad.review.service.AuthorizationService;
import com.shipcad.review.service.ReviewPlatformService;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class DemoControllerTest {
    @Test
    void importSampleRequiresMainFlowPermissionsAndReturnsCreatedContext() throws Exception {
        AuthService auth = mock(AuthService.class);
        ReviewPlatformService platform = mock(ReviewPlatformService.class);
        AuthorizationService access = mock(AuthorizationService.class);
        DemoController controller = new DemoController(auth, platform, access);
        AppUser actor = new AppUser();
        Project project = project();
        Drawing drawing = drawing(project.id);
        DrawingVersion leftVersion = version("version_v1", drawing.id, "V1");
        DrawingVersion rightVersion = version("version_v2", drawing.id, "V2");
        ReviewTask leftTask = task("task_v1", leftVersion.id);
        ReviewTask rightTask = task("task_v2", rightVersion.id);
        DemoImportResponse response = new DemoImportResponse(
                project,
                drawing,
                leftVersion,
                rightVersion,
                leftTask,
                rightTask,
                "演示样例已导入"
        );

        when(auth.requireUser("Bearer token")).thenReturn(actor);
        when(platform.importDemoSample(actor)).thenReturn(response);

        DemoImportResponse result = controller.importSample("Bearer token");

        assertThat(result).isSameAs(response);
        assertThat(result.project().id).isEqualTo("project_demo");
        assertThat(result.leftVersion().versionNo).isEqualTo("V1");
        assertThat(result.rightVersion().versionNo).isEqualTo("V2");
        assertThat(result.leftTask().versionId).isEqualTo("version_v1");
        assertThat(result.rightTask().versionId).isEqualTo("version_v2");
        InOrder ordered = inOrder(access, platform);
        ordered.verify(access).require(actor, Permission.PROJECT_WRITE);
        ordered.verify(access).require(actor, Permission.VERSION_UPLOAD);
        ordered.verify(access).require(actor, Permission.REVIEW_EXECUTE);
        ordered.verify(platform).importDemoSample(actor);
    }

    private Project project() {
        Project project = new Project();
        project.id = "project_demo";
        project.name = "演示审图项目";
        return project;
    }

    private Drawing drawing(String projectId) {
        Drawing drawing = new Drawing();
        drawing.id = "drawing_demo";
        drawing.projectId = projectId;
        drawing.drawingNo = "DEMO-HULL-SECTION-001";
        return drawing;
    }

    private DrawingVersion version(String id, String drawingId, String versionNo) {
        DrawingVersion version = new DrawingVersion();
        version.id = id;
        version.drawingId = drawingId;
        version.versionNo = versionNo;
        return version;
    }

    private ReviewTask task(String id, String versionId) {
        ReviewTask task = new ReviewTask();
        task.id = id;
        task.versionId = versionId;
        task.status = "PENDING";
        return task;
    }
}

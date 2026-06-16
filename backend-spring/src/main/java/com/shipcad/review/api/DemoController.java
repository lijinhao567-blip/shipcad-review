package com.shipcad.review.api;

import com.shipcad.review.domain.Permission;
import com.shipcad.review.dto.ApiDtos.DemoImportResponse;
import com.shipcad.review.service.AuthService;
import com.shipcad.review.service.AuthorizationService;
import com.shipcad.review.service.ReviewPlatformService;
import java.io.IOException;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/demo")
public class DemoController extends BaseController {
    private final ReviewPlatformService platform;
    private final AuthorizationService access;

    public DemoController(AuthService auth, ReviewPlatformService platform, AuthorizationService access) {
        super(auth);
        this.platform = platform;
        this.access = access;
    }

    @PostMapping("/import-sample")
    public DemoImportResponse importSample(@RequestHeader("Authorization") String authorization) throws IOException {
        var actor = user(authorization);
        access.require(actor, Permission.PROJECT_WRITE);
        access.require(actor, Permission.VERSION_UPLOAD);
        access.require(actor, Permission.REVIEW_EXECUTE);
        return platform.importDemoSample(actor);
    }
}

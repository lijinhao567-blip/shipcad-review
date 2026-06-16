package com.shipcad.review.service;

import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import java.util.List;

public record PreviousVersionReviewContext(
        DrawingVersion version,
        WorkerSummary summary,
        List<ParsedEntity> entities
) {
}

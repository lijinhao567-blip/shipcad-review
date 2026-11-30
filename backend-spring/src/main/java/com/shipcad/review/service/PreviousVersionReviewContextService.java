package com.shipcad.review.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.dto.ApiDtos.WorkerSummary;
import com.shipcad.review.repo.DrawingVersionRepository;
import com.shipcad.review.repo.ParsedEntityRepository;
import java.util.Comparator;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class PreviousVersionReviewContextService {
    private final DrawingVersionRepository versions;
    private final ParsedEntityRepository entities;
    private final ObjectMapper objectMapper;

    public PreviousVersionReviewContextService(
            DrawingVersionRepository versions,
            ParsedEntityRepository entities,
            ObjectMapper objectMapper
    ) {
        this.versions = versions;
        this.entities = entities;
        this.objectMapper = objectMapper;
    }

    public Optional<PreviousVersionReviewContext> resolve(DrawingVersion current) {
        if (current == null || current.id == null || current.drawingId == null || current.uploadedAt == null) {
            return Optional.empty();
        }
        return versions.findByDrawingId(current.drawingId).stream()
                .filter(candidate -> candidate.id != null && !current.id.equals(candidate.id))
                .filter(candidate -> "SUCCESS".equalsIgnoreCase(candidate.parseStatus))
                .filter(candidate -> candidate.uploadedAt != null && candidate.uploadedAt.isBefore(current.uploadedAt))
                .max(Comparator.comparing(candidate -> candidate.uploadedAt))
                .map(candidate -> new PreviousVersionReviewContext(
                        candidate,
                        summary(candidate),
                        entities.findByVersionId(candidate.id)
                ));
    }

    private WorkerSummary summary(DrawingVersion version) {
        try {
            return objectMapper.readValue(version.parseSummaryJson, WorkerSummary.class);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Previous version parse summary is invalid: " + version.id, exception);
        }
    }
}

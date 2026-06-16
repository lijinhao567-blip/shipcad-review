package com.shipcad.review.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.shipcad.review.domain.DrawingVersion;
import com.shipcad.review.domain.ParsedEntity;
import com.shipcad.review.repo.DrawingVersionRepository;
import com.shipcad.review.repo.ParsedEntityRepository;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class PreviousVersionReviewContextServiceTest {
    private final DrawingVersionRepository versions = mock(DrawingVersionRepository.class);
    private final ParsedEntityRepository entities = mock(ParsedEntityRepository.class);
    private final PreviousVersionReviewContextService service =
            new PreviousVersionReviewContextService(versions, entities, new ObjectMapper());

    @Test
    void selectsLatestOlderSuccessfulVersion() {
        DrawingVersion current = version("current", "drawing_1", "V3", instant("2026-06-12T03:00:00Z"), "SUCCESS");
        DrawingVersion failed = version("failed", "drawing_1", "V2", instant("2026-06-12T02:00:00Z"), "FAILED");
        DrawingVersion previous = version("previous", "drawing_1", "V1", instant("2026-06-12T01:00:00Z"), "SUCCESS");
        when(versions.findByDrawingId("drawing_1")).thenReturn(List.of(current, failed, previous));
        when(entities.findByVersionId("previous")).thenReturn(List.of(entity("old_line")));

        PreviousVersionReviewContext result = service.resolve(current).orElseThrow();

        assertThat(result.version().id).isEqualTo("previous");
        assertThat(result.summary().entityCount()).isEqualTo(1);
        assertThat(result.entities()).extracting(entity -> entity.id).containsExactly("old_line");
    }

    @Test
    void returnsEmptyForFirstSuccessfulVersion() {
        DrawingVersion current = version("current", "drawing_1", "V1", instant("2026-06-12T01:00:00Z"), "SUCCESS");
        when(versions.findByDrawingId("drawing_1")).thenReturn(List.of(current));

        assertThat(service.resolve(current)).isEmpty();
    }

    private Instant instant(String value) {
        return Instant.parse(value);
    }

    private DrawingVersion version(
            String id,
            String drawingId,
            String versionNo,
            Instant uploadedAt,
            String parseStatus
    ) {
        DrawingVersion version = new DrawingVersion();
        version.id = id;
        version.drawingId = drawingId;
        version.versionNo = versionNo;
        version.uploadedAt = uploadedAt;
        version.parseStatus = parseStatus;
        version.parseSummaryJson = """
                {"entityCount":1,"typeCounts":{"LINE":1},"layerCounts":{"S-HULL":1},
                 "layers":["S-HULL"],"emptyLayers":[],"texts":[],"blocks":[],"bounds":{},
                 "parser":"ezdxf","ezdxfVersion":"1.4.4"}
                """;
        return version;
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

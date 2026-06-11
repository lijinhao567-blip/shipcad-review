package com.shipcad.review.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CadWorkerClientTest {
    @TempDir
    Path tempDir;

    private HttpServer server;

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void parsesStructuredWorkerErrorWithoutLeakingResponseDetails() throws Exception {
        String body = """
                {
                  "detail": {
                    "code": "CAD_DXF_INVALID",
                    "message": "DXF 文件结构无效或已损坏",
                    "operation": "parse",
                    "format": "dxf"
                  }
                }
                """;
        CadWorkerClient client = clientReturning(422, "application/json", body);
        Path drawing = Files.writeString(tempDir.resolve("broken.dxf"), "not a dxf");

        assertThatThrownBy(() -> client.parse(drawing))
                .isInstanceOfSatisfying(CadWorkerException.class, exception -> {
                    assertThat(exception.code()).isEqualTo("CAD_DXF_INVALID");
                    assertThat(exception.statusCode()).isEqualTo(422);
                    assertThat(exception.getMessage()).isEqualTo("CAD_DXF_INVALID: DXF 文件结构无效或已损坏");
                    assertThat(exception.getMessage()).doesNotContain("operation", "format");
                });
    }

    @Test
    void fallsBackSafelyWhenWorkerErrorIsNotJson() throws Exception {
        String leakedBody = "internal failure at C:\\secret\\worker\\drawing.dxf";
        CadWorkerClient client = clientReturning(500, "text/plain", leakedBody);
        Path drawing = Files.writeString(tempDir.resolve("broken.dxf"), "not a dxf");

        assertThatThrownBy(() -> client.parse(drawing))
                .isInstanceOfSatisfying(CadWorkerException.class, exception -> {
                    assertThat(exception.code()).isEqualTo("CAD_WORKER_ERROR");
                    assertThat(exception.statusCode()).isEqualTo(500);
                    assertThat(exception.getMessage()).isEqualTo("CAD_WORKER_ERROR: CAD Worker 请求失败（HTTP 500）");
                    assertThat(exception.getMessage()).doesNotContain("secret", "drawing.dxf");
                });
    }

    @Test
    void parsesStructuredRenderError() throws Exception {
        String body = """
                {
                  "detail": {
                    "code": "CAD_DXF_RENDER_INVALID",
                    "message": "DXF 文件无法渲染，文件结构无效或已损坏",
                    "operation": "render",
                    "format": "dxf"
                  }
                }
                """;
        CadWorkerClient client = clientReturning(422, "application/json", body);
        Path drawing = Files.writeString(tempDir.resolve("broken.dxf"), "not a dxf");

        assertThatThrownBy(() -> client.render(drawing, 800, 600))
                .isInstanceOfSatisfying(CadWorkerException.class, exception -> {
                    assertThat(exception.code()).isEqualTo("CAD_DXF_RENDER_INVALID");
                    assertThat(exception.statusCode()).isEqualTo(422);
                    assertThat(exception.getMessage())
                            .isEqualTo("CAD_DXF_RENDER_INVALID: DXF 文件无法渲染，文件结构无效或已损坏");
                });
    }

    private CadWorkerClient clientReturning(int status, String contentType, String body) throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/parse", exchange -> respond(exchange, status, contentType, body));
        server.createContext("/render", exchange -> respond(exchange, status, contentType, body));
        server.start();
        return new CadWorkerClient("http://127.0.0.1:" + server.getAddress().getPort());
    }

    private void respond(HttpExchange exchange, int status, String contentType, String body) throws IOException {
        byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        exchange.getRequestBody().readAllBytes();
        exchange.getResponseHeaders().set("Content-Type", contentType);
        exchange.sendResponseHeaders(status, payload.length);
        exchange.getResponseBody().write(payload);
        exchange.close();
    }
}

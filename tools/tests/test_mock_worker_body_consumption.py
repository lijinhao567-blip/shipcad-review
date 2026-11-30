from __future__ import annotations

import io

from tools.e2e.run_golden_e2e import MockVisionHandler


class FakeHandler:
    def __init__(self, headers: dict[str, str], body: bytes) -> None:
        self.headers = headers
        self.rfile = io.BytesIO(body)


def test_mock_worker_consumes_chunked_request_body() -> None:
    body = b"4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n"
    handler = FakeHandler({"Transfer-Encoding": "chunked"}, body)

    MockVisionHandler.consume_body(handler)  # type: ignore[arg-type]

    assert handler.rfile.read() == b""

import json
import logging

from app.core.logging import JsonFormatter, TextFormatter
from app.core.request_context import request_id_ctx


def test_json_formatter_includes_service_request_id_and_extras() -> None:
    token = request_id_ctx.set("req-123456")
    try:
        record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello", None, None)
        record.duration_ms = 12.5
        payload = json.loads(JsonFormatter().format(record))
    finally:
        request_id_ctx.reset(token)

    assert payload["service"] == "quizcraft-api"
    assert payload["request_id"] == "req-123456"
    assert payload["message"] == "hello"
    assert payload["duration_ms"] == 12.5
    assert payload["level"] == "INFO"


def test_text_formatter_appends_extra_fields() -> None:
    record = logging.LogRecord(
        "app.access", logging.INFO, __file__, 1, "request_completed", None, None
    )
    record.status_code = 200
    record.path = "/api/v1/meta"
    line = TextFormatter("%(levelname)s [%(request_id)s] %(message)s").format(record)
    assert line == "INFO [-] request_completed status_code=200 path=/api/v1/meta"

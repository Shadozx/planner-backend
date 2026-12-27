import json
import logging
from datetime import datetime
from typing import Any

import pytest
import structlog

from app.core.config import get_settings
from app.core.logging_config import UVICORN_LOGGERS, setup_logging

ACCESS_LOGGER = "uvicorn.access"
EVENT = "task_created"
TASK_ID = "0199f3a2"
ERROR_MESSAGE = "connection refused"


def read_records(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().err.splitlines()]


class TestSetupLogging:
    def test_setup_logging_structlog_record_written_as_json_line(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        setup_logging(get_settings())

        structlog.get_logger().info(EVENT, task_id=TASK_ID)

        [record] = read_records(capsys)
        assert record["event"] == EVENT
        assert record["level"] == "info"
        assert record["task_id"] == TASK_ID
        assert datetime.fromisoformat(record["timestamp"]).tzinfo is not None

    def test_setup_logging_record_with_exc_info_has_traceback_text(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        setup_logging(get_settings())

        try:
            raise RuntimeError(ERROR_MESSAGE)
        except RuntimeError as exc:
            structlog.get_logger().error(EVENT, exc_info=exc)

        [record] = read_records(capsys)
        assert record["exception"].startswith("Traceback")
        assert ERROR_MESSAGE in record["exception"]

    @pytest.mark.parametrize("logger_name", UVICORN_LOGGERS)
    def test_setup_logging_uvicorn_record_written_once(
        self,
        logger_name: str,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # The state uvicorn leaves its loggers in before it starts the app
        uvicorn_logger = logging.getLogger(logger_name)
        monkeypatch.setattr(uvicorn_logger, "handlers", [logging.StreamHandler()])
        monkeypatch.setattr(uvicorn_logger, "propagate", False)
        setup_logging(get_settings())

        uvicorn_logger.info(EVENT)

        [record] = read_records(capsys)
        assert record["event"] == EVENT

    def test_setup_logging_disabled_access_log_writes_nothing(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The state uvicorn leaves the logger in when started with --no-access-log
        access_logger = logging.getLogger(ACCESS_LOGGER)
        monkeypatch.setattr(access_logger, "handlers", [])
        monkeypatch.setattr(access_logger, "propagate", False)
        setup_logging(get_settings())

        access_logger.info(EVENT)

        assert read_records(capsys) == []

    def test_setup_logging_debug_writes_console_text(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DEBUG", "true")
        get_settings.cache_clear()
        setup_logging(get_settings())

        structlog.get_logger().info(EVENT)

        output = capsys.readouterr().err
        assert EVENT in output
        with pytest.raises(json.JSONDecodeError):
            json.loads(output)

    def test_setup_logging_second_call_writes_record_once(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        setup_logging(get_settings())
        setup_logging(get_settings())

        structlog.get_logger().info(EVENT)

        [record] = read_records(capsys)
        assert record["event"] == EVENT

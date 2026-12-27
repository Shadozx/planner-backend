import logging

import structlog
from structlog.typing import Processor

from app.core.config import Settings

UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def setup_logging(settings: Settings) -> None:
    """Send the app's and the server's log records through one handler and one format."""
    # Also run on the records of the standard logging, so both kinds carry the same fields
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    renderers: list[Processor]
    if settings.debug:
        renderers = [structlog.dev.ConsoleRenderer()]
    else:
        # JSON cannot hold a traceback object, so it is turned into text first
        renderers = [structlog.processors.format_exc_info, structlog.processors.JSONRenderer()]

    structlog.configure(
        processors=[*shared_processors, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    handler = logging.StreamHandler()
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared_processors,
            processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, *renderers],
        )
    )

    root_logger = logging.getLogger()
    # Replaced, not added: a second call must not write every record twice
    root_logger.handlers = [handler]
    root_logger.setLevel(logging.INFO)

    # uvicorn gives its loggers their own handlers and format; without them the records
    # reach the handler above. A logger without handlers is left alone: this is how uvicorn
    # switches the access log off (--no-access-log), and propagate would switch it back on
    for name in UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(name)
        if uvicorn_logger.handlers:
            uvicorn_logger.handlers.clear()
            uvicorn_logger.propagate = True

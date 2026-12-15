"""Content-free, bounded diagnostics for MCP tool execution."""
import json
import logging
import time
import uuid
from logging.handlers import RotatingFileHandler
from mcp.server.fastmcp import FastMCP
from .config import HOME


def record(event):
    logger = logging.getLogger('ember_video.mcp_metrics')
    if not logger.handlers:
        folder = HOME / 'diagnostics'
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / 'mcp-tools.jsonl', maxBytes=2_000_000, backupCount=2, encoding='utf-8')
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    logger.info(json.dumps(event, separators=(',', ':')))


class ObservedFastMCP(FastMCP):
    async def call_tool(self, name, arguments):
        started = time.monotonic()
        event = dict(call_id=uuid.uuid4().hex, at=time.time(),
                     tool=name if self._tool_manager.get_tool(name) else 'unknown_tool', phase='start')
        def emit():
            try:
                record(event)
            except Exception:
                pass  # Diagnostic storage must never break a tool call.
        emit()
        try:
            result = await super().call_tool(name, arguments)
            event.update(phase='complete', elapsed_ms=round((time.monotonic()-started)*1000))
            try:
                event['result_bytes'] = len(json.dumps(result, ensure_ascii=False, allow_nan=False,
                    default=lambda obj: obj.model_dump(mode='json', exclude_none=True)).encode('utf-8'))
            except (TypeError, ValueError, AttributeError):
                event['serialization_valid'] = False
            emit()
            return result
        except BaseException as error:
            event.update(phase='error', error_type=type(error).__name__,
                         elapsed_ms=round((time.monotonic()-started)*1000))
            emit()
            raise

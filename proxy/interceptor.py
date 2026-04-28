"""
coding-plan-usage-monitor/proxy/interceptor.py
Request/response interception and usage extraction logic.
"""

import json
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

from aiohttp import web

from proxy.platforms.base import PlatformParser
from proxy.platforms.volcengine import VolcengineParser
from proxy.platforms.qianfan import QianfanParser
from proxy.platforms.jdcloud import JdcloudParser
from core.database import Database, UsageRecord


# Registry of all platform parsers
PARSERS: list[PlatformParser] = [
    VolcengineParser(),
    QianfanParser(),
    JdcloudParser(),
]


def get_parser(platform_type: str) -> Optional[PlatformParser]:
    for p in PARSERS:
        if p.platform_type == platform_type:
            return p
    return None


class Interceptor:
    """Intercepts requests passing through the proxy and records usage."""

    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()

    async def handle_request(
        self,
        platform_type: str,
        platform_id: str,
        request: web.Request,
    ) -> None:
        """
        Inspect the incoming request to extract model name.
        This is called before forwarding to the target.
        """
        parser = get_parser(platform_type)
        if parser is None:
            return

        # Try to parse request body for model name
        body = await self._read_json_body(request)
        if body:
            model_name = parser.extract_model(body)
            # Store temporarily on the request object for the response handler
            request._cpum_model_name = model_name  # type: ignore
            request._cpum_should_intercept = parser.should_intercept(body)  # type: ignore

    async def handle_response(
        self,
        platform_type: str,
        platform_id: str,
        request: web.Request,
        response_body: bytes,
        endpoint: str,
        ttfb_ms: Optional[int] = None,
        duration_ms: Optional[int] = None,
    ) -> None:
        """
        Inspect the outgoing response to extract usage data.
        This is called after receiving the response from the target.
        """
        if not getattr(request, "_cpum_should_intercept", True):
            return

        parser = get_parser(platform_type)
        if parser is None:
            return

        # Try to extract usage from raw bytes first (handles SSE streaming)
        if hasattr(parser, "extract_usage_from_bytes"):
            usage = parser.extract_usage_from_bytes(response_body)
        else:
            # Fallback: parse as JSON
            body = self._parse_json_body(response_body)
            if body:
                usage = parser.extract_usage(body)
            else:
                usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        
        output_tokens = usage.get("output_tokens", 0)
        
        # Calculate throughput (tokens per second)
        throughput = None
        if duration_ms and duration_ms > 0 and output_tokens > 0:
            throughput = round(output_tokens / (duration_ms / 1000), 1)
        
        self._record(
            platform_id=platform_id,
            model_name=getattr(request, "_cpum_model_name", None),
            endpoint=endpoint,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=output_tokens,
            total_tokens=usage.get("total_tokens", 0),
            ttfb_ms=ttfb_ms,
            duration_ms=duration_ms,
            throughput=throughput,
        )

    def _record(
        self,
        platform_id: str,
        model_name: Optional[str],
        endpoint: Optional[str],
        input_tokens: int,
        output_tokens: int,
        total_tokens: int,
        ttfb_ms: Optional[int] = None,
        duration_ms: Optional[int] = None,
        throughput: Optional[float] = None,
    ) -> None:
        record = UsageRecord(
            id=0,  # auto-increment
            platform_id=platform_id,
            model_name=model_name,
            endpoint=endpoint,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            request_count=1,
            timestamp=datetime.now().isoformat(),
            ttfb_ms=ttfb_ms,
            duration_ms=duration_ms,
            throughput=throughput,
        )
        # Run DB write in a thread pool to avoid blocking the event loop
        loop = asyncio.get_event_loop()
        loop.run_in_executor(None, self.db.add_usage_record, record)

    @staticmethod
    async def _read_json_body(request: web.Request) -> Optional[Dict[str, Any]]:
        """Safely read and re-inject the request body so aiohttp can still forward it."""
        try:
            if request.can_read_body:
                body = await request.read()
                if body:
                    # Re-inject so the forward handler can read it again
                    request._cpum_body = body  # type: ignore
                    return json.loads(body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
        return None

    @staticmethod
    def _parse_json_body(data: bytes) -> Optional[Dict[str, Any]]:
        try:
            return json.loads(data.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

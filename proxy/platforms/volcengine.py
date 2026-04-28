"""
coding-plan-usage-monitor/proxy/platforms/volcengine.py
Parser for Volcengine Ark (火山方舟) API.

Verified request/response format (2026-04-23):
    Request:  POST /api/coding/v3/chat/completions
              body: {"model": "doubao-1-5-pro-32k-250115", "messages": [...]}
    Response: {"choices": [...], "usage": {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17}}
"""

from typing import Optional, Dict, Any
from urllib.parse import urljoin

from proxy.platforms.base import PlatformParser, extract_usage_generic


class VolcengineParser(PlatformParser):
    @property
    def platform_type(self) -> str:
        return "volcengine"

    def match(self, path: str) -> bool:
        # Volcengine Ark paths typically start with /api/coding/v3 or /api/v3
        return "/api/" in path

    def get_target_url(self, base_url: str, path: str) -> str:
        # base_url stored in config should already include the version prefix
        # e.g. https://ark.cn-beijing.volces.com/api/coding/v3
        # path from proxy is e.g. /api/coding/v3/chat/completions
        # We need to strip the proxy prefix and join properly.
        from urllib.parse import urlparse
        parsed = urlparse(base_url)
        base_path = parsed.path.rstrip("/")  # e.g. /api/coding/v3
        if base_path and path.startswith(base_path + "/"):
            path = path[len(base_path):]  # avoid duplicating path prefix
        return urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))

    def extract_model(self, request_body: Dict[str, Any]) -> Optional[str]:
        return request_body.get("model")

    def extract_usage(self, response_body: Dict[str, Any]) -> Dict[str, int]:
        return extract_usage_generic(response_body)
    
    def extract_usage_from_bytes(self, response_body: bytes) -> Dict[str, int]:
        """Extract usage from raw response bytes (handles both JSON and SSE)."""
        from proxy.platforms.base import extract_usage_from_sse
        import json
        
        text = response_body.decode("utf-8", errors="replace")
        
        # Check if it's SSE format (starts with "data:")
        if text.strip().startswith("data:"):
            return extract_usage_from_sse(response_body)
        
        # Try parsing as regular JSON
        try:
            data = json.loads(text)
            return extract_usage_generic(data)
        except json.JSONDecodeError:
            return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    def should_intercept(self, request_body: Dict[str, Any]) -> bool:
        # Intercept all requests; even stream responses may have usage in the final chunk.
        # For now we intercept everything and handle stream in interceptor.
        return True

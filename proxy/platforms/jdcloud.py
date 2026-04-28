"""
coding-plan-usage-monitor/proxy/platforms/jdcloud.py
Parser for JD Cloud (京东云) API.

Verified request/response format (2026-04-23):
    Request:  POST /coding/openai/v1/chat/completions
              body: {"model": "GLM-5", "messages": [...]}
    Response: {
        "usage": {
            "prompt_tokens": 6,
            "completion_tokens": 50,
            "total_tokens": 56,
            "reasoning_tokens": 0
        }
    }
"""

from typing import Optional, Dict, Any
from urllib.parse import urljoin, urlparse

from proxy.platforms.base import PlatformParser, extract_usage_generic


class JdcloudParser(PlatformParser):
    @property
    def platform_type(self) -> str:
        return "jdcloud"

    def match(self, path: str) -> bool:
        return True

    def get_target_url(self, base_url: str, path: str) -> str:
        parsed = urlparse(base_url)
        base_path = parsed.path.rstrip("/")
        if base_path and path.startswith(base_path + "/"):
            path = path[len(base_path):]
        return urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))

    def extract_model(self, request_body: Dict[str, Any]) -> Optional[str]:
        return request_body.get("model")

    def extract_usage(self, response_body: Dict[str, Any]) -> Dict[str, int]:
        return extract_usage_generic(response_body)

    def should_intercept(self, request_body: Dict[str, Any]) -> bool:
        return True

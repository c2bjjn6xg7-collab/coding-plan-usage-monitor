"""
coding-plan-usage-monitor/proxy/platforms/qianfan.py
Parser for Baidu Qianfan (百度千帆) API.

Verified request/response format (2026-04-23):
    Request:  POST /v2/coding/chat/completions
              body: {"model": "glm-5", "messages": [...]}
    Response: {
        "usage": {
            "prompt_tokens": 6,
            "completion_tokens": 205,
            "total_tokens": 211,
            "completion_tokens_details": {"reasoning_tokens": 166}
        }
    }
"""

from typing import Optional, Dict, Any
from urllib.parse import urljoin, urlparse

from proxy.platforms.base import PlatformParser, extract_usage_generic


class QianfanParser(PlatformParser):
    @property
    def platform_type(self) -> str:
        return "qianfan"

    def match(self, path: str) -> bool:
        # Qianfan paths typically start with /v2/ or /v1/
        return True  # Accept all paths under this prefix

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

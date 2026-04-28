"""
coding-plan-usage-monitor/proxy/platforms/base.py
Abstract base class for platform-specific request/response parsers.
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any


def extract_usage_generic(response_body: Dict[str, Any]) -> Dict[str, int]:
    """
    Generic usage extractor that supports both OpenAI and Anthropic formats.

    OpenAI format:
        usage: {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}

    Anthropic format:
        usage: {"input_tokens": 10, "output_tokens": 20}
        (no total_tokens; we compute it)

    Returns {"input_tokens": int, "output_tokens": int, "total_tokens": int}
    """
    usage = response_body.get("usage") or {}
    if not usage:
        return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    # Try OpenAI field names first
    input_t = usage.get("prompt_tokens")
    output_t = usage.get("completion_tokens")
    total_t = usage.get("total_tokens")

    # Fall back to Anthropic field names
    if input_t is None:
        input_t = usage.get("input_tokens")
    if output_t is None:
        output_t = usage.get("output_tokens")

    # Ensure integers
    input_t = input_t or 0
    output_t = output_t or 0

    # Compute total if missing
    if total_t is None:
        total_t = input_t + output_t
    total_t = total_t or 0

    return {
        "input_tokens": int(input_t),
        "output_tokens": int(output_t),
        "total_tokens": int(total_t),
    }


def extract_usage_from_sse(response_body: bytes) -> Dict[str, int]:
    """
    Extract usage from SSE (Server-Sent Events) streaming response.
    SSE format: multiple lines of 'data: {...}' followed by 'data: [DONE]'
    Usage info is typically in the last chunk before [DONE].
    """
    import json
    
    text = response_body.decode("utf-8", errors="replace")
    lines = text.strip().split("\n")
    
    # Collect all JSON chunks
    chunks = []
    for line in lines:
        line = line.strip()
        if line.startswith("data: "):
            data = line[6:]  # Remove "data: " prefix
            if data == "[DONE]":
                continue
            try:
                chunk = json.loads(data)
                chunks.append(chunk)
            except json.JSONDecodeError:
                continue
    
    # Find usage in the last chunk that has it
    for chunk in reversed(chunks):
        if "usage" in chunk and chunk["usage"]:
            return extract_usage_generic(chunk)
        
        # Some APIs put usage in a different location
        if chunk.get("x_glm_usage"):
            usage = chunk["x_glm_usage"]
            return {
                "input_tokens": usage.get("input_tokens", 0) or usage.get("prompt_tokens", 0) or 0,
                "output_tokens": usage.get("output_tokens", 0) or usage.get("completion_tokens", 0) or 0,
                "total_tokens": usage.get("total_tokens", 0) or 0,
            }
    
    return {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}


class PlatformParser(ABC):
    """Base class for parsing platform-specific API requests and responses."""

    @property
    @abstractmethod
    def platform_type(self) -> str:
        """Unique identifier for this platform, e.g. 'volcengine'."""

    @abstractmethod
    def match(self, path: str) -> bool:
        """
        Determine whether a request path belongs to this platform.
        The path is the portion after the platform prefix in the proxy URL.
        Example: /api/coding/v3/chat/completions
        """

    @abstractmethod
    def get_target_url(self, base_url: str, path: str) -> str:
        """
        Convert the local proxy path to the real target URL.
        base_url: the platform's real API base URL (stored in config).
        path: the request path from the proxy.
        """

    @abstractmethod
    def extract_model(self, request_body: Dict[str, Any]) -> Optional[str]:
        """Extract the model name from the request JSON body."""

    @abstractmethod
    def extract_usage(self, response_body: Dict[str, Any]) -> Dict[str, int]:
        """
        Extract usage statistics from the response JSON body.
        Must return a dict with keys:
            input_tokens: int
            output_tokens: int
            total_tokens: int
        If parsing fails, return all zeros.
        """

    @abstractmethod
    def should_intercept(self, request_body: Dict[str, Any]) -> bool:
        """
        Determine whether this request should be intercepted for usage tracking.
        For example, streaming requests might not have usage data in the response.
        """

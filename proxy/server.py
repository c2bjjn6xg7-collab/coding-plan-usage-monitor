"""
coding-plan-usage-monitor/proxy/server.py
Local HTTP proxy server using aiohttp.
"""

import asyncio
import socket
import traceback
from typing import Optional, Dict
from urllib.parse import urlsplit

from aiohttp import web, ClientSession
from aiohttp.web_request import Request
from aiohttp.web_response import Response

from core.config_store import ConfigStore
from proxy.interceptor import Interceptor

import logging
import os

log_path = os.path.join(os.path.expanduser("~"), ".coding-plan-usage-monitor", "proxy.log")
os.makedirs(os.path.dirname(log_path), exist_ok=True)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(log_path, encoding="utf-8")]
)
logger = logging.getLogger("proxy")

# Mapping from URL path prefix to platform type
PLATFORM_PREFIXES: Dict[str, str] = {
    "volcengine": "volcengine",
    "qianfan": "qianfan",
    "jdcloud": "jdcloud",
    "codebuddy": "codebuddy",
}


class ProxyServer:
    def __init__(self, port: int = 18080):
        self.config_port = port
        self.actual_port: int = port
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        self.session: Optional[ClientSession] = None
        self.interceptor = Interceptor()
        self._running = False

    def _find_available_port(self, start: int, max_attempts: int = 20) -> int:
        for p in range(start, start + max_attempts):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                if s.connect_ex(("127.0.0.1", p)) != 0:
                    return p
        raise RuntimeError(f"No available port found in range {start}-{start + max_attempts}")

    def _build_app(self) -> web.Application:
        app = web.Application()
        app.router.add_route("*", "/{platform}/{tail:.*}", self._handle)
        return app

    async def _handle(self, request: Request) -> Response:
        print(f"[PROXY] → {request.method} {request.path}", flush=True)
        platform_prefix = request.match_info.get("platform", "").lower()
        tail = request.match_info.get("tail", "")
        logger.info(f"→ Request: {request.method} {request.path} (platform={platform_prefix}, tail={tail})")

        platform_type = PLATFORM_PREFIXES.get(platform_prefix)
        if not platform_type:
            logger.error(f"Unknown platform prefix: {platform_prefix}")
            return web.Response(status=404, text=f"Unknown platform prefix: {platform_prefix}")

        # Find matching platform config
        config_store = ConfigStore()
        platform_cfg = None
        for p in config_store.get_enabled_platforms():
            if p.platform_type == platform_type:
                platform_cfg = p
                break

        if not platform_cfg:
            logger.error(f"No enabled platform config for: {platform_type}")
            return web.Response(status=503, text=f"No enabled platform config for: {platform_type}")

        logger.info(f"  Using platform: {platform_cfg.name} ({platform_cfg.platform_type}), base_url={platform_cfg.base_url}")

        # Build target URL
        from proxy.interceptor import get_parser
        parser = get_parser(platform_type)
        if parser is None:
            logger.error(f"No parser for platform: {platform_type}")
            return web.Response(status=500, text=f"No parser for platform: {platform_type}")

        target_url = parser.get_target_url(platform_cfg.base_url, f"/{tail}")
        if request.query_string:
            target_url += "?" + request.query_string
        logger.info(f"  Target URL: {target_url}")

        # Intercept request (extract model name) — MUST happen before reading body
        try:
            await self.interceptor.handle_request(platform_type, platform_cfg.id, request)
        except Exception as e:
            logger.error(f"  Interceptor handle_request error: {e}\n{traceback.format_exc()}")

        # Read request body
        body = None
        if hasattr(request, "_cpum_body") and request._cpum_body:
            body = request._cpum_body
            logger.info(f"  Body from interceptor cache: {len(body)} bytes")
        elif request.can_read_body:
            try:
                body = await request.read()
                logger.info(f"  Body read: {len(body)} bytes")
            except Exception as e:
                logger.error(f"  Body read error: {e}")
        else:
            logger.info(f"  No request body")

        # Prepare headers: copy original, replace Host
        headers = dict(request.headers)
        headers.pop("Host", None)
        parsed = urlsplit(target_url)
        headers["Host"] = parsed.netloc

        # Ensure Authorization header uses the configured API key
        headers["Authorization"] = f"Bearer {platform_cfg.api_key}"
        logger.info(f"  Forwarding headers: { {k: (v[:20] + '...' if k.lower() == 'authorization' else v) for k, v in headers.items()} }")

        # Forward to target
        import time
        start_time = time.time()
        ttfb_ms = None
        try:
            async with self.session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=body,
                timeout=ClientSession()._timeout,
            ) as resp:
                ttfb_ms = int((time.time() - start_time) * 1000)
                response_body = await resp.read()
                duration_ms = int((time.time() - start_time) * 1000)
                logger.info(f"  ← Response: {resp.status} {resp.reason}, body={len(response_body)} bytes, ttfb={ttfb_ms}ms, duration={duration_ms}ms")

                response_headers = dict(resp.headers)
                # Remove hop-by-hop headers
                for h in ("Transfer-Encoding", "Content-Encoding", "Connection"):
                    response_headers.pop(h, None)

                # Intercept response (extract usage)
                try:
                    await self.interceptor.handle_response(
                        platform_type=platform_type,
                        platform_id=platform_cfg.id,
                        request=request,
                        response_body=response_body,
                        endpoint=f"/{tail}",
                        ttfb_ms=ttfb_ms,
                        duration_ms=duration_ms,
                    )
                except Exception as e:
                    logger.error(f"  Interceptor handle_response error: {e}\n{traceback.format_exc()}")

                return Response(
                    body=response_body,
                    status=resp.status,
                    headers=response_headers,
                    reason=resp.reason,
                )
        except Exception as e:
            logger.error(f"  Forward error: {e}\n{traceback.format_exc()}")
            return web.Response(status=502, text=f"Proxy error: {e}")

    async def start(self) -> int:
        if self._running:
            return self.actual_port

        self.actual_port = self._find_available_port(self.config_port)
        self.app = self._build_app()
        self.session = ClientSession()
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, "127.0.0.1", self.actual_port)
        await self.site.start()
        self._running = True
        return self.actual_port

    async def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        if self.site:
            await self.site.stop()
        if self.runner:
            await self.runner.cleanup()
        if self.session:
            await self.session.close()
        self.site = None
        self.runner = None
        self.session = None

    def is_running(self) -> bool:
        return self._running

    def get_proxy_url(self, platform_type: str) -> str:
        """Return the proxy URL template for the given platform type."""
        for prefix, ptype in PLATFORM_PREFIXES.items():
            if ptype == platform_type:
                return f"http://127.0.0.1:{self.actual_port}/{prefix}"
        return ""

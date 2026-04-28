"""
coding-plan-usage-monitor/core/usage_tracker.py
Usage aggregation, quota calculation, and reset cycle logic.
Supports 5-hour, weekly, and monthly limits simultaneously.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, List
from dataclasses import dataclass

from core.database import Database


@dataclass
class ModelUsage:
    model_name: str
    requests: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    avg_ttfb_ms: Optional[int] = None
    avg_throughput: Optional[float] = None


@dataclass
class CycleUsage:
    cycle_type: str
    cycle_start: datetime
    cycle_end: datetime
    total_requests: int
    total_tokens: int
    token_limit: Optional[int]
    request_limit: Optional[int]
    token_usage_pct: Optional[float]
    request_usage_pct: Optional[float]
    alert_level: str


@dataclass
class PlatformUsage:
    platform_id: str
    platform_name: str
    platform_type: str
    models: List[ModelUsage]
    
    # 三种周期的用量（每个周期独立的统计）
    usage_5h: Optional[CycleUsage]
    usage_weekly: Optional[CycleUsage]
    usage_monthly: Optional[CycleUsage]
    
    # 整体预警级别（取最严格的）
    alert_level: str


class UsageTracker:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or Database()

    # ── Reset cycle helpers ────────────────────────────────────

    @staticmethod
    def get_cycle_boundaries(cycle_type: str, reference: Optional[datetime] = None, 
                              weekly_start_day: Optional[int] = None, 
                              monthly_start_day: Optional[int] = None) -> tuple[datetime, datetime]:
        """Return (cycle_start, cycle_end) for the given cycle type.
        
        Args:
            cycle_type: "5hour", "weekly", or "monthly"
            reference: Reference datetime (default: now)
            weekly_start_day: 0=Monday, 1=Tuesday, ..., 6=Sunday (default: 0)
            monthly_start_day: 1-28, day of month for reset (default: 1)
        """
        now = reference or datetime.now()

        if cycle_type == "5hour":
            block = now.hour // 5 * 5
            start = now.replace(hour=block, minute=0, second=0, microsecond=0)
            end = start + timedelta(hours=5)
            return start, end

        if cycle_type == "weekly":
            # weekly_start_day: 0=Monday (default), 1=Tuesday, ..., 6=Sunday
            start_day = weekly_start_day if weekly_start_day is not None else 0
            days_since_start = (now.weekday() - start_day) % 7
            start = (now - timedelta(days=days_since_start)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            end = start + timedelta(days=7)
            return start, end

        # monthly
        start_day = monthly_start_day if monthly_start_day is not None else 1
        # Clamp to valid day (1-28 to handle all months)
        start_day = max(1, min(28, start_day))
        
        # Calculate start of current cycle
        if now.day >= start_day:
            start = now.replace(day=start_day, hour=0, minute=0, second=0, microsecond=0)
        else:
            # Previous month
            if now.month == 1:
                start = now.replace(year=now.year - 1, month=12, day=start_day, 
                                    hour=0, minute=0, second=0, microsecond=0)
            else:
                start = now.replace(month=now.month - 1, day=start_day,
                                    hour=0, minute=0, second=0, microsecond=0)
        
        # End is same day next month
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)
        
        return start, end

    # ── Aggregation ────────────────────────────────────────────

    def get_cycle_usage(
        self,
        platform_id: str,
        cycle_type: str,
        token_limit: Optional[int],
        request_limit: Optional[int],
        weekly_start_day: Optional[int] = None,
        monthly_start_day: Optional[int] = None,
        initial_weekly_percent: Optional[float] = None,
        initial_monthly_percent: Optional[float] = None,
    ) -> CycleUsage:
        """Get usage for a specific cycle type."""
        cycle_start, cycle_end = self.get_cycle_boundaries(
            cycle_type, weekly_start_day=weekly_start_day, monthly_start_day=monthly_start_day
        )

        # Aggregated usage from proxy records
        model_data = self.db.get_model_usage_in_range(platform_id, cycle_start, cycle_end)

        # Calibration adjustments in the same cycle
        cal = self.db.get_calibration_sum(platform_id, cycle_start)

        total_requests = 0
        total_tokens = 0

        for stats in model_data.values():
            total_requests += stats["requests"]
            total_tokens += stats["total_tokens"]

        # Apply calibration
        total_requests += cal["requests"]
        total_tokens += cal["tokens"]

        # Apply initial percentage (for syncing existing usage)
        if cycle_type == "weekly" and initial_weekly_percent is not None:
            if token_limit:
                initial_tokens = int(token_limit * initial_weekly_percent / 100)
                total_tokens += initial_tokens
            if request_limit:
                initial_requests = int(request_limit * initial_weekly_percent / 100)
                total_requests += initial_requests
        elif cycle_type == "monthly" and initial_monthly_percent is not None:
            if token_limit:
                initial_tokens = int(token_limit * initial_monthly_percent / 100)
                total_tokens += initial_tokens
            if request_limit:
                initial_requests = int(request_limit * initial_monthly_percent / 100)
                total_requests += initial_requests

        # Ensure non-negative
        total_requests = max(0, total_requests)
        total_tokens = max(0, total_tokens)

        # Calculate percentages
        token_usage_pct = (total_tokens / token_limit * 100) if token_limit and token_limit > 0 else None
        request_usage_pct = (total_requests / request_limit * 100) if request_limit and request_limit > 0 else None

        # Determine alert level
        alert_level = self._compute_alert_level(token_usage_pct, request_usage_pct)

        return CycleUsage(
            cycle_type=cycle_type,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            total_requests=total_requests,
            total_tokens=total_tokens,
            token_limit=token_limit,
            request_limit=request_limit,
            token_usage_pct=round(token_usage_pct, 1) if token_usage_pct is not None else None,
            request_usage_pct=round(request_usage_pct, 1) if request_usage_pct is not None else None,
            alert_level=alert_level,
        )

    def get_platform_usage(
        self,
        platform_id: str,
        platform_name: str,
        platform_type: str,
        limit_5h_token: Optional[int],
        limit_5h_request: Optional[int],
        limit_weekly_token: Optional[int],
        limit_weekly_request: Optional[int],
        limit_monthly_token: Optional[int],
        limit_monthly_request: Optional[int],
        weekly_start_day: Optional[int] = None,
        monthly_start_day: Optional[int] = None,
        initial_weekly_percent: Optional[float] = None,
        initial_monthly_percent: Optional[float] = None,
    ) -> PlatformUsage:
        """Get complete usage for a platform with all three cycle types."""
        
        # Get model usage for display (use the longest cycle for model breakdown)
        cycle_start, cycle_end = self.get_cycle_boundaries("monthly", monthly_start_day=monthly_start_day)
        model_data = self.db.get_model_usage_in_range(platform_id, cycle_start, cycle_end)
        
        models: List[ModelUsage] = []
        for model_name, stats in model_data.items():
            models.append(ModelUsage(
                model_name=model_name,
                requests=stats["requests"],
                input_tokens=stats["input_tokens"],
                output_tokens=stats["output_tokens"],
                total_tokens=stats["total_tokens"],
                avg_ttfb_ms=stats.get("avg_ttfb_ms"),
                avg_throughput=stats.get("avg_throughput"),
            ))
        models = sorted(models, key=lambda m: m.total_tokens, reverse=True)

        # Get usage for each cycle type (always show actual usage, even without limits)
        usage_5h = self.get_cycle_usage(platform_id, "5hour", limit_5h_token, limit_5h_request)
        usage_weekly = self.get_cycle_usage(platform_id, "weekly", limit_weekly_token, limit_weekly_request, 
                                             weekly_start_day=weekly_start_day,
                                             initial_weekly_percent=initial_weekly_percent)
        usage_monthly = self.get_cycle_usage(platform_id, "monthly", limit_monthly_token, limit_monthly_request,
                                              monthly_start_day=monthly_start_day,
                                              initial_monthly_percent=initial_monthly_percent)

        # Overall alert level (most strict among all cycles)
        alert_levels = []
        if usage_5h:
            alert_levels.append(usage_5h.alert_level)
        if usage_weekly:
            alert_levels.append(usage_weekly.alert_level)
        if usage_monthly:
            alert_levels.append(usage_monthly.alert_level)

        overall_alert = "green"
        if "red" in alert_levels:
            overall_alert = "red"
        elif "orange" in alert_levels:
            overall_alert = "orange"

        return PlatformUsage(
            platform_id=platform_id,
            platform_name=platform_name,
            platform_type=platform_type,
            models=models,
            usage_5h=usage_5h,
            usage_weekly=usage_weekly,
            usage_monthly=usage_monthly,
            alert_level=overall_alert,
        )

    @staticmethod
    def _compute_alert_level(token_pct: Optional[float], request_pct: Optional[float]) -> str:
        """Return the stricter alert level between token and request usage."""
        pcts = [p for p in [token_pct, request_pct] if p is not None]
        if not pcts:
            return "green"
        max_pct = max(pcts)
        if max_pct >= 90:
            return "red"
        if max_pct >= 70:
            return "orange"
        return "green"

    def get_all_platform_usages(
        self, platform_configs: List[Dict[str, any]]
    ) -> List[PlatformUsage]:
        results = []
        for cfg in platform_configs:
            if not cfg.get("is_enabled", True):
                continue
            pu = self.get_platform_usage(
                platform_id=cfg["id"],
                platform_name=cfg["name"],
                platform_type=cfg["platform_type"],
                limit_5h_token=cfg.get("limit_5h_token"),
                limit_5h_request=cfg.get("limit_5h_request"),
                limit_weekly_token=cfg.get("limit_weekly_token"),
                limit_weekly_request=cfg.get("limit_weekly_request"),
                limit_monthly_token=cfg.get("limit_monthly_token"),
                limit_monthly_request=cfg.get("limit_monthly_request"),
                weekly_start_day=cfg.get("weekly_start_day"),
                monthly_start_day=cfg.get("monthly_start_day"),
                initial_weekly_percent=cfg.get("initial_weekly_percent"),
                initial_monthly_percent=cfg.get("initial_monthly_percent"),
            )
            results.append(pu)
        return results

    # ── Format helpers ─────────────────────────────────────────

    @staticmethod
    def format_token_count(count: int) -> str:
        if count >= 1_000_000:
            return f"{count / 1_000_000:.1f}M"
        if count >= 1_000:
            return f"{count / 1_000:.1f}K"
        return str(count)

    @staticmethod
    def format_countdown(end: datetime) -> str:
        """Human-readable time remaining until cycle reset."""
        remaining = end - datetime.now()
        if remaining.total_seconds() <= 0:
            return "0m"
        days = remaining.days
        hours, rem = divmod(remaining.seconds, 3600)
        minutes = rem // 60
        parts = []
        if days > 0:
            parts.append(f"{days}d")
        if hours > 0:
            parts.append(f"{hours}h")
        parts.append(f"{minutes}m")
        return " ".join(parts)

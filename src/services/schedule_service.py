"""临时关闭时间表业务。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from ..utils.base_utils.date_util import (
    build_reopen_datetime,
    is_time_in_ranges,
    normalize_ranges,
    parse_date_value,
)

class ScheduleService:
    """时间表解析与临时关闭判定。"""

    MAX_RANGES = 50
    MAX_SPECIAL_DATES = 366

    @classmethod
    def get_active_ranges(
        cls,
        config_data: Dict[str, Any],
        now: datetime,
    ) -> Dict[str, Any]:
        """返回当前生效的时间段。"""
        schedule_data = config_data.get("schedule", {})
        special_data = schedule_data.get("special", {})
        is_special = False
        active_ranges: Sequence[Sequence[str]] = schedule_data.get("normal_ranges", [])

        if special_data.get("enabled"):
            active_dates = special_data.get("dates", [])
            today_key = now.date().isoformat()
            if today_key in active_dates:
                is_special = True
                active_ranges = special_data.get("ranges", [])

        return {
            "ranges": [list(item) for item in active_ranges],
            "is_special": is_special,
        }

    @classmethod
    def get_status(cls, config_data: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
        """返回当前是否允许临时关闭。"""
        current_time = now or datetime.now()
        try:
            active_info = cls.get_active_ranges(config_data, current_time)
            active_ranges = active_info["ranges"]
            is_allowed = is_time_in_ranges(current_time.time(), active_ranges)
            reopen_at = build_reopen_datetime(current_time, active_ranges) if is_allowed else None
        except (ValueError, TypeError):
            return {
                "allowed": False,
                "is_special": False,
                "active_ranges": [],
                "reopen_at": None,
                "reason": "时间表配置有误，请在设置中修正",
            }
        reason = ""
        if not is_allowed:
            reason = "当前时段不可临时关闭"
        return {
            "allowed": is_allowed,
            "is_special": active_info["is_special"],
            "active_ranges": active_ranges,
            "reopen_at": reopen_at.isoformat(timespec="seconds") if reopen_at else None,
            "reason": reason,
        }

    @classmethod
    def validate_schedule(cls, schedule_data: Any) -> Dict[str, Any]:
        """校验并标准化时间表。"""
        if not isinstance(schedule_data, dict):
            raise ValueError("时间表格式错误")

        normal_ranges = schedule_data.get("normal_ranges", [])
        if not isinstance(normal_ranges, (list, tuple)):
            raise ValueError("日常时间段必须是列表")
        if len(normal_ranges) > cls.MAX_RANGES:
            raise ValueError(f"日常时间段不能超过 {cls.MAX_RANGES} 个")

        special_data = schedule_data.get("special", {})
        if not isinstance(special_data, dict):
            raise ValueError("特殊时间表格式错误")

        special_enabled = bool(special_data.get("enabled", False))
        raw_dates = special_data.get("dates", [])
        if not isinstance(raw_dates, (list, tuple)):
            raise ValueError("特殊日期必须是列表")
        if len(raw_dates) > cls.MAX_SPECIAL_DATES:
            raise ValueError(f"特殊日期不能超过 {cls.MAX_SPECIAL_DATES} 个")

        normalized_dates: List[str] = []
        for raw_date in raw_dates:
            parsed_date = parse_date_value(str(raw_date))
            date_key = parsed_date.isoformat()
            if date_key not in normalized_dates:
                normalized_dates.append(date_key)
        normalized_dates.sort()

        special_ranges = special_data.get("ranges", [])
        if not isinstance(special_ranges, (list, tuple)):
            raise ValueError("特殊时间段必须是列表")
        if len(special_ranges) > cls.MAX_RANGES:
            raise ValueError(f"特殊时间段不能超过 {cls.MAX_RANGES} 个")

        return {
            "normal_ranges": normalize_ranges(normal_ranges),
            "special": {
                "enabled": special_enabled,
                "dates": normalized_dates,
                "ranges": normalize_ranges(special_ranges),
            },
        }

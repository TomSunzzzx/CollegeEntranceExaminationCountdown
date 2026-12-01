"""倒计时与标语业务。"""

from __future__ import annotations

import random
from datetime import datetime
from typing import Any, Dict, Optional

from ..utils.base_utils.date_util import (
    calculate_days_remaining,
    get_target_date,
    get_target_year,
)


class CountdownService:
    """倒计时数据计算。"""

    @classmethod
    def get_countdown(cls, config_data: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
        """返回当前倒计时信息。"""
        current_time = now or datetime.now()
        exam_config = config_data.get("exam", {})
        try:
            month = int(exam_config.get("month", 6))
            day = int(exam_config.get("day", 7))
            label = str(exam_config.get("label", "高考"))
            target_date = get_target_date(current_time, month, day)
            days = calculate_days_remaining(current_time, month, day)
            target_year = get_target_year(current_time, month, day)
        except (TypeError, ValueError):
            month = 6
            day = 7
            label = "高考"
            target_date = get_target_date(current_time, month, day)
            days = calculate_days_remaining(current_time, month, day)
            target_year = get_target_year(current_time, month, day)
        return {
            "days": days,
            "target_date": target_date.isoformat(),
            "target_year": target_year,
            "month": month,
            "day": day,
            "label": label,
            "today": current_time.date().isoformat(),
        }

    @classmethod
    def get_encouragement(
        cls,
        config_data: Dict[str, Any],
        previous_text: Optional[str] = None,
    ) -> str:
        """随机返回一条标语。"""
        content_config = config_data.get("content", {})
        encouragements = content_config.get("encouragements", [])
        candidates = [str(item) for item in encouragements if str(item).strip()]
        if not candidates:
            return ""
        if len(candidates) == 1:
            return candidates[0]
        available = [item for item in candidates if item != previous_text]
        return random.choice(available or candidates)

    @classmethod
    def get_dashboard(
        cls,
        config_data: Dict[str, Any],
        previous_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        """返回主界面刷新所需数据。"""
        return {
            "countdown": cls.get_countdown(config_data),
            "encouragement": cls.get_encouragement(config_data, previous_text),
        }

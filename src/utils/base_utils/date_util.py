"""日期与时间段工具。"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional, Sequence, Tuple


def parse_time_value(value: str) -> time:
    """解析 HH:MM 为 time，非法输入抛出 ValueError。"""
    if not isinstance(value, str):
        raise ValueError("时间必须是字符串")
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError("时间格式必须为 HH:MM")
    hour = int(parts[0])
    minute = int(parts[1])
    if hour < 0 or hour > 23 or minute < 0 or minute > 59:
        raise ValueError("时间超出范围")
    return time(hour=hour, minute=minute)


def format_time_value(value: time) -> str:
    """格式化 time 为 HH:MM。"""
    return f"{value.hour:02d}:{value.minute:02d}"


def parse_date_value(value: str) -> date:
    """解析 YYYY-MM-DD 为 date。"""
    return datetime.strptime(value, "%Y-%m-%d").date()


def get_target_date(now: datetime, month: int, day: int) -> date:
    """计算下一个考试日期，考试当天返回当天。"""
    candidate = date(now.year, month, day)
    if now.date() > candidate:
        candidate = date(now.year + 1, month, day)
    return candidate


def calculate_days_remaining(now: datetime, month: int, day: int) -> int:
    """计算距离考试日期的自然日天数。"""
    target = get_target_date(now, month, day)
    return (target - now.date()).days


def get_target_year(now: datetime, month: int, day: int) -> int:
    """返回目标考试年份。"""
    return get_target_date(now, month, day).year


def normalize_ranges(raw_ranges: Sequence[Sequence[str]]) -> List[List[str]]:
    """校验并标准化时间段列表。"""
    normalized: List[List[str]] = []
    parsed_ranges: List[Tuple[time, time, List[str]]] = []
    for raw_range in raw_ranges:
        if not isinstance(raw_range, (list, tuple)) or len(raw_range) != 2:
            raise ValueError("每个时间段必须包含开始和结束时间")
        start_time = parse_time_value(raw_range[0])
        end_time = parse_time_value(raw_range[1])
        if start_time >= end_time:
            raise ValueError("开始时间必须早于结束时间")
        normalized.append([format_time_value(start_time), format_time_value(end_time)])
        parsed_ranges.append((start_time, end_time, normalized[-1]))

    parsed_ranges.sort(key=lambda item: item[0])
    for index in range(1, len(parsed_ranges)):
        previous_end = parsed_ranges[index - 1][1]
        current_start = parsed_ranges[index][0]
        if current_start < previous_end:
            raise ValueError("时间段不能重叠")
    return normalized


def is_time_in_ranges(current_time: time, ranges: Sequence[Sequence[str]]) -> bool:
    """判断当前时间是否落在任一时间段内。"""
    for raw_range in ranges:
        start_time = parse_time_value(raw_range[0])
        end_time = parse_time_value(raw_range[1])
        if start_time <= current_time <= end_time:
            return True
    return False


def find_range_end(current_time: time, ranges: Sequence[Sequence[str]]) -> Optional[time]:
    """返回当前时间所在时间段的结束时间。"""
    for raw_range in ranges:
        start_time = parse_time_value(raw_range[0])
        end_time = parse_time_value(raw_range[1])
        if start_time <= current_time <= end_time:
            return end_time
    return None


def build_reopen_datetime(now: datetime, ranges: Sequence[Sequence[str]]) -> Optional[datetime]:
    """计算当前时间段结束后的恢复时间。"""
    end_time = find_range_end(now.time(), ranges)
    if end_time is None:
        return None
    reopen_at = datetime.combine(now.date(), end_time)
    if reopen_at <= now:
        reopen_at = reopen_at + timedelta(days=1)
    return reopen_at


def describe_date(target_date: date) -> Dict[str, int]:
    """返回日期的年月日字段。"""
    return {
        "year": target_date.year,
        "month": target_date.month,
        "day": target_date.day,
    }

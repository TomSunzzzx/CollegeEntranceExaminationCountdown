"""JSON 读写与字典合并工具。"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional


def deep_merge(base_data: Dict[str, Any], override_data: Dict[str, Any]) -> Dict[str, Any]:
    """递归合并字典，override_data 优先，返回新字典。"""
    result: Dict[str, Any] = {}
    for key, value in base_data.items():
        result[key] = value
    for key, value in override_data.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def read_json(file_path: Path, default_data: Optional[Any] = None) -> Any:
    """读取 JSON 文件，失败时返回默认值。"""
    if not file_path.exists():
        return default_data
    with file_path.open("r", encoding="utf-8") as file_object:
        return json.load(file_object)


def write_json_atomic(file_path: Path, data: Any) -> None:
    """原子写入 JSON，避免写入中断损坏文件。"""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temp_path = tempfile.mkstemp(
        prefix=f"{file_path.name}.",
        suffix=".tmp",
        dir=str(file_path.parent),
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file_object:
            json.dump(data, file_object, ensure_ascii=False, indent=2)
            file_object.flush()
            os.fsync(file_object.fileno())
        os.replace(temp_path, file_path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def is_relative_to_path(child_path: Path, parent_path: Path) -> bool:
    """判断路径是否位于父目录内，兼容 Python 3.8。"""
    try:
        child_resolved = child_path.resolve()
        parent_resolved = parent_path.resolve()
        return os.path.commonpath([str(child_resolved), str(parent_resolved)]) == str(parent_resolved)
    except ValueError:
        return False

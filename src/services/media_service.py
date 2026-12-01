"""图片资源导入与读取业务。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ..app import config as app_config
from ..utils.image_util.image_loader import build_data_url, import_image_file, resolve_asset_path


class MediaService:
    """图片导入与 data URL 缓存。"""

    asset_cache: Dict[str, Tuple[float, str]] = {}

    @classmethod
    def import_image(cls, source_path: Path) -> Dict[str, Any]:
        """导入图片并返回资源信息。"""
        imported = import_image_file(source_path, app_config.ASSETS_DIR)
        data_url = cls.get_asset_data_url(imported["path"])
        return {
            "path": imported["path"],
            "width": imported["width"],
            "height": imported["height"],
            "data_url": data_url,
        }

    @classmethod
    def get_asset_data_url(cls, relative_path: str) -> str:
        """读取图片 data URL，并带文件时间缓存。"""
        asset_path = resolve_asset_path(relative_path, app_config.ASSETS_DIR)
        if asset_path is None:
            return ""
        modified_time = asset_path.stat().st_mtime
        cached = cls.asset_cache.get(relative_path)
        if cached is not None and cached[0] == modified_time:
            return cached[1]
        data_url = build_data_url(relative_path, app_config.ASSETS_DIR)
        cls.asset_cache[relative_path] = (modified_time, data_url)
        return data_url

    @classmethod
    def validate_reference(cls, relative_path: str) -> bool:
        """判断图片引用是否有效。"""
        return resolve_asset_path(relative_path, app_config.ASSETS_DIR) is not None

    @classmethod
    def clear_cache(cls) -> None:
        """清空图片缓存。"""
        cls.asset_cache.clear()

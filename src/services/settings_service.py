"""设置读取、校验与保存业务。"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any, Dict, Optional

from ..app import config as app_config
from ..utils.config_util.config_manager import save_config
from ..utils.log_util.logger import get_logger
from ..utils.config_util.config_validator import (
    validate_appearance,
    validate_content,
    validate_elements,
    validate_exam,
    validate_window,
)
from .countdown_service import CountdownService
from .media_service import MediaService
from .schedule_service import ScheduleService
from .security_service import SecurityService
from .skin_service import SkinService


class SettingsService:
    """设置状态组装与持久化。"""

    @classmethod
    def build_public_state(
        cls,
        config_data: Dict[str, Any],
        previous_encouragement: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """生成前端可用的公开状态，不包含密码哈希。"""
        appearance = copy.deepcopy(config_data.get("appearance", {}))
        appearance["background_image_url"] = MediaService.get_asset_data_url(
            str(appearance.get("background_image", ""))
        )

        elements = copy.deepcopy(config_data.get("elements", []))
        for element in elements:
            element["image_url"] = MediaService.get_asset_data_url(str(element.get("image_path", "")))

        security_data = config_data.get("security")
        if not isinstance(security_data, dict):
            security_data = {}
        security_error = ""
        if security_data.get("tampered"):
            security_error = "安全配置已损坏，设置功能已锁定。请恢复 config/security.dat.bak，或运行 main.py --reset-security 重置密码。"

        dashboard = CountdownService.get_dashboard(config_data, previous_encouragement)
        return {
            "app": {
                "name": app_config.APP_NAME,
                "version": app_config.APP_VERSION,
                "author": app_config.APP_AUTHOR,
                "company": app_config.APP_COMPANY,
                "website": app_config.APP_WEBSITE,
                "path": str(app_config.BASE_DIR),
            },
            "exam": copy.deepcopy(config_data.get("exam", {})),
            "window": copy.deepcopy(config_data.get("window", {})),
            "appearance": appearance,
            "elements": elements,
            "schedule": copy.deepcopy(config_data.get("schedule", {})),
            "content": copy.deepcopy(config_data.get("content", {})),
            "countdown": dashboard["countdown"],
            "encouragement": dashboard["encouragement"],
            "schedule_status": ScheduleService.get_status(config_data, now),
            "has_password": SecurityService.has_password(config_data),
            "security_error": security_error,
            "skins": SkinService.list_skins(),
        }

    @classmethod
    def save_settings(
        cls,
        payload: Dict[str, Any],
        config_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """校验并保存设置，返回最新公开状态。"""
        if not isinstance(payload, dict):
            raise ValueError("设置数据格式错误")

        normalized: Dict[str, Any] = {}
        if "appearance" in payload:
            normalized["appearance"] = validate_appearance(payload["appearance"])
        if "window" in payload:
            normalized["window"] = validate_window(payload["window"])
        if "elements" in payload:
            normalized["elements"] = validate_elements(payload["elements"])
        if "content" in payload:
            normalized["content"] = validate_content(payload["content"])
        if "exam" in payload:
            normalized["exam"] = validate_exam(payload["exam"])
        if "schedule" in payload:
            normalized["schedule"] = ScheduleService.validate_schedule(payload["schedule"])

        updated_config = copy.deepcopy(config_data)
        for section_name, section_value in normalized.items():
            updated_config[section_name] = section_value

        save_config(updated_config)
        config_data.clear()
        config_data.update(updated_config)
        get_logger(__name__).info("设置已保存")
        return cls.build_public_state(config_data)

    @classmethod
    def save_schedule(
        cls,
        schedule_data: Any,
        config_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """校验并保存时间表，返回最新公开状态。"""
        normalized = ScheduleService.validate_schedule(schedule_data)
        updated_config = copy.deepcopy(config_data)
        updated_config["schedule"] = normalized
        save_config(updated_config)
        config_data.clear()
        config_data.update(updated_config)
        get_logger(__name__).info("时间表已保存")
        return cls.build_public_state(config_data)

    @classmethod
    def update_window_bounds(
        cls,
        config_data: Dict[str, Any],
        bounds: Dict[str, int],
    ) -> None:
        """保存窗口位置与大小。"""
        window_data = copy.deepcopy(config_data.get("window", {}))
        if bounds.get("width", 0) > 0:
            window_data["width"] = int(bounds["width"])
        if bounds.get("height", 0) > 0:
            window_data["height"] = int(bounds["height"])
        window_data["x"] = int(bounds.get("x", 0))
        window_data["y"] = int(bounds.get("y", 0))
        try:
            config_data["window"] = validate_window(window_data)
            save_config(config_data)
        except ValueError as error:
            get_logger(__name__).warning("窗口位置保存失败：%s", error)

    @classmethod
    def update_opacity(
        cls,
        config_data: Dict[str, Any],
        opacity: float,
    ) -> Dict[str, Any]:
        """只更新主窗口透明度。"""
        window_data = copy.deepcopy(config_data.get("window", {}))
        window_data["opacity"] = round(max(0.2, min(1.0, float(opacity))), 3)
        config_data["window"] = validate_window(window_data)
        save_config(config_data)
        return cls.build_public_state(config_data)

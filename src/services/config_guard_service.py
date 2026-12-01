"""配置加载校验、自动修复与安全记录挂载。"""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from typing import Any, Callable, Dict

from ..app import config as app_config
from ..utils.config_util.config_manager import (
    build_default_config,
    load_config,
    save_config,
)
from ..utils.config_util.config_validator import (
    validate_appearance,
    validate_content,
    validate_elements,
    validate_exam,
    validate_window,
)
from ..utils.log_util.logger import get_logger
from ..utils.security_util.security_store import SecurityStore
from .schedule_service import ScheduleService


class ConfigGuardService:
    """保证损坏配置不会导致程序崩溃。"""

    @classmethod
    def load_config(cls) -> Dict[str, Any]:
        """加载、校验配置并挂载 DPAPI 安全记录。"""
        config_data = load_config()
        repaired = cls.sanitize(config_data)
        version_changed = config_data.get("version") != 3
        security_record, security_changed = SecurityStore.load_security(config_data)
        config_data["security"] = security_record
        config_data["version"] = 3
        if repaired:
            cls.backup_invalid_config()
            save_config(config_data, backup_current=False)
        elif security_changed or version_changed:
            save_config(config_data)
        return config_data

    @classmethod
    def sanitize(cls, config_data: Dict[str, Any]) -> bool:
        """逐段校验配置，非法段回退默认值。"""
        logger = get_logger(__name__)
        default_config = build_default_config()
        repaired = False
        if not isinstance(config_data, dict):
            return True

        validators: Dict[str, Callable[[Any], Any]] = {
            "exam": validate_exam,
            "window": validate_window,
            "appearance": validate_appearance,
            "elements": validate_elements,
            "schedule": ScheduleService.validate_schedule,
            "content": validate_content,
        }
        for section_name, validator in validators.items():
            try:
                config_data[section_name] = validator(config_data.get(section_name))
            except Exception as error:
                logger.warning("配置段 %s 无效，已回退默认值：%s", section_name, error)
                config_data[section_name] = copy.deepcopy(default_config[section_name])
                repaired = True
        return repaired

    @classmethod
    def backup_invalid_config(cls) -> None:
        """保存损坏配置副本，便于排查。"""
        if not app_config.CONFIG_FILE.exists():
            return
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = app_config.CONFIG_DIR / f"config.invalid-{timestamp}.json"
        try:
            shutil.copy2(app_config.CONFIG_FILE, backup_path)
            get_logger(__name__).info("已保存无效配置副本：%s", backup_path.name)
        except OSError as error:
            get_logger(__name__).warning("保存无效配置副本失败：%s", error)


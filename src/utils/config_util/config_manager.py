"""配置目录、默认值、读写与备份工具。"""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from ...app import config as app_config
from ..base_utils.json_util import deep_merge, read_json, write_json_atomic
from ..log_util.logger import get_logger


def ensure_directories() -> None:
    """创建运行所需目录。"""
    for directory in (
        app_config.CONFIG_DIR,
        app_config.STORAGE_DIR,
        app_config.ASSETS_DIR,
        app_config.SKINS_DIR,
        app_config.LOGS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def migrate_legacy_data() -> None:
    """把旧版本 LocalAppData 数据迁移到安装目录。"""
    if not app_config.IS_FROZEN or app_config.LEGACY_DATA_DIR is None:
        return
    legacy_dir = Path(app_config.LEGACY_DATA_DIR)
    target_config = app_config.CONFIG_DIR / "config.json"
    legacy_config = legacy_dir / "config" / "config.json"
    if target_config.exists() or not legacy_config.exists():
        return
    logger = get_logger(__name__)
    try:
        for directory_name in ("config", "storage"):
            source_dir = legacy_dir / directory_name
            if not source_dir.exists():
                continue
            target_dir = app_config.DATA_DIR / directory_name
            shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)
        logger.info("已从旧数据目录迁移到安装目录：%s", app_config.DATA_DIR)
    except OSError as error:
        logger.error("旧数据迁移失败：%s", error)


def build_default_config() -> Dict[str, Any]:
    """返回默认配置的深拷贝。"""
    return copy.deepcopy(app_config.DEFAULT_CONFIG)


def build_persisted_config(config_data: Dict[str, Any]) -> Dict[str, Any]:
    """生成仅含安全元数据的持久化配置。"""
    persisted_config = copy.deepcopy(config_data)
    security_data = persisted_config.get("security")
    if not isinstance(security_data, dict):
        security_data = {}
    persisted_config["security"] = {
        "configured": bool(
            security_data.get("configured")
            or (security_data.get("hash") and security_data.get("salt"))
        ),
        "updated_at": str(security_data.get("updated_at", "")),
    }
    return persisted_config


def sanitize_backup_file(logger: Any) -> None:
    """清理备份文件中的敏感安全字段。"""
    if not app_config.CONFIG_BACKUP_FILE.exists():
        return
    try:
        backup_data = read_json(app_config.CONFIG_BACKUP_FILE, None)
        if isinstance(backup_data, dict):
            write_json_atomic(
                app_config.CONFIG_BACKUP_FILE,
                build_persisted_config(backup_data),
            )
    except (OSError, ValueError, TypeError) as error:
        logger.warning("配置备份安全字段清理失败：%s", error)


def save_config(config_data: Dict[str, Any], backup_current: bool = True) -> None:
    """备份并原子保存配置，密码哈希不写入 JSON。"""
    ensure_directories()
    logger = get_logger(__name__)
    if backup_current and app_config.CONFIG_FILE.exists():
        try:
            current_data = read_json(app_config.CONFIG_FILE, None)
            if isinstance(current_data, dict):
                write_json_atomic(
                    app_config.CONFIG_BACKUP_FILE,
                    build_persisted_config(current_data),
                )
            else:
                shutil.copy2(app_config.CONFIG_FILE, app_config.CONFIG_BACKUP_FILE)
        except (OSError, ValueError, TypeError) as error:
            logger.warning("配置备份失败：%s", error)
    write_json_atomic(
        app_config.CONFIG_FILE,
        build_persisted_config(config_data),
    )
    sanitize_backup_file(logger)


def load_config() -> Dict[str, Any]:
    """加载配置，损坏时回退备份或默认配置。"""
    ensure_directories()
    logger = get_logger(__name__)
    default_config = build_default_config()

    if not app_config.CONFIG_FILE.exists():
        save_config(default_config)
        return default_config

    try:
        loaded_config = read_json(app_config.CONFIG_FILE, {})
        if not isinstance(loaded_config, dict):
            raise ValueError("配置文件根节点必须是对象")
        return deep_merge(default_config, loaded_config)
    except (OSError, ValueError, TypeError) as error:
        logger.error("配置文件读取失败：%s", error)
        corrupt_name = f"config.corrupt-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
        corrupt_path = app_config.CONFIG_DIR / corrupt_name
        try:
            shutil.copy2(app_config.CONFIG_FILE, corrupt_path)
        except OSError as copy_error:
            logger.warning("损坏配置备份失败：%s", copy_error)

        if app_config.CONFIG_BACKUP_FILE.exists():
            try:
                backup_config = read_json(app_config.CONFIG_BACKUP_FILE, {})
                if isinstance(backup_config, dict):
                    logger.info("已从配置备份恢复")
                    return deep_merge(default_config, backup_config)
            except (OSError, ValueError, TypeError) as backup_error:
                logger.error("配置备份读取失败：%s", backup_error)

        save_config(default_config)
        return default_config

"""应用入口，仅负责组装与启动。"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.app import config as app_config
from src.services.config_guard_service import ConfigGuardService
from src.utils.config_util.config_manager import (
    ensure_directories,
    load_config,
    migrate_legacy_data,
    save_config,
)
from src.utils.log_util.logger import configure_logging, get_logger
from src.utils.security_util.security_store import SecurityStore
from src.utils.window_util.win32_window import (
    enable_dpi_awareness,
    show_error_message,
    show_info_message,
)


def reset_security(logger) -> None:
    """删除损坏的安全记录并恢复为未设置密码状态。"""
    SecurityStore.reset_security()
    config_data = load_config()
    config_data["security"] = {"configured": False, "updated_at": ""}
    save_config(config_data)
    try:
        if app_config.CONFIG_BACKUP_FILE.exists():
            app_config.CONFIG_BACKUP_FILE.unlink()
    except OSError as error:
        logger.warning("删除旧配置备份失败：%s", error)
    logger.info("管理密码安全记录已重置")
    print("管理密码安全记录已重置，请重新启动程序并设置新密码。")


def main() -> None:
    """启动高考倒计时。"""
    enable_dpi_awareness()
    ensure_directories()
    configure_logging(app_config.LOG_FILE)
    logger = get_logger(__name__)
    migrate_legacy_data()
    logger.info("正在启动 %s %s", app_config.APP_NAME, app_config.APP_VERSION)

    if "--reset-security" in sys.argv:
        try:
            reset_security(logger)
            if app_config.IS_FROZEN:
                show_info_message(
                    app_config.APP_NAME,
                    "管理密码已重置，请重新启动程序并设置新密码。",
                )
        except Exception as error:
            logger.exception("重置安全配置失败：%s", error)
            if app_config.IS_FROZEN:
                show_error_message(app_config.APP_NAME, f"重置管理密码失败：{error}")
            else:
                print(f"重置安全配置失败：{error}")
        return

    try:
        import webview  # noqa: F401
    except ImportError:
        message = "缺少 pywebview 依赖，请先运行 pip install -r requirements.txt"
        logger.error(message)
        show_error_message(app_config.APP_NAME, message)
        return

    try:
        from src.ui.web_host import WebHost

        config_data = ConfigGuardService.load_config()
        host = WebHost(config_data)
        host.start()
    except Exception as error:
        logger.exception("应用启动失败：%s", error)
        show_error_message(
            app_config.APP_NAME,
            f"应用启动失败，请查看日志：\n{app_config.LOG_FILE}\n\n{error}",
        )


if __name__ == "__main__":
    main()


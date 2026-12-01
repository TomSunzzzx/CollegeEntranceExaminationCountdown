"""pywebview 宿主与多窗口桥接。"""

from __future__ import annotations

import copy
import ctypes
import json
import os
import signal
import threading
import time
import webbrowser
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import webview

from ..app import config as app_config
from ..app.release_notes import RELEASE_NOTES
from ..services.countdown_service import CountdownService
from ..services.media_service import MediaService
from ..services.schedule_service import ScheduleService
from ..services.security_service import SecurityService
from ..services.settings_service import SettingsService
from ..services.skin_service import SkinService
from ..services.window_state_service import WindowStateService
from ..utils.log_util.logger import get_logger
from ..utils.window_util import win32_window

ALLOWED_EXTERNAL_HOSTS = {"xili-ai.github.io"}
IMAGE_FILE_TYPES = ("图片 (*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif)",)
SKIN_FILE_TYPES = ("皮肤文件 (*.json)",)

WINDOW_MAIN = "main"
WINDOW_EDIT = "edit"
WINDOW_SCHEDULE = "schedule"
WINDOW_SECURITY = "security"

CHILD_WINDOWS = (WINDOW_EDIT, WINDOW_SCHEDULE, WINDOW_SECURITY)
WINDOW_VIEWS = {
    WINDOW_EDIT: "edit.html",
    WINDOW_SCHEDULE: "schedule.html",
    WINDOW_SECURITY: "security.html",
}
WINDOW_TITLES = {
    WINDOW_EDIT: "编辑",
    WINDOW_SCHEDULE: "时间表",
    WINDOW_SECURITY: "修改密码",
}
PAGE_WINDOWS = {
    "edit": WINDOW_EDIT,
    "schedule": WINDOW_SCHEDULE,
    "security": WINDOW_SECURITY,
}

LOGGER = get_logger(__name__)
APP_HOST: Optional["WebHost"] = None


def set_app_host(host: "WebHost") -> None:
    """登记当前应用宿主。"""
    global APP_HOST
    APP_HOST = host


def get_app_host() -> "WebHost":
    """返回当前应用宿主。"""
    if APP_HOST is None:
        raise RuntimeError("应用宿主尚未初始化")
    return APP_HOST


def success(data: Any = None, message: str = "操作成功") -> Dict[str, Any]:
    """返回成功响应。"""
    return {"code": 200, "message": message, "data": data}


def failure(code: int, message: str, data: Any = None) -> Dict[str, Any]:
    """返回失败响应。"""
    return {"code": code, "message": message, "data": data}


class JsApi:
    """暴露给前端的本地接口。"""

    def __init__(self, window_key: str = WINDOW_MAIN) -> None:
        self.window_key = window_key

    def get_bootstrap_state(self) -> Dict[str, Any]:
        """返回启动状态。"""
        try:
            return success(get_app_host().get_state())
        except Exception as error:
            return self.handle_exception("读取启动状态失败", error)

    def get_dashboard(self) -> Dict[str, Any]:
        """返回倒计时与标语刷新数据。"""
        try:
            return success(get_app_host().refresh_dashboard())
        except Exception as error:
            return self.handle_exception("刷新倒计时失败", error)

    def open_settings_page(self, page: str, password: str) -> Dict[str, Any]:
        """校验密码后直接打开对应设置页。"""
        try:
            host = get_app_host()
            window_key = PAGE_WINDOWS.get(str(page))
            if window_key is None:
                return failure(400, "未知的设置页")
            verify_result = SecurityService.verify(host.config_data, password)
            if not verify_result["is_valid"]:
                code = 423 if verify_result["is_locked"] else 401
                return failure(code, verify_result["message"])
            host.open_settings_page(window_key)
            LOGGER.info("已打开设置页：%s", window_key)
            return success(host.get_state())
        except Exception as error:
            return self.handle_exception("进入设置失败", error)

    def leave_settings(self) -> Dict[str, Any]:
        """关闭设置流程并返回主界面。"""
        try:
            host = get_app_host()
            host.leave_settings()
            LOGGER.info("已退出设置")
            return success(host.get_state())
        except Exception as error:
            return self.handle_exception("退出设置失败", error)

    def open_edit_window(self) -> Dict[str, Any]:
        """打开编辑窗口。"""
        try:
            host = get_app_host()
            host.open_child_window(WINDOW_EDIT)
            return success(None)
        except PermissionError as error:
            return failure(403, str(error))
        except Exception as error:
            return self.handle_exception("打开编辑窗口失败", error)

    def open_schedule_window(self) -> Dict[str, Any]:
        """打开时间表窗口。"""
        try:
            host = get_app_host()
            host.open_child_window(WINDOW_SCHEDULE)
            return success(None)
        except PermissionError as error:
            return failure(403, str(error))
        except Exception as error:
            return self.handle_exception("打开时间表窗口失败", error)

    def open_security_window(self) -> Dict[str, Any]:
        """打开密码窗口。"""
        try:
            host = get_app_host()
            host.open_child_window(WINDOW_SECURITY)
            return success(None)
        except PermissionError as error:
            return failure(403, str(error))
        except Exception as error:
            return self.handle_exception("打开密码窗口失败", error)

    def back_to_settings(self) -> Dict[str, Any]:
        """从子窗口返回设置窗口。"""
        try:
            get_app_host().back_to_settings()
            return success(None)
        except Exception as error:
            return self.handle_exception("返回设置失败", error)

    def close_current_window(self) -> Dict[str, Any]:
        """关闭当前子窗口并返回上一级。"""
        try:
            get_app_host().request_child_close(self.window_key)
            return success(None)
        except Exception as error:
            return self.handle_exception("关闭窗口失败", error)

    def save_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """保存设置。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            previous_opacity = float(
                host.config_data.get("window", {}).get("opacity", 1.0)
            )
            state = SettingsService.save_settings(payload, host.config_data)
            new_opacity = float(state.get("window", {}).get("opacity", 1.0))
            if (
                new_opacity <= WindowStateService.OPACITY_WARNING_THRESHOLD
                and abs(new_opacity - previous_opacity) > 0.001
            ):
                host.pending_opacity_undo = {
                    "previous": previous_opacity,
                    "seconds": 5,
                }
                LOGGER.info(
                    "透明度撤销记录：%s -> %s",
                    previous_opacity,
                    new_opacity,
                )
            host.apply_saved_window()
            host.notify_main_refresh()
            return success(state, "设置已保存")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("保存设置失败", error)

    def save_schedule(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """保存时间表。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            state = SettingsService.save_schedule(payload, host.config_data)
            host.notify_main_refresh()
            return success(state, "时间表已保存")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("保存时间表失败", error)

    def set_password(
        self,
        new_password: str,
        confirm_password: str,
        current_password: str = "",
    ) -> Dict[str, Any]:
        """设置或修改管理密码。"""
        try:
            host = get_app_host()
            result = SecurityService.set_password(
                host.config_data,
                new_password,
                confirm_password,
                current_password,
            )
            if not result["ok"]:
                return failure(int(result["code"]), str(result["message"]))
            return success(host.get_state(), str(result["message"]))
        except Exception as error:
            return self.handle_exception("保存密码失败", error)

    def request_temporary_close(self) -> Dict[str, Any]:
        """返回当前是否允许临时关闭。"""
        try:
            host = get_app_host()
            status = ScheduleService.get_status(host.config_data)
            return success(status)
        except Exception as error:
            return self.handle_exception("读取时间表失败", error)

    def temporary_close(self) -> Dict[str, Any]:
        """按时间表临时关闭窗口，无需密码。"""
        try:
            host = get_app_host()
            status = ScheduleService.get_status(host.config_data)
            if not status["allowed"]:
                return failure(400, status["reason"] or "当前时段不可临时关闭")
            reopen_at = datetime.fromisoformat(status["reopen_at"])
            WindowStateService.temporarily_close(host.main_window, host.config_data, reopen_at)
            return success(
                {"reopen_at": status["reopen_at"], "is_special": status["is_special"]},
                "已临时关闭",
            )
        except Exception as error:
            return self.handle_exception("临时关闭失败", error)

    def exit_before_setup(self) -> Dict[str, Any]:
        """首次设置密码前允许退出。"""
        try:
            host = get_app_host()
            if SecurityService.has_password(host.config_data):
                return failure(403, "已设置管理密码，请输入密码关闭")
            LOGGER.info("首次设置前退出应用")
            host.shutdown()
            return success(None, "正在关闭")
        except Exception as error:
            return self.handle_exception("退出应用失败", error)

    def close_app(self, password: str) -> Dict[str, Any]:
        """校验密码后关闭应用。"""
        try:
            host = get_app_host()
            if SecurityService.is_tampered(host.config_data):
                LOGGER.warning("安全配置损坏，允许关闭应用")
                host.shutdown()
                return success(None, "正在关闭")
            verify_result = SecurityService.verify(host.config_data, password)
            if not verify_result["is_valid"]:
                code = 423 if verify_result["is_locked"] else 401
                return failure(code, verify_result["message"])
            LOGGER.info("管理员关闭应用")
            host.shutdown()
            return success(None, "正在关闭")
        except Exception as error:
            return self.handle_exception("关闭应用失败", error)

    def minimize_window(self) -> Dict[str, Any]:
        """最小化当前窗口。"""
        try:
            WindowStateService.minimize_window(get_app_host().get_window(self.window_key))
            return success(None)
        except Exception as error:
            return self.handle_exception("最小化失败", error)

    def toggle_maximize_window(self) -> Dict[str, Any]:
        """切换当前窗口最大化状态。"""
        try:
            host = get_app_host()
            result = WindowStateService.toggle_maximize_window(
                host.get_window(self.window_key),
                host.config_data,
            )
            return success(result)
        except Exception as error:
            return self.handle_exception("切换最大化失败", error)

    def get_window_state(self) -> Dict[str, Any]:
        """返回当前窗口状态。"""
        try:
            return success(
                WindowStateService.get_window_state(
                    get_app_host().get_window(self.window_key)
                )
            )
        except Exception as error:
            return self.handle_exception("读取窗口状态失败", error)

    def get_main_canvas_size(self) -> Dict[str, Any]:
        """返回主窗口页面的实际 CSS 尺寸。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            return success(host.get_main_canvas_size())
        except Exception as error:
            return self.handle_exception("读取主窗口尺寸失败", error)

    def move_window(self, x_value: int, y_value: int) -> Dict[str, Any]:
        """按 CSS 坐标移动当前窗口。"""
        try:
            dpi_scale = win32_window.get_dpi_scale()
            result = WindowStateService.move_window(
                get_app_host().get_window(self.window_key),
                int(round(float(x_value) * dpi_scale)),
                int(round(float(y_value) * dpi_scale)),
            )
            return success(
                {
                    "x": int(round(result["x"] / dpi_scale)),
                    "y": int(round(result["y"] / dpi_scale)),
                }
            )
        except Exception as error:
            return self.handle_exception("移动窗口失败", error)

    def get_window_bounds(self) -> Dict[str, Any]:
        """按 CSS 坐标获取当前窗口边界。"""
        try:
            bounds = WindowStateService.get_bounds(
                get_app_host().get_window(self.window_key)
            )
            dpi_scale = win32_window.get_dpi_scale()
            return success(
                {
                    "x": int(round(bounds["x"] / dpi_scale)),
                    "y": int(round(bounds["y"] / dpi_scale)),
                    "width": int(round(bounds["width"] / dpi_scale)),
                    "height": int(round(bounds["height"] / dpi_scale)),
                }
            )
        except Exception as error:
            return self.handle_exception("读取窗口位置失败", error)

    def save_window_position(self) -> Dict[str, Any]:
        """保存主窗口位置。"""
        try:
            host = get_app_host()
            if self.window_key == WINDOW_MAIN and not host.settings_open:
                WindowStateService.save_bounds(host.main_window, host.config_data)
            return success(None)
        except Exception as error:
            return self.handle_exception("保存窗口位置失败", error)

    def preview_window_opacity(self, opacity: float) -> Dict[str, Any]:
        """预览主窗口透明度。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            WindowStateService.set_opacity(host.main_window, opacity)
            return success(None)
        except Exception as error:
            return self.handle_exception("预览透明度失败", error)

    def set_main_opacity_hover(self, focused: bool) -> Dict[str, Any]:
        """鼠标聚焦主窗口时临时恢复不透明。"""
        try:
            host = get_app_host()
            opacity = 1.0 if focused else float(
                host.config_data.get("window", {}).get("opacity", 1.0)
            )
            WindowStateService.set_opacity(host.main_window, opacity)
            return success({"opacity": opacity})
        except Exception as error:
            return self.handle_exception("切换窗口透明度失败", error)

    def set_main_modal_state(self, active: bool) -> Dict[str, Any]:
        """弹窗打开时提升主窗口，关闭后恢复置底。"""
        try:
            host = get_app_host()
            window = host.main_window
            WindowStateService.modal_open = bool(active)
            if active:
                WindowStateService.set_opacity(window, 1.0)
                win32_window.set_topmost(window, True)
            else:
                win32_window.set_topmost(window, False)
                window_data = host.config_data.get("window", {})
                if bool(window_data.get("always_bottom", True)):
                    win32_window.send_to_bottom(window)
            return success({"active": bool(active)})
        except Exception as error:
            return self.handle_exception("切换窗口弹窗状态失败", error)

    def restore_opacity(self, opacity: Any) -> Dict[str, Any]:
        """撤销保存后的透明度过低设置。"""
        try:
            host = get_app_host()
            if isinstance(opacity, dict):
                opacity = opacity.get("previous", 1.0)
            state = SettingsService.update_opacity(host.config_data, opacity)
            restored_opacity = float(state.get("window", {}).get("opacity", 1.0))
            WindowStateService.set_opacity(host.main_window, restored_opacity)
            LOGGER.info("透明度撤销：恢复为 %s", restored_opacity)
            host.notify_main_refresh()
            return success(state, "透明度已恢复")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("恢复透明度失败", error)

    def select_image(self) -> Dict[str, Any]:
        """选择并导入图片。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            selected = host.get_window(self.window_key).create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=IMAGE_FILE_TYPES,
            )
            if not selected:
                return success(None, "已取消")
            source_path = Path(selected[0] if isinstance(selected, (list, tuple)) else selected)
            image_info = MediaService.import_image(source_path)
            return success(image_info, "图片已导入")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("导入图片失败", error)

    def get_asset_data_url(self, relative_path: str) -> Dict[str, Any]:
        """读取图片 data URL。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            return success(MediaService.get_asset_data_url(relative_path))
        except Exception as error:
            return self.handle_exception("读取图片失败", error)

    def select_skin_file(self) -> Dict[str, Any]:
        """选择并读取皮肤文件。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            selected = host.get_window(self.window_key).create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=SKIN_FILE_TYPES,
            )
            if not selected:
                return success(None, "已取消")
            skin_path = Path(selected[0] if isinstance(selected, (list, tuple)) else selected)
            skin_data = SkinService.load_skin_file(skin_path)
            return success(host.enrich_skin(skin_data), "皮肤已读取")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("读取皮肤失败", error)

    def export_skin_file(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """导出当前皮肤。"""
        try:
            host = get_app_host()
            if not host.settings_open:
                return failure(403, "请先进入设置")
            skin_name = str(payload.get("name", "皮肤"))
            default_name = f"{SkinService.get_skin_filename(skin_name)}.json"
            selected = host.get_window(self.window_key).create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=default_name,
                file_types=SKIN_FILE_TYPES,
            )
            if not selected:
                return success(None, "已取消")
            export_path = Path(selected if isinstance(selected, str) else selected[0])
            if export_path.suffix.lower() != ".json":
                export_path = export_path.with_suffix(".json")
            SkinService.export_skin_file(export_path, payload)
            return success({"path": str(export_path)}, "皮肤已导出")
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("导出皮肤失败", error)

    def get_skins(self) -> Dict[str, Any]:
        """返回皮肤摘要列表。"""
        try:
            return success(SkinService.list_skins())
        except Exception as error:
            return self.handle_exception("读取皮肤列表失败", error)

    def get_skin(self, skin_id: str) -> Dict[str, Any]:
        """返回完整皮肤。"""
        try:
            return success(get_app_host().enrich_skin(SkinService.get_skin(skin_id)))
        except ValueError as error:
            return failure(400, str(error))
        except Exception as error:
            return self.handle_exception("读取皮肤失败", error)

    def open_external_url(self, url: str) -> Dict[str, Any]:
        """打开允许的外部链接。"""
        try:
            parsed_url = urlparse(str(url))
            if parsed_url.scheme != "https" or parsed_url.hostname not in ALLOWED_EXTERNAL_HOSTS:
                return failure(400, "链接不在允许范围内")
            webbrowser.open(parsed_url.geturl())
            return success(None)
        except Exception as error:
            return self.handle_exception("打开链接失败", error)

    def open_app_location(self) -> Dict[str, Any]:
        """打开程序所在目录。"""
        try:
            os.startfile(str(app_config.BASE_DIR))
            return success({"path": str(app_config.BASE_DIR)})
        except Exception as error:
            return self.handle_exception("打开程序位置失败", error)

    def get_author_info(self) -> Dict[str, Any]:
        """返回作者与版权信息。"""
        return success(
            {
                "author": app_config.APP_AUTHOR,
                "company": app_config.APP_COMPANY,
                "website": app_config.APP_WEBSITE,
                "version": app_config.APP_VERSION,
                "path": str(app_config.BASE_DIR),
            }
        )

    def get_changelog(self) -> Dict[str, Any]:
        """返回版本更新记录。"""
        return success(RELEASE_NOTES)

    def report_client_error(self, message: str, stack: str = "") -> Dict[str, Any]:
        """记录前端错误。"""
        LOGGER.warning(
            "前端错误[%s]：%s | %s",
            self.window_key,
            str(message)[:500],
            str(stack)[:2000],
        )
        return success(None)

    def handle_exception(self, action: str, error: Exception) -> Dict[str, Any]:
        """统一记录并返回内部错误。"""
        LOGGER.exception("%s[%s]：%s", action, self.window_key, error)
        return failure(500, "操作失败，请查看日志")


class WebHost:
    """应用窗口宿主。"""

    def __init__(self, config_data: Dict[str, Any]) -> None:
        self.config_data = config_data
        self.windows: Dict[str, Any] = {WINDOW_MAIN: None}
        for window_key in CHILD_WINDOWS:
            self.windows[window_key] = None
        self.active_child = ""
        self.settings_open = False
        self.allow_close = False
        self.last_encouragement = ""
        self.pending_opacity_undo = None
        self.console_handler = None
        self.interrupting = False
        self.logger = get_logger(__name__)
        set_app_host(self)

    @property
    def main_window(self) -> Any:
        """返回主窗口。"""
        return self.windows.get(WINDOW_MAIN)

    def get_window(self, window_key: str) -> Any:
        """返回指定窗口。"""
        window = self.windows.get(window_key)
        if window is None:
            raise RuntimeError(f"窗口不存在：{window_key}")
        return window

    def start(self) -> None:
        """创建主窗口并启动 GUI 循环。"""
        window_data = self.config_data.get("window", {})
        appearance = self.config_data.get("appearance", {})
        width = max(320, int(window_data.get("width", 960)))
        height = max(200, int(window_data.get("height", 560)))
        dpi_scale = win32_window.get_dpi_scale()
        x_value, y_value = win32_window.build_main_position(
            width,
            height,
            window_data.get("x"),
            window_data.get("y"),
        )
        self.windows[WINDOW_MAIN] = webview.create_window(
            app_config.APP_NAME,
            url=str(app_config.WEB_DIR / "index.html"),
            js_api=JsApi(WINDOW_MAIN),
            width=max(320, int(width / dpi_scale)),
            height=max(200, int(height / dpi_scale)),
            x=int(x_value / dpi_scale),
            y=int(y_value / dpi_scale),
            min_size=(320, 200),
            frameless=True,
            easy_drag=False,
            resizable=False,
            background_color=str(appearance.get("background_color", "#0b1220")),
            on_top=False,
            confirm_close=False,
            shadow=False,
            zoomable=False,
            text_select=True,
        )
        main_window = self.windows[WINDOW_MAIN]
        main_window.events.resized += self.handle_resized
        main_window.events.moved += self.handle_moved
        main_window.events.minimized += self.handle_minimized
        main_window.events.loaded += self.handle_loaded
        main_window.events.closing += self.handle_closing
        main_window.events.closed += self.handle_closed
        self.install_interrupt_handler()
        webview.start(
            self.after_start,
            main_window,
            gui="edgechromium",
            debug=False,
            storage_path=(
                str(app_config.DATA_DIR / "webview")
                if app_config.IS_FROZEN
                else None
            ),
        )
        WindowStateService.stop_bottom_keeper()

    def install_interrupt_handler(self) -> None:
        """安装 Ctrl+C 退出处理。"""
        try:
            signal.signal(signal.SIGINT, self.handle_interrupt)
        except Exception as error:
            self.logger.warning("安装 Ctrl+C 信号处理失败：%s", error)
        try:
            handler_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

            def console_handler(ctrl_type: int) -> bool:
                if ctrl_type in (0, 1):
                    self.handle_interrupt(int(ctrl_type), None)
                    return True
                return False

            self.console_handler = handler_type(console_handler)
            set_console_handler = ctypes.windll.kernel32.SetConsoleCtrlHandler
            set_console_handler.argtypes = [handler_type, wintypes.BOOL]
            set_console_handler.restype = wintypes.BOOL
            set_console_handler(self.console_handler, True)
        except Exception as error:
            self.logger.warning("安装控制台 Ctrl+C 处理失败：%s", error)

    def handle_interrupt(self, signum: int, frame: Any) -> None:
        """响应终端 Ctrl+C。"""
        if self.interrupting:
            return
        self.interrupting = True
        self.logger.info("收到 Ctrl+C，正在退出应用")
        worker = threading.Thread(target=self.force_interrupt_exit, daemon=True)
        worker.start()

    def force_interrupt_exit(self) -> None:
        """尝试关闭窗口，超时后强制结束进程。"""
        self.allow_close = True
        WindowStateService.is_closing = True
        threading.Thread(target=self.shutdown, daemon=True).start()
        time.sleep(0.7)
        os._exit(0)

    def after_start(self, window: Any) -> None:
        """GUI 启动后初始化窗口状态。"""
        WindowStateService.initialize(window, self.config_data)

    def open_settings_page(self, window_key: str) -> None:
        """直接显示指定设置页。"""
        if window_key not in CHILD_WINDOWS:
            raise ValueError("未知的设置页")
        self.settings_open = True
        WindowStateService.enter_settings_mode()
        try:
            self.transition_to(window_key)
        except Exception:
            self.settings_open = False
            WindowStateService.settings_open = False
            raise

    def open_child_window(self, window_key: str) -> None:
        """显示设置流程中的子窗口。"""
        if not self.settings_open:
            raise PermissionError("请先进入设置")
        self.transition_to(window_key)

    def transition_to(self, window_key: str) -> None:
        """切换到指定子窗口。"""
        if self.active_child and self.active_child != window_key:
            self.hide_child(self.active_child)
        self.show_child(window_key)

    def back_to_settings(self) -> None:
        """关闭当前设置页并返回主界面。"""
        self.leave_settings()

    def leave_settings(self) -> None:
        """关闭所有设置窗口并恢复主窗口。"""
        for window_key in CHILD_WINDOWS:
            self.hide_child(window_key)
        self.active_child = ""
        self.settings_open = False
        if self.main_window is not None:
            WindowStateService.leave_settings_mode(self.main_window, self.config_data)
            self.notify_main_refresh()
        pending_undo = self.pending_opacity_undo
        self.pending_opacity_undo = None
        if pending_undo:
            self.notify_opacity_undo(
                float(pending_undo["previous"]),
                int(pending_undo["seconds"]),
            )

    def notify_opacity_undo(self, previous_opacity: float, seconds: int) -> None:
        """通知主界面显示透明度撤销提示。"""
        if self.main_window is None:
            return
        try:
            previous_value = json.dumps(float(previous_opacity))
            seconds_value = int(seconds)
            self.main_window.evaluate_js(
                f"window.appEvents && window.appEvents.onOpacityUndo({previous_value}, {seconds_value});"
            )
        except Exception as error:
            self.logger.debug("通知透明度撤销失败：%s", error)

    def request_child_close(self, window_key: str) -> None:
        """处理子窗口关闭请求。"""
        if window_key not in CHILD_WINDOWS:
            return
        worker = threading.Thread(
            target=self.run_child_close,
            args=(window_key,),
            daemon=True,
            name=f"close-{window_key}",
        )
        worker.start()

    def run_child_close(self, window_key: str) -> None:
        """在后台线程完成子窗口关闭跳转。"""
        time.sleep(0.05)
        if WindowStateService.is_closing:
            return
        self.leave_settings()

    def create_child_window(self, window_key: str) -> Any:
        """按需创建子窗口。"""
        css_width, css_height, physical_x, physical_y, physical_width, physical_height, dpi_scale = (
            self.build_child_geometry(window_key)
        )
        child = webview.create_window(
            f"{WINDOW_TITLES[window_key]} - {app_config.APP_NAME}",
            url=str(app_config.WEB_DIR / WINDOW_VIEWS[window_key]),
            js_api=JsApi(window_key),
            width=css_width,
            height=css_height,
            x=int(physical_x / dpi_scale),
            y=int(physical_y / dpi_scale),
            min_size=(360, 300),
            hidden=False,
            frameless=True,
            easy_drag=False,
            resizable=window_key == WINDOW_EDIT,
            background_color="#0b1220",
            on_top=True,
            confirm_close=False,
            shadow=False,
            zoomable=False,
            text_select=True,
        )
        if child is None:
            raise RuntimeError("窗口创建失败")
        child.events.loaded += self.build_child_loaded_handler(window_key)
        child.events.closing += self.build_child_closing_handler(window_key)
        child.events.closed += self.build_child_closed_handler(window_key)
        self.windows[window_key] = child
        self.active_child = window_key
        win32_window.set_window_rect(
            child,
            physical_x,
            physical_y,
            physical_width,
            physical_height,
        )
        win32_window.set_topmost(child, True)
        win32_window.bring_to_front(child)
        return child

    def build_child_loaded_handler(self, window_key: str) -> Any:
        """构造子窗口加载完成事件。"""
        def handle_loaded() -> None:
            child = self.windows.get(window_key)
            if child is None:
                return
            win32_window.set_topmost(child, True)
            win32_window.bring_to_front(child)
        return handle_loaded

    def build_child_closing_handler(self, window_key: str) -> Any:
        """构造子窗口关闭拦截事件。"""
        def handle_closing() -> bool:
            if self.allow_close or WindowStateService.is_closing:
                return True
            child = self.windows.get(window_key)
            if child is not None:
                try:
                    child.evaluate_js(
                        "window.workspaceEvents && window.workspaceEvents.requestClose();"
                    )
                    return False
                except Exception:
                    pass
            self.request_child_close(window_key)
            return False
        return handle_closing

    def build_child_closed_handler(self, window_key: str) -> Any:
        """构造子窗口销毁事件。"""
        def handle_closed() -> None:
            if self.windows.get(window_key) is not None:
                self.windows[window_key] = None
            if self.active_child == window_key:
                self.active_child = ""
        return handle_closed

    def build_child_geometry(self, window_key: str) -> Any:
        """计算子窗口位置与大小。"""
        work_area = win32_window.get_work_area()
        work_width = max(640, work_area["right"] - work_area["left"])
        work_height = max(480, work_area["bottom"] - work_area["top"])
        dpi_scale = win32_window.get_dpi_scale()
        if window_key == WINDOW_EDIT:
            desired_width, desired_height = 1580, 860
        elif window_key == WINDOW_SCHEDULE:
            desired_width, desired_height = 820, 680
        else:
            desired_width, desired_height = 520, 560
        css_width = min(desired_width, max(320, int(work_width / dpi_scale)))
        css_height = min(desired_height, max(240, int(work_height / dpi_scale)))
        physical_width = max(1, int(css_width * dpi_scale))
        physical_height = max(1, int(css_height * dpi_scale))
        physical_x, physical_y = win32_window.build_centered_position(
            physical_width,
            physical_height,
        )
        return (
            css_width,
            css_height,
            physical_x,
            physical_y,
            physical_width,
            physical_height,
            dpi_scale,
        )

    def show_child(self, window_key: str) -> None:
        """显示子窗口。"""
        child = self.windows.get(window_key)
        if child is None:
            self.create_child_window(window_key)
            return
        try:
            child.show()
            if getattr(child, "minimized", False):
                child.restore()
            win32_window.set_topmost(child, True)
            win32_window.bring_to_front(child)
            self.active_child = window_key
            child.evaluate_js("window.workspaceEvents && window.workspaceEvents.onShown();")
        except Exception as error:
            self.logger.warning("显示窗口失败[%s]：%s", window_key, error)

    def hide_child(self, window_key: str) -> None:
        """隐藏子窗口。"""
        child = self.windows.get(window_key)
        if child is None:
            return
        try:
            child.hide()
        except Exception as error:
            self.logger.warning("隐藏窗口失败[%s]：%s", window_key, error)
        if self.active_child == window_key:
            self.active_child = ""

    def apply_saved_window(self) -> None:
        """保存设置后立即应用主窗口状态。"""
        if self.main_window is not None and not WindowStateService.is_closing:
            try:
                WindowStateService.apply_main_window(self.main_window, self.config_data)
            except Exception as error:
                self.logger.warning("应用窗口设置失败：%s", error)

    def notify_main_refresh(self) -> None:
        """通知主窗口刷新显示。"""
        if self.main_window is None:
            return
        try:
            self.main_window.evaluate_js(
                "window.appEvents && window.appEvents.onSettingsSaved();"
            )
        except Exception as error:
            self.logger.debug("通知主窗口刷新失败：%s", error)

    def shutdown(self) -> None:
        """关闭所有窗口并退出应用。"""
        self.allow_close = True
        WindowStateService.is_closing = True
        for window_key in CHILD_WINDOWS:
            child = self.windows.get(window_key)
            if child is None:
                continue
            try:
                child.destroy()
            except Exception as error:
                self.logger.debug("销毁子窗口失败[%s]：%s", window_key, error)
            self.windows[window_key] = None
        WindowStateService.close_after_delay(self.main_window, 0.15)

    def handle_resized(self, *args: Any) -> None:
        """窗口大小变化后延迟保存。"""
        if self.settings_open:
            return
        WindowStateService.schedule_save_bounds(self.main_window, self.config_data)

    def handle_moved(self, *args: Any) -> None:
        """窗口移动后延迟保存。"""
        if self.settings_open:
            return
        WindowStateService.schedule_save_bounds(self.main_window, self.config_data)

    def handle_minimized(self, *args: Any) -> None:
        """阻止主窗口被最小化。"""
        if self.allow_close or WindowStateService.is_closing:
            return
        try:
            win32_window.restore_window(self.main_window)
        except Exception as error:
            self.logger.debug("恢复最小化窗口失败：%s", error)

    def handle_loaded(self) -> None:
        """页面加载完成时恢复主窗口状态。"""
        if not self.settings_open and self.main_window is not None:
            WindowStateService.apply_main_window(self.main_window, self.config_data)

    def handle_closing(self) -> bool:
        """拦截系统关闭并改为密码关闭。"""
        if self.allow_close or WindowStateService.is_closing:
            return True
        if SecurityService.is_tampered(self.config_data):
            self.logger.warning("安全配置损坏，允许系统关闭")
            return True
        if not SecurityService.has_password(self.config_data):
            self.logger.info("尚未设置管理密码，允许系统关闭")
            return True
        try:
            self.main_window.evaluate_js("window.appEvents && window.appEvents.requestClose();")
        except Exception as error:
            self.logger.warning("请求密码关闭失败：%s", error)
        return False

    def handle_closed(self) -> None:
        """窗口关闭后清理后台线程与子窗口。"""
        WindowStateService.stop_bottom_keeper()
        for window_key in CHILD_WINDOWS:
            child = self.windows.get(window_key)
            if child is None:
                continue
            try:
                child.destroy()
            except Exception as error:
                self.logger.debug("清理子窗口失败[%s]：%s", window_key, error)
            self.windows[window_key] = None
        self.logger.info("应用窗口已关闭")

    def get_main_canvas_size(self) -> Dict[str, Any]:
        """返回主窗口页面的实际 CSS 尺寸。"""
        window_data = self.config_data.get("window", {})
        fallback = {
            "width": max(1, int(window_data.get("width", 960))),
            "height": max(1, int(window_data.get("height", 560))),
            "dpr": 1.0,
        }
        if self.main_window is None:
            return fallback
        try:
            metrics = self.main_window.evaluate_js(
                "({width: Math.round(window.innerWidth), height: Math.round(window.innerHeight), dpr: window.devicePixelRatio || 1})"
            )
            if isinstance(metrics, str):
                metrics = json.loads(metrics)
            if isinstance(metrics, dict) and int(metrics.get("width", 0)) > 0:
                return {
                    "width": int(metrics["width"]),
                    "height": int(metrics["height"]),
                    "dpr": float(metrics.get("dpr", 1.0)),
                }
        except Exception as error:
            self.logger.debug("读取主窗口 CSS 尺寸失败：%s", error)
        return fallback

    def get_state(self) -> Dict[str, Any]:
        """返回公开状态。"""
        state = SettingsService.build_public_state(self.config_data, self.last_encouragement)
        self.last_encouragement = str(state.get("encouragement", ""))
        return state

    def refresh_dashboard(self) -> Dict[str, Any]:
        """刷新倒计时与标语。"""
        dashboard = CountdownService.get_dashboard(self.config_data, self.last_encouragement)
        self.last_encouragement = str(dashboard.get("encouragement", ""))
        dashboard["schedule_status"] = ScheduleService.get_status(self.config_data)
        return dashboard

    def enrich_skin(self, skin_data: Dict[str, Any]) -> Dict[str, Any]:
        """为皮肤中的图片补充 data URL。"""
        enriched = copy.deepcopy(skin_data)
        appearance = enriched.get("appearance", {})
        if isinstance(appearance, dict):
            appearance["background_image_url"] = MediaService.get_asset_data_url(
                str(appearance.get("background_image", ""))
            )
        elements = enriched.get("elements", [])
        if isinstance(elements, list):
            for element in elements:
                if isinstance(element, dict):
                    element["image_url"] = MediaService.get_asset_data_url(
                        str(element.get("image_path", ""))
                    )
        return enriched

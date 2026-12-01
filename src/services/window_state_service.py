"""窗口模式、透明度、置底与临时关闭业务。"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any, Dict, Optional

from ..utils.log_util.logger import get_logger
from ..utils.window_util import win32_window
from .settings_service import SettingsService

class WindowStateService:
    """管理主窗口状态与临时关闭流程。"""

    BOTTOM_CHECK_INTERVAL = 2.0
    HIDE_DELAY_SECONDS = 1.2
    BOUNDS_SAVE_DELAY_SECONDS = 0.8
    OPACITY_WARNING_THRESHOLD = 0.5
    main_window: Any = None
    settings_open = False
    modal_open = False
    is_closing = False
    bottom_stop_event = threading.Event()
    bottom_thread: Optional[threading.Thread] = None
    hide_timer: Optional[threading.Timer] = None
    reopen_timer: Optional[threading.Timer] = None
    bounds_timer: Optional[threading.Timer] = None

    @classmethod
    def initialize(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """初始化主窗口状态。"""
        cls.main_window = window
        cls.settings_open = False
        cls.modal_open = False
        cls.is_closing = False
        cls.apply_main_window(window, config_data)
        cls.start_bottom_keeper(window, config_data)
        get_logger(__name__).info("主窗口已初始化")

    @classmethod
    def apply_main_window(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """按配置恢复主窗口大小、位置、透明度与层级。"""
        window_data = config_data.get("window", {})
        width = max(320, int(window_data.get("width", 960)))
        height = max(200, int(window_data.get("height", 560)))
        x_value, y_value = win32_window.build_main_position(
            width,
            height,
            window_data.get("x"),
            window_data.get("y"),
        )

        try:
            if win32_window.is_zoomed(window):
                win32_window.restore_window(window)
            win32_window.set_window_rect(window, x_value, y_value, width, height)
            win32_window.disable_minimize(window)
        except Exception as error:
            get_logger(__name__).warning("窗口位置应用失败：%s", error)

        win32_window.set_topmost(window, False)
        win32_window.set_window_alpha(window, float(window_data.get("opacity", 1.0)))
        if bool(window_data.get("always_bottom", True)):
            win32_window.send_to_bottom(window)
        else:
            win32_window.raise_window(window)

    @classmethod
    def start_bottom_keeper(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """启动置底维护线程。"""
        if cls.bottom_thread is not None and cls.bottom_thread.is_alive():
            return
        cls.bottom_stop_event.clear()
        cls.bottom_thread = threading.Thread(
            target=cls.bottom_loop,
            args=(window, config_data),
            daemon=True,
            name="window-bottom-keeper",
        )
        cls.bottom_thread.start()

    @classmethod
    def bottom_loop(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """周期性将主窗口置于底层。"""
        logger = get_logger(__name__)
        while not cls.bottom_stop_event.wait(cls.BOTTOM_CHECK_INTERVAL):
            if cls.is_closing or cls.settings_open or cls.modal_open:
                continue
            try:
                if getattr(window, "hidden", False) or getattr(window, "minimized", False):
                    continue
                if win32_window.is_zoomed(window):
                    continue
                window_data = config_data.get("window", {})
                if bool(window_data.get("always_bottom", True)):
                    win32_window.send_to_bottom(window)
            except Exception as error:
                logger.debug("置底检查跳过：%s", error)

    @classmethod
    def stop_bottom_keeper(cls) -> None:
        """停止置底维护线程。"""
        cls.bottom_stop_event.set()
        cls.bottom_thread = None

    @classmethod
    def enter_settings_mode(cls) -> None:
        """标记进入设置流程，暂停主窗口位置保存。"""
        cls.settings_open = True
        cls.cancel_bounds_timer()

    @classmethod
    def leave_settings_mode(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """退出设置流程并恢复主窗口状态。"""
        cls.settings_open = False
        cls.apply_main_window(window, config_data)

    @classmethod
    def set_opacity(cls, window: Any, opacity: float) -> None:
        """设置窗口透明度。"""
        win32_window.set_window_alpha(window, opacity)

    @classmethod
    def minimize_window(cls, window: Any) -> None:
        """最小化窗口。"""
        try:
            win32_window.minimize_window(window)
        except Exception as error:
            get_logger(__name__).warning("最小化失败：%s", error)

    @classmethod
    def toggle_maximize_window(cls, window: Any, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """切换最大化状态。"""
        is_maximized = False
        try:
            if win32_window.is_zoomed(window):
                win32_window.restore_window(window)
                is_maximized = False
            else:
                win32_window.maximize_window(window)
                win32_window.raise_window(window)
                is_maximized = True
        except Exception as error:
            get_logger(__name__).warning("最大化切换失败：%s", error)
            is_maximized = win32_window.is_zoomed(window)

        if (
            window is cls.main_window
            and not cls.settings_open
            and not is_maximized
            and bool(config_data.get("window", {}).get("always_bottom", True))
        ):
            win32_window.send_to_bottom(window)
        return {"maximized": is_maximized}

    @classmethod
    def move_window(cls, window: Any, x_value: int, y_value: int) -> Dict[str, int]:
        """移动窗口并限制可见区域。"""
        bounds = win32_window.get_window_bounds(window)
        width = int(bounds.get("width", 0) or 0)
        height = int(bounds.get("height", 0) or 0)
        x_final, y_final = win32_window.clamp_position(int(x_value), int(y_value), width, height)
        win32_window.set_window_rect(window, x_final, y_final, width, height)
        return {"x": x_final, "y": y_final}

    @classmethod
    def get_bounds(cls, window: Any) -> Dict[str, int]:
        """获取当前窗口边界。"""
        return win32_window.get_window_bounds(window)

    @classmethod
    def get_window_state(cls, window: Any) -> Dict[str, Any]:
        """返回窗口位置、大小与最大化状态。"""
        state = win32_window.get_window_bounds(window)
        state["maximized"] = win32_window.is_zoomed(window)
        state["minimized"] = bool(getattr(window, "minimized", False))
        return state

    @classmethod
    def schedule_save_bounds(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """延迟保存窗口位置，避免拖动时频繁写盘。"""
        if cls.settings_open or cls.is_closing:
            return
        cls.cancel_bounds_timer()
        cls.bounds_timer = threading.Timer(
            cls.BOUNDS_SAVE_DELAY_SECONDS,
            cls.save_bounds,
            args=(window, config_data),
        )
        cls.bounds_timer.daemon = True
        cls.bounds_timer.start()

    @classmethod
    def save_bounds(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """保存窗口当前位置与大小。"""
        if cls.settings_open or cls.is_closing:
            return
        if win32_window.is_zoomed(window) or bool(getattr(window, "minimized", False)):
            return
        try:
            bounds = cls.get_bounds(window)
            SettingsService.update_window_bounds(config_data, bounds)
        except Exception as error:
            get_logger(__name__).warning("窗口位置保存失败：%s", error)

    @classmethod
    def cancel_bounds_timer(cls) -> None:
        """取消待执行的窗口位置保存。"""
        if cls.bounds_timer is not None:
            cls.bounds_timer.cancel()
            cls.bounds_timer = None

    @classmethod
    def cancel_close_timers(cls) -> None:
        """取消临时关闭相关计时器。"""
        if cls.hide_timer is not None:
            cls.hide_timer.cancel()
            cls.hide_timer = None
        if cls.reopen_timer is not None:
            cls.reopen_timer.cancel()
            cls.reopen_timer = None

    @classmethod
    def temporarily_close(
        cls,
        window: Any,
        config_data: Dict[str, Any],
        reopen_at: datetime,
    ) -> None:
        """延迟隐藏窗口，并在指定时间自动恢复。"""
        cls.cancel_close_timers()
        hide_timer = threading.Timer(cls.HIDE_DELAY_SECONDS, cls.hide_window, args=(window,))
        hide_timer.daemon = True
        cls.hide_timer = hide_timer
        hide_timer.start()

        delay_seconds = max(0.0, (reopen_at - datetime.now()).total_seconds())
        reopen_timer = threading.Timer(
            delay_seconds,
            cls.reopen_window,
            args=(window, config_data),
        )
        reopen_timer.daemon = True
        cls.reopen_timer = reopen_timer
        reopen_timer.start()
        get_logger(__name__).info("窗口已安排临时关闭，恢复时间：%s", reopen_at.isoformat(timespec="seconds"))

    @classmethod
    def hide_window(cls, window: Any) -> None:
        """隐藏主窗口。"""
        try:
            window.hide()
        except Exception as error:
            get_logger(__name__).warning("隐藏窗口失败：%s", error)

    @classmethod
    def reopen_window(cls, window: Any, config_data: Dict[str, Any]) -> None:
        """恢复主窗口并通知前端刷新。"""
        try:
            window.show()
            if getattr(window, "minimized", False):
                window.restore()
            cls.apply_main_window(window, config_data)
            window.evaluate_js("window.appEvents && window.appEvents.onReopened();")
            get_logger(__name__).info("窗口已按时间表自动恢复")
        except Exception as error:
            get_logger(__name__).error("自动恢复窗口失败：%s", error)

    @classmethod
    def close_after_delay(cls, window: Any, delay_seconds: float = 0.25) -> None:
        """延迟关闭窗口，确保前端先收到响应。"""
        close_timer = threading.Timer(delay_seconds, cls.close_window, args=(window,))
        close_timer.daemon = True
        close_timer.start()

    @classmethod
    def close_window(cls, window: Any) -> None:
        """关闭应用窗口并清理后台线程。"""
        cls.is_closing = True
        cls.cancel_close_timers()
        cls.cancel_bounds_timer()
        cls.stop_bottom_keeper()
        try:
            window.destroy()
        except Exception as error:
            get_logger(__name__).warning("关闭窗口失败：%s", error)

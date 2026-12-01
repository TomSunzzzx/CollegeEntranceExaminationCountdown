"""Windows 原生窗口控制工具。"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Any, Dict, Optional, Tuple

HWND_BOTTOM = 1
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_MINIMIZEBOX = 0x00020000
WS_EX_LAYERED = 0x00080000
LWA_ALPHA = 0x00000002
SWP_FRAMECHANGED = 0x0020

SPI_GETWORKAREA = 0x0030

SW_HIDE = 0
SW_SHOW = 5
SW_MINIMIZE = 6
SW_RESTORE = 9
SW_MAXIMIZE = 3


def get_user32() -> Any:
    """返回 user32 句柄。"""
    return ctypes.windll.user32


def enable_dpi_awareness() -> None:
    """启用进程 DPI 感知，保证窗口与 WebView 尺寸一致。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_hwnd(window: Any) -> int:
    """从 pywebview 窗口对象提取 HWND。"""
    native = getattr(window, "native", None)
    handle = getattr(native, "Handle", None)
    if handle is None:
        return 0
    if hasattr(handle, "ToInt64"):
        return int(handle.ToInt64())
    try:
        return int(handle)
    except (TypeError, ValueError):
        return 0


def get_screen_size() -> Tuple[int, int]:
    """返回主屏幕逻辑尺寸。"""
    user32 = get_user32()
    return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))


def get_dpi_scale() -> float:
    """返回系统 DPI 缩放比例。"""
    try:
        dpi_value = int(get_user32().GetDpiForSystem())
    except Exception:
        dpi_value = 96
    if dpi_value <= 0:
        dpi_value = 96
    return max(1.0, dpi_value / 96.0)


def get_work_area() -> Dict[str, int]:
    """返回主屏幕工作区。"""
    user32 = get_user32()
    rect = wintypes.RECT()
    if not user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
        width, height = get_screen_size()
        return {"left": 0, "top": 0, "right": width, "bottom": height}
    return {
        "left": int(rect.left),
        "top": int(rect.top),
        "right": int(rect.right),
        "bottom": int(rect.bottom),
    }


def send_to_bottom(window: Any) -> bool:
    """将窗口置于所有普通窗口下方。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
    return bool(get_user32().SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(HWND_BOTTOM), 0, 0, 0, 0, flags))


def bring_to_front(window: Any) -> bool:
    """将窗口置于最前。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
    return bool(get_user32().SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(HWND_TOPMOST), 0, 0, 0, 0, flags))


def raise_window(window: Any) -> bool:
    """将窗口提升到普通窗口最前，不改变置顶状态。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
    return bool(get_user32().SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(0), 0, 0, 0, 0, flags))


def set_topmost(window: Any, is_topmost: bool) -> bool:
    """设置或取消窗口置顶。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    insert_after = HWND_TOPMOST if is_topmost else HWND_NOTOPMOST
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
    return bool(get_user32().SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(insert_after), 0, 0, 0, 0, flags))


def set_window_alpha(window: Any, opacity: float) -> bool:
    """设置窗口透明度，透明度范围 0.2 到 1.0。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    clamped_opacity = max(0.2, min(1.0, float(opacity)))
    user32 = get_user32()
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if clamped_opacity >= 0.999:
        if style & WS_EX_LAYERED:
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style & ~WS_EX_LAYERED)
            user32.SetWindowPos(ctypes.c_void_p(hwnd), 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | 0x0020)
        return True
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
    alpha = int(round(clamped_opacity * 255))
    return bool(user32.SetLayeredWindowAttributes(hwnd, 0, alpha, LWA_ALPHA))


def set_window_rect(window: Any, x: int, y: int, width: int, height: int) -> bool:
    """使用原生接口设置窗口位置与大小。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    flags = SWP_NOZORDER | SWP_NOACTIVATE
    return bool(
        get_user32().SetWindowPos(
            ctypes.c_void_p(hwnd),
            ctypes.c_void_p(0),
            int(x),
            int(y),
            max(1, int(width)),
            max(1, int(height)),
            flags,
        )
    )


def show_window(window: Any) -> bool:
    """显示窗口。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    return bool(get_user32().ShowWindow(hwnd, SW_SHOW))


def hide_window(window: Any) -> bool:
    """隐藏窗口。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    return bool(get_user32().ShowWindow(hwnd, SW_HIDE))


def is_zoomed(window: Any) -> bool:
    """判断窗口是否已最大化。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return bool(getattr(window, "maximized", False))
    return bool(get_user32().IsZoomed(hwnd))


def maximize_window(window: Any) -> bool:
    """最大化窗口。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    return bool(get_user32().ShowWindow(hwnd, SW_MAXIMIZE))


def restore_window(window: Any) -> bool:
    """还原窗口。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    return bool(get_user32().ShowWindow(hwnd, SW_RESTORE))


def minimize_window(window: Any) -> bool:
    """最小化窗口。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    return bool(get_user32().ShowWindow(hwnd, SW_MINIMIZE))


def disable_minimize(window: Any) -> bool:
    """移除窗口最小化能力。"""
    hwnd = get_hwnd(window)
    if not hwnd:
        return False
    user32 = get_user32()
    style = user32.GetWindowLongW(hwnd, GWL_STYLE)
    user32.SetWindowLongW(hwnd, GWL_STYLE, style & ~WS_MINIMIZEBOX)
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
    return bool(
        user32.SetWindowPos(
            ctypes.c_void_p(hwnd),
            ctypes.c_void_p(0),
            0,
            0,
            0,
            0,
            flags,
        )
    )


def activate_window(window: Any) -> bool:
    """激活窗口。"""
    native = getattr(window, "native", None)
    activate = getattr(native, "Activate", None)
    if callable(activate):
        try:
            activate()
            return True
        except Exception:
            return False
    return False


def show_error_message(title: str, message: str) -> None:
    """显示原生错误消息框。"""
    try:
        ctypes.windll.user32.MessageBoxW(0, str(message), str(title), 0x00000010)
    except Exception:
        pass


def show_info_message(title: str, message: str) -> None:
    """显示原生信息消息框。"""
    try:
        ctypes.windll.user32.MessageBoxW(0, str(message), str(title), 0x00000040)
    except Exception:
        pass


def get_window_bounds(window: Any) -> Dict[str, int]:
    """返回窗口在屏幕上的物理位置与大小。"""
    hwnd = get_hwnd(window)
    if hwnd:
        rect = wintypes.RECT()
        if get_user32().GetWindowRect(hwnd, ctypes.byref(rect)):
            return {
                "x": int(rect.left),
                "y": int(rect.top),
                "width": int(rect.right - rect.left),
                "height": int(rect.bottom - rect.top),
            }
    return {
        "x": int(getattr(window, "x", 0) or 0),
        "y": int(getattr(window, "y", 0) or 0),
        "width": int(getattr(window, "width", 0) or 0),
        "height": int(getattr(window, "height", 0) or 0),
    }


def clamp_position(x: int, y: int, width: int, height: int) -> Tuple[int, int]:
    """限制窗口位置，保证标题区域可见。"""
    work_area = get_work_area()
    min_visible = 80
    min_x = work_area["left"] - width + min_visible
    max_x = work_area["right"] - min_visible
    min_y = work_area["top"]
    max_y = work_area["bottom"] - min_visible
    return max(min_x, min(max_x, int(x))), max(min_y, min(max_y, int(y)))


def build_main_position(width: int, height: int, x: Optional[int], y: Optional[int]) -> Tuple[int, int]:
    """计算主窗口位置，默认屏幕居中。"""
    work_area = get_work_area()
    work_width = work_area["right"] - work_area["left"]
    work_height = work_area["bottom"] - work_area["top"]
    if x is None:
        x = work_area["left"] + max(0, (work_width - width) // 2)
    if y is None:
        y = work_area["top"] + max(0, (work_height - height) // 2)
    return clamp_position(int(x), int(y), width, height)


def build_centered_position(width: int, height: int) -> Tuple[int, int]:
    """计算居中位置。"""
    work_area = get_work_area()
    work_width = work_area["right"] - work_area["left"]
    work_height = work_area["bottom"] - work_area["top"]
    x = work_area["left"] + max(0, (work_width - width) // 2)
    y = work_area["top"] + max(0, (work_height - height) // 2)
    return int(x), int(y)

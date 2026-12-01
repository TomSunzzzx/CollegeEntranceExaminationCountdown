"""配置字段校验与标准化。"""

from __future__ import annotations

import re
import uuid
from datetime import date
from typing import Any, Dict, List

from ...app import config as app_config
from ..image_util.image_loader import resolve_asset_path

COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")
ELEMENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
FONT_PATTERN = re.compile(r"^[^;{}<>\\\r\n]{1,100}$")

ALLOWED_ELEMENT_TYPES = {"text", "days", "encouragement", "image"}
ALLOWED_ALIGNMENTS = {"left", "center", "right"}
ALLOWED_OBJECT_FITS = {"contain", "cover"}
MAX_ELEMENTS = 100
MAX_ENCOURAGEMENTS = 200
MAX_ENCOURAGEMENT_LENGTH = 300


def ensure_number(value: Any, field_name: str, minimum: float, maximum: float) -> float:
    """校验数字范围。"""
    try:
        number_value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name}必须是数字")
    if number_value < minimum or number_value > maximum:
        raise ValueError(f"{field_name}必须在 {minimum} 到 {maximum} 之间")
    return number_value


def ensure_integer(value: Any, field_name: str, minimum: int, maximum: int) -> int:
    """校验整数范围。"""
    try:
        number_value = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name}必须是整数")
    if number_value < minimum or number_value > maximum:
        raise ValueError(f"{field_name}必须在 {minimum} 到 {maximum} 之间")
    return number_value


def validate_color(value: Any, field_name: str, default_color: str) -> str:
    """校验十六进制颜色。"""
    color_value = str(value or default_color).strip()
    if not COLOR_PATTERN.match(color_value):
        raise ValueError(f"{field_name}必须是 #RRGGBB 格式")
    return color_value.lower()


def validate_font_family(value: Any, default_font: str) -> str:
    """校验字体名称。"""
    font_value = str(value or default_font).strip()
    if not FONT_PATTERN.match(font_value):
        raise ValueError("字体名称包含非法字符")
    return font_value


def validate_image_reference(value: Any, field_name: str, allow_empty: bool = True) -> str:
    """校验图片资源引用。"""
    image_path = str(value or "").strip()
    if not image_path:
        if allow_empty:
            return ""
        raise ValueError(f"{field_name}不能为空")
    if not image_path.startswith("assets/"):
        raise ValueError(f"{field_name}必须位于资源目录")
    if resolve_asset_path(image_path, app_config.ASSETS_DIR) is None:
        raise ValueError(f"{field_name}指向的图片不存在")
    return image_path


def validate_exam(exam_data: Any) -> Dict[str, Any]:
    """校验考试配置。"""
    if not isinstance(exam_data, dict):
        raise ValueError("考试配置格式错误")
    month = ensure_integer(exam_data.get("month", 6), "考试月份", 1, 12)
    day = ensure_integer(exam_data.get("day", 7), "考试日期", 1, 31)
    try:
        date(2024, month, day)
    except ValueError:
        raise ValueError("考试日期无效")
    label = str(exam_data.get("label", "高考")).strip()
    if not label or len(label) > 20:
        raise ValueError("考试名称长度必须为 1 到 20 个字符")
    return {"label": label, "month": month, "day": day}


def validate_window(window_data: Any) -> Dict[str, Any]:
    """校验窗口配置。"""
    if not isinstance(window_data, dict):
        raise ValueError("窗口配置格式错误")
    width = ensure_integer(window_data.get("width", 960), "窗口宽度", 320, 3840)
    height = ensure_integer(window_data.get("height", 560), "窗口高度", 200, 2160)
    opacity = ensure_number(window_data.get("opacity", 1.0), "窗口透明度", 0.2, 1.0)
    raw_x = window_data.get("x")
    raw_y = window_data.get("y")
    x_value = None if raw_x in (None, "") else ensure_integer(raw_x, "窗口 X 坐标", -10000, 10000)
    y_value = None if raw_y in (None, "") else ensure_integer(raw_y, "窗口 Y 坐标", -10000, 10000)
    return {
        "width": width,
        "height": height,
        "x": x_value,
        "y": y_value,
        "opacity": round(opacity, 3),
        "always_bottom": bool(window_data.get("always_bottom", True)),
        "resizable": bool(window_data.get("resizable", True)),
    }


def validate_appearance(appearance_data: Any) -> Dict[str, Any]:
    """校验外观配置。"""
    if not isinstance(appearance_data, dict):
        raise ValueError("外观配置格式错误")
    background_type = str(appearance_data.get("background_type", "color"))
    if background_type not in ("color", "image"):
        raise ValueError("背景类型必须是 color 或 image")
    background_image = validate_image_reference(
        appearance_data.get("background_image", ""),
        "背景图片",
    )
    return {
        "background_type": background_type,
        "background_color": validate_color(
            appearance_data.get("background_color", "#0b1220"),
            "背景颜色",
            "#0b1220",
        ),
        "background_image": background_image,
        "background_overlay": round(
            ensure_number(appearance_data.get("background_overlay", 0.28), "背景遮罩", 0.0, 0.9),
            3,
        ),
        "text_color": validate_color(
            appearance_data.get("text_color", "#e2e8f0"),
            "文字颜色",
            "#e2e8f0",
        ),
        "accent_color": validate_color(
            appearance_data.get("accent_color", "#38bdf8"),
            "强调颜色",
            "#38bdf8",
        ),
        "font_family": validate_font_family(
            appearance_data.get("font_family", "Microsoft YaHei UI"),
            "Microsoft YaHei UI",
        ),
        "show_branding": bool(appearance_data.get("show_branding", True)),
    }


def build_element_defaults(element_type: str, element_id: str) -> Dict[str, Any]:
    """返回元素默认字段。"""
    type_names = {"text": "文本", "days": "倒计时", "encouragement": "标语", "image": "图片"}
    return {
        "id": element_id,
        "name": type_names.get(element_type, element_type),
        "type": element_type,
        "content": "",
        "x": 10.0,
        "y": 10.0,
        "width": 0.0,
        "height": 0.0,
        "font_size": 32,
        "font_family": "Microsoft YaHei UI",
        "color": "#e2e8f0",
        "weight": 600,
        "align": "left",
        "opacity": 1.0,
        "visible": True,
        "z_index": 10,
        "object_fit": "contain",
        "image_path": "",
    }


def validate_element(raw_element: Any, index: int) -> Dict[str, Any]:
    """校验单个元素。"""
    if not isinstance(raw_element, dict):
        raise ValueError(f"第 {index + 1} 个元素格式错误")

    element_type = str(raw_element.get("type", "text"))
    if element_type not in ALLOWED_ELEMENT_TYPES:
        raise ValueError(f"第 {index + 1} 个元素类型不支持")

    element_id = str(raw_element.get("id", "")).strip()
    if not element_id:
        element_id = f"element-{uuid.uuid4().hex[:10]}"
    if not ELEMENT_ID_PATTERN.match(element_id):
        raise ValueError(f"第 {index + 1} 个元素 ID 非法")

    defaults = build_element_defaults(element_type, element_id)
    name = str(raw_element.get("name", defaults["name"])).strip() or defaults["name"]
    if len(name) > 60:
        raise ValueError(f"第 {index + 1} 个元素名称过长")

    content = str(raw_element.get("content", ""))
    if len(content) > 2000:
        raise ValueError(f"第 {index + 1} 个元素内容过长")

    align = str(raw_element.get("align", "left"))
    if align not in ALLOWED_ALIGNMENTS:
        raise ValueError(f"第 {index + 1} 个元素对齐方式不支持")

    object_fit = str(raw_element.get("object_fit", "contain"))
    if object_fit not in ALLOWED_OBJECT_FITS:
        raise ValueError(f"第 {index + 1} 个元素填充方式不支持")

    image_path = validate_image_reference(
        raw_element.get("image_path", ""),
        f"第 {index + 1} 个元素图片",
        allow_empty=(element_type != "image"),
    )

    return {
        "id": element_id,
        "name": name,
        "type": element_type,
        "content": content,
        "x": round(ensure_number(raw_element.get("x", defaults["x"]), "元素 X 坐标", 0, 100), 2),
        "y": round(ensure_number(raw_element.get("y", defaults["y"]), "元素 Y 坐标", 0, 100), 2),
        "width": round(ensure_number(raw_element.get("width", 0), "元素宽度", 0, 100), 2),
        "height": round(ensure_number(raw_element.get("height", 0), "元素高度", 0, 100), 2),
        "font_size": ensure_integer(raw_element.get("font_size", 32), "字号", 8, 400),
        "font_family": validate_font_family(raw_element.get("font_family", defaults["font_family"]), defaults["font_family"]),
        "color": validate_color(raw_element.get("color", defaults["color"]), "文字颜色", defaults["color"]),
        "weight": ensure_integer(raw_element.get("weight", 600), "字重", 100, 900),
        "align": align,
        "opacity": round(ensure_number(raw_element.get("opacity", 1.0), "元素透明度", 0.05, 1.0), 3),
        "visible": bool(raw_element.get("visible", True)),
        "z_index": ensure_integer(raw_element.get("z_index", 10), "层级", 0, 999),
        "object_fit": object_fit,
        "image_path": image_path,
    }


def validate_elements(elements_data: Any) -> List[Dict[str, Any]]:
    """校验元素列表。"""
    if not isinstance(elements_data, (list, tuple)):
        raise ValueError("元素列表格式错误")
    if len(elements_data) > MAX_ELEMENTS:
        raise ValueError(f"元素数量不能超过 {MAX_ELEMENTS} 个")
    normalized: List[Dict[str, Any]] = []
    used_ids = set()
    for index, raw_element in enumerate(elements_data):
        element = validate_element(raw_element, index)
        if element["id"] in used_ids:
            raise ValueError("元素 ID 不能重复")
        used_ids.add(element["id"])
        normalized.append(element)
    return normalized


def validate_content(content_data: Any) -> Dict[str, Any]:
    """校验标语配置。"""
    if not isinstance(content_data, dict):
        raise ValueError("标语配置格式错误")
    raw_items = content_data.get("encouragements", [])
    if not isinstance(raw_items, (list, tuple)):
        raise ValueError("标语必须是列表")
    if len(raw_items) > MAX_ENCOURAGEMENTS:
        raise ValueError(f"标语数量不能超过 {MAX_ENCOURAGEMENTS} 条")
    normalized_items: List[str] = []
    for raw_item in raw_items:
        item_text = str(raw_item).strip()
        if len(item_text) > MAX_ENCOURAGEMENT_LENGTH:
            raise ValueError(f"单条标语不能超过 {MAX_ENCOURAGEMENT_LENGTH} 个字符")
        if item_text:
            normalized_items.append(item_text)
    return {"encouragements": normalized_items}


def validate_skin_payload(payload: Any) -> Dict[str, Any]:
    """校验皮肤文件内容。"""
    if not isinstance(payload, dict):
        raise ValueError("皮肤文件格式错误")
    name = str(payload.get("name", "未命名皮肤")).strip()
    if not name or len(name) > 40:
        raise ValueError("皮肤名称长度必须为 1 到 40 个字符")
    appearance = validate_appearance(payload.get("appearance", {}))
    elements = validate_elements(payload.get("elements", []))
    window_data = payload.get("window", {})
    if window_data:
        window_data = validate_window(window_data)
    else:
        window_data = {}
    return {
        "version": 2,
        "name": name,
        "appearance": appearance,
        "elements": elements,
        "window": window_data,
    }



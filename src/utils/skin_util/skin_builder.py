"""内置皮肤构造工具。"""

from __future__ import annotations

import copy
from typing import Any, Dict, List

from ...app import config as app_config


def build_theme_elements(
    accent_color: str,
    text_color: str,
    muted_color: str,
    font_family: str,
) -> List[Dict[str, Any]]:
    """基于默认元素生成主题元素。"""
    elements = copy.deepcopy(app_config.DEFAULT_ELEMENTS)
    for element in elements:
        element["font_family"] = font_family
        if element["id"] == "days-value":
            element["color"] = accent_color
        elif element["id"] == "encouragement":
            element["color"] = muted_color
        elif element["id"] in ("days-label", "days-unit"):
            element["color"] = text_color
    return elements


def build_theme_skin(
    skin_id: str,
    name: str,
    background_color: str,
    text_color: str,
    accent_color: str,
    muted_color: str,
    font_family: str,
    background_overlay: float = 0.28,
) -> Dict[str, Any]:
    """构造内置皮肤。"""
    return {
        "id": skin_id,
        "name": name,
        "source": "builtin",
        "appearance": {
            "background_type": "color",
            "background_color": background_color,
            "background_image": "",
            "background_overlay": background_overlay,
            "text_color": text_color,
            "accent_color": accent_color,
            "font_family": font_family,
            "show_branding": True,
        },
        "elements": build_theme_elements(
            accent_color,
            text_color,
            muted_color,
            font_family,
        ),
        "window": {"width": 960, "height": 560},
    }

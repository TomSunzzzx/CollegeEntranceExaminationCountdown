"""应用配置、路径与默认值。"""

from __future__ import annotations

import copy
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

APP_NAME = "高考倒计时"
APP_VERSION = "2.1.0"
APP_AUTHOR = "孙培煊"
APP_COMPANY = "苏州矽励科技有限公司"
APP_WEBSITE = "https://xili-ai.github.io/"

PROJECT_DIR = Path(__file__).resolve().parents[2]
IS_FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", PROJECT_DIR))
BASE_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else PROJECT_DIR
DATA_DIR = BASE_DIR / "data" if IS_FROZEN else PROJECT_DIR
LEGACY_DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "GaoKaoCountdown"
    if IS_FROZEN
    else None
)
CONFIG_DIR = DATA_DIR / "config"
CONFIG_FILE = CONFIG_DIR / "config.json"
CONFIG_BACKUP_FILE = CONFIG_DIR / "config.json.bak"
SECURITY_FILE = CONFIG_DIR / "security.dat"
SECURITY_BACKUP_FILE = CONFIG_DIR / "security.dat.bak"
STORAGE_DIR = DATA_DIR / "storage"
ASSETS_DIR = STORAGE_DIR / "assets"
SKINS_DIR = STORAGE_DIR / "skins"
LOGS_DIR = DATA_DIR / "logs"
LOG_FILE = LOGS_DIR / "app.log"
WEB_DIR = (
    RESOURCE_DIR / "src" / "ui" / "web"
    if IS_FROZEN
    else PROJECT_DIR / "src" / "ui" / "web"
)

DEFAULT_ENCOURAGEMENTS: List[str] = [
    "追逐梦想，时不我待。",
    "梦想照进现实，努力成就未来。",
    "高考路上无捷径，只有勤奋与毅力。",
    "勇往直前，无所畏惧。",
    "路漫漫其修远兮，吾将上下而求索。",
    "每一次坚持，都在靠近答案。",
    "把今天的努力，交给明天的自己。",
    "乾坤未定，你我皆是黑马。",
]

DEFAULT_ELEMENTS: List[Dict[str, Any]] = [
    {
        "id": "days-label",
        "name": "倒计时说明",
        "type": "text",
        "content": "距离高考还有",
        "x": 7.0,
        "y": 16.0,
        "width": 0.0,
        "height": 0.0,
        "font_size": 34,
        "font_family": "Microsoft YaHei UI",
        "color": "#e2e8f0",
        "weight": 600,
        "align": "left",
        "opacity": 1.0,
        "visible": True,
        "z_index": 10,
        "object_fit": "contain",
        "image_path": "",
    },
    {
        "id": "days-value",
        "name": "剩余天数",
        "type": "days",
        "content": "",
        "x": 7.0,
        "y": 28.0,
        "width": 0.0,
        "height": 0.0,
        "font_size": 150,
        "font_family": "Microsoft YaHei UI",
        "color": "#38bdf8",
        "weight": 800,
        "align": "left",
        "opacity": 1.0,
        "visible": True,
        "z_index": 11,
        "object_fit": "contain",
        "image_path": "",
    },
    {
        "id": "days-unit",
        "name": "单位",
        "type": "text",
        "content": "天",
        "x": 32.0,
        "y": 42.0,
        "width": 0.0,
        "height": 0.0,
        "font_size": 36,
        "font_family": "Microsoft YaHei UI",
        "color": "#e2e8f0",
        "weight": 600,
        "align": "left",
        "opacity": 1.0,
        "visible": True,
        "z_index": 12,
        "object_fit": "contain",
        "image_path": "",
    },
    {
        "id": "encouragement",
        "name": "励志标语",
        "type": "encouragement",
        "content": "",
        "x": 7.0,
        "y": 86.0,
        "width": 70.0,
        "height": 0.0,
        "font_size": 18,
        "font_family": "Microsoft YaHei UI",
        "color": "#94a3b8",
        "weight": 400,
        "align": "left",
        "opacity": 1.0,
        "visible": True,
        "z_index": 9,
        "object_fit": "contain",
        "image_path": "",
    },
]

DEFAULT_CONFIG: Dict[str, Any] = {
    "version": 3,
    "exam": {
        "label": "高考",
        "month": 6,
        "day": 7,
    },
    "window": {
        "width": 960,
        "height": 560,
        "x": None,
        "y": None,
        "opacity": 1.0,
        "always_bottom": True,
        "resizable": True,
    },
    "appearance": {
        "background_type": "color",
        "background_color": "#0b1220",
        "background_image": "",
        "background_overlay": 0.28,
        "text_color": "#e2e8f0",
        "accent_color": "#38bdf8",
        "font_family": "Microsoft YaHei UI",
        "show_branding": True,
    },
    "elements": copy.deepcopy(DEFAULT_ELEMENTS),
    "schedule": {
        "normal_ranges": [],
        "special": {
            "enabled": False,
            "dates": [],
            "ranges": [],
        },
    },
    "security": {
        "configured": False,
        "updated_at": "",
    },
    "content": {
        "encouragements": list(DEFAULT_ENCOURAGEMENTS),
    },
}


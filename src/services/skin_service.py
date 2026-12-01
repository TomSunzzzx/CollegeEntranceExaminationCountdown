"""皮肤预设、导入与导出业务。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from ..app import config as app_config
from ..utils.base_utils.json_util import read_json, write_json_atomic
from ..utils.config_util.config_validator import validate_skin_payload
from ..utils.log_util.logger import get_logger
from ..utils.skin_util.skin_builder import build_theme_skin


class SkinService:
    """皮肤读取与保存。"""

    @classmethod
    def get_builtin_skins(cls) -> List[Dict[str, Any]]:
        """返回内置皮肤列表。"""
        return [
            build_theme_skin(
                skin_id="midnight",
                name="深空",
                background_color="#0b1220",
                text_color="#e2e8f0",
                accent_color="#38bdf8",
                muted_color="#94a3b8",
                font_family="Microsoft YaHei UI",
            ),
            build_theme_skin(
                skin_id="dawn",
                name="晨光",
                background_color="#fff7ed",
                text_color="#1f2937",
                accent_color="#ea580c",
                muted_color="#64748b",
                font_family="Microsoft YaHei UI",
                background_overlay=0.08,
            ),
            build_theme_skin(
                skin_id="chalkboard",
                name="黑板",
                background_color="#0f2a22",
                text_color="#f0fdf4",
                accent_color="#fbbf24",
                muted_color="#a7f3d0",
                font_family="KaiTi",
            ),
            build_theme_skin(
                skin_id="paper",
                name="纸白",
                background_color="#f8fafc",
                text_color="#0f172a",
                accent_color="#2563eb",
                muted_color="#64748b",
                font_family="SimSun",
                background_overlay=0.06,
            ),
        ]

    @classmethod
    def list_skins(cls) -> List[Dict[str, Any]]:
        """返回内置与导入皮肤摘要。"""
        logger = get_logger(__name__)
        skins: List[Dict[str, Any]] = []
        for skin in cls.get_builtin_skins():
            skins.append(cls.build_skin_summary(skin["id"], skin, "builtin"))

        app_config.SKINS_DIR.mkdir(parents=True, exist_ok=True)
        for skin_file in sorted(app_config.SKINS_DIR.glob("*.json")):
            try:
                skin_data = cls.load_skin_file(skin_file)
                skins.append(cls.build_skin_summary(f"file:{skin_file.stem}", skin_data, "file"))
            except (OSError, ValueError) as error:
                logger.warning("跳过无效皮肤文件 %s：%s", skin_file.name, error)
        return skins

    @classmethod
    def build_skin_summary(cls, skin_id: str, skin_data: Dict[str, Any], source: str) -> Dict[str, Any]:
        """生成皮肤摘要。"""
        appearance = skin_data.get("appearance", {})
        return {
            "id": skin_id,
            "name": str(skin_data.get("name", "未命名皮肤")),
            "source": source,
            "background_color": appearance.get("background_color", "#0b1220"),
            "text_color": appearance.get("text_color", "#e2e8f0"),
            "accent_color": appearance.get("accent_color", "#38bdf8"),
            "font_family": appearance.get("font_family", "Microsoft YaHei UI"),
        }

    @classmethod
    def get_skin(cls, skin_id: str) -> Dict[str, Any]:
        """按 ID 获取完整皮肤。"""
        for skin in cls.get_builtin_skins():
            if skin["id"] == skin_id:
                return skin
        if skin_id.startswith("file:"):
            file_stem = skin_id.split(":", 1)[1]
            skin_file = app_config.SKINS_DIR / f"{file_stem}.json"
            if skin_file.exists():
                return cls.load_skin_file(skin_file)
        raise ValueError("皮肤不存在")

    @classmethod
    def load_skin_file(cls, file_path: Path) -> Dict[str, Any]:
        """读取并校验皮肤文件。"""
        skin_data = read_json(file_path, {})
        validated = validate_skin_payload(skin_data)
        validated["id"] = f"file:{file_path.stem}"
        validated["source"] = "file"
        return validated

    @classmethod
    def export_skin_file(cls, file_path: Path, payload: Dict[str, Any]) -> None:
        """校验并导出皮肤文件。"""
        validated = validate_skin_payload(payload)
        write_json_atomic(file_path, validated)

    @classmethod
    def get_skin_filename(cls, name: str) -> str:
        """生成安全的皮肤文件名。"""
        safe_name = "".join(char for char in name if char.isalnum() or char in ("-", "_"))
        return safe_name or "skin"

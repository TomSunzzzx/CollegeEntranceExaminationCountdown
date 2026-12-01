"""图片校验、导入与 data URL 生成。"""

from __future__ import annotations

import base64
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image

from ..base_utils.json_util import is_relative_to_path

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_EDGE = 2560
MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
}


def validate_image_file(file_path: Path) -> Dict[str, int]:
    """校验图片文件并返回尺寸。"""
    if not file_path.exists() or not file_path.is_file():
        raise ValueError("图片文件不存在")
    if file_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("不支持的图片格式")
    if file_path.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError("图片文件不能超过 20MB")
    try:
        with Image.open(file_path) as image_object:
            image_object.verify()
        with Image.open(file_path) as image_object:
            width, height = image_object.size
            if width <= 0 or height <= 0:
                raise ValueError("图片尺寸无效")
            return {"width": int(width), "height": int(height)}
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"图片无法解析：{error}")


def import_image_file(file_path: Path, assets_dir: Path) -> Dict[str, Any]:
    """将图片转换并保存到资源目录。"""
    size_info = validate_image_file(file_path)
    assets_dir.mkdir(parents=True, exist_ok=True)
    output_name = f"{uuid.uuid4().hex}.webp"
    output_path = assets_dir / output_name
    try:
        with Image.open(file_path) as image_object:
            image_object.load()
            if image_object.mode not in ("RGB", "RGBA"):
                image_object = image_object.convert("RGBA")
            image_object.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.LANCZOS)
            image_object.save(output_path, "WEBP", quality=90, method=6)
            output_width, output_height = image_object.size
    except Exception as error:
        if output_path.exists():
            output_path.unlink()
        raise ValueError(f"图片导入失败：{error}")

    relative_path = f"assets/{output_name}"
    return {
        "path": relative_path,
        "width": int(output_width),
        "height": int(output_height),
        "source_width": size_info["width"],
        "source_height": size_info["height"],
    }


def resolve_asset_path(relative_path: str, assets_dir: Path) -> Optional[Path]:
    """将资源相对路径解析为绝对路径，并限制在资源目录内。"""
    if not relative_path:
        return None
    candidate = (assets_dir.parent / relative_path).resolve()
    if not is_relative_to_path(candidate, assets_dir):
        return None
    if not candidate.exists() or not candidate.is_file():
        return None
    return candidate


def build_data_url(relative_path: str, assets_dir: Path) -> str:
    """生成图片 data URL。"""
    asset_path = resolve_asset_path(relative_path, assets_dir)
    if asset_path is None:
        return ""
    if asset_path.stat().st_size > MAX_IMAGE_BYTES:
        return ""
    mime_type = MIME_TYPES.get(asset_path.suffix.lower(), "application/octet-stream")
    encoded = base64.b64encode(asset_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"

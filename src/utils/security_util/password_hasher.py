"""密码哈希与校验工具。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime
from typing import Any, Dict, Optional

PASSWORD_ALGORITHM = "pbkdf2_hmac_sha256"
PASSWORD_ITERATIONS = 260000
PASSWORD_SALT_BYTES = 16
PASSWORD_MIN_LENGTH = 6
PASSWORD_MAX_LENGTH = 128


def validate_password(password: str) -> Optional[str]:
    """校验密码长度，返回错误信息或 None。"""
    if not isinstance(password, str):
        return "密码格式不正确"
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"密码至少需要 {PASSWORD_MIN_LENGTH} 位"
    if len(password) > PASSWORD_MAX_LENGTH:
        return f"密码不能超过 {PASSWORD_MAX_LENGTH} 位"
    return None


def hash_password(
    password: str,
    iterations: int = PASSWORD_ITERATIONS,
    salt_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    """使用 PBKDF2-HMAC-SHA256 生成不可逆密码记录。"""
    password_error = validate_password(password)
    if password_error is not None:
        raise ValueError(password_error)

    salt = salt_bytes if salt_bytes is not None else secrets.token_bytes(PASSWORD_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return {
        "algorithm": PASSWORD_ALGORITHM,
        "iterations": int(iterations),
        "salt": base64.b64encode(salt).decode("ascii"),
        "hash": base64.b64encode(digest).decode("ascii"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }


def verify_password(password: str, record: Dict[str, Any]) -> bool:
    """校验密码是否匹配哈希记录。"""
    if not isinstance(password, str) or not isinstance(record, dict):
        return False
    if record.get("algorithm") != PASSWORD_ALGORITHM:
        return False
    try:
        iterations = int(record.get("iterations", 0))
        salt = base64.b64decode(str(record.get("salt", "")), validate=True)
        expected_hash = base64.b64decode(str(record.get("hash", "")), validate=True)
    except (ValueError, TypeError):
        return False
    if iterations <= 0 or not salt or not expected_hash:
        return False
    actual_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual_hash, expected_hash)

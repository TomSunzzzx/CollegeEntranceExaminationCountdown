"""管理密码业务。"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from ..utils.config_util.config_manager import save_config
from ..utils.log_util.logger import get_logger
from ..utils.security_util.password_hasher import (
    hash_password,
    validate_password,
    verify_password,
)
from ..utils.security_util.security_store import SecurityStore, TAMPER_MESSAGE

class SecurityService:
    """密码校验、修改与失败锁定。"""

    MAX_FAILED_ATTEMPTS = 5
    LOCK_SECONDS = 30
    failed_attempts = 0
    locked_until = 0.0

    @classmethod
    def get_security_data(cls, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """安全读取安全配置段。"""
        security_data = config_data.get("security")
        return security_data if isinstance(security_data, dict) else {}

    @classmethod
    def is_tampered(cls, config_data: Dict[str, Any]) -> bool:
        """判断安全记录是否损坏。"""
        return bool(cls.get_security_data(config_data).get("tampered"))

    @classmethod
    def has_password(cls, config_data: Dict[str, Any]) -> bool:
        """判断是否已设置密码。"""
        security_data = cls.get_security_data(config_data)
        return bool(
            security_data.get("configured")
            or (security_data.get("hash") and security_data.get("salt"))
        )

    @classmethod
    def get_lock_remaining(cls) -> int:
        """返回剩余锁定秒数。"""
        remaining = int(cls.locked_until - time.monotonic())
        return max(0, remaining)

    @classmethod
    def reset_attempts(cls) -> None:
        """清除失败计数。"""
        cls.failed_attempts = 0
        cls.locked_until = 0.0

    @classmethod
    def verify(cls, config_data: Dict[str, Any], password: str) -> Dict[str, Any]:
        """校验密码并维护失败锁定。"""
        logger = get_logger(__name__)
        lock_remaining = cls.get_lock_remaining()
        if lock_remaining > 0:
            return {
                "is_valid": False,
                "is_locked": True,
                "remaining_seconds": lock_remaining,
                "message": f"尝试次数过多，请 {lock_remaining} 秒后再试",
            }

        if cls.is_tampered(config_data):
            return {
                "is_valid": False,
                "is_locked": False,
                "remaining_seconds": 0,
                "message": TAMPER_MESSAGE,
            }

        if not cls.has_password(config_data):
            return {
                "is_valid": False,
                "is_locked": False,
                "remaining_seconds": 0,
                "message": "请先设置管理密码",
            }

        security_data = cls.get_security_data(config_data)
        if not security_data.get("hash") or not security_data.get("salt"):
            logger.error(TAMPER_MESSAGE)
            return {
                "is_valid": False,
                "is_locked": False,
                "remaining_seconds": 0,
                "message": TAMPER_MESSAGE,
            }

        is_valid = verify_password(password, security_data)
        if is_valid:
            cls.reset_attempts()
            return {
                "is_valid": True,
                "is_locked": False,
                "remaining_seconds": 0,
                "message": "验证通过",
            }

        cls.failed_attempts += 1
        logger.warning("管理密码校验失败，累计次数：%s", cls.failed_attempts)
        if cls.failed_attempts >= cls.MAX_FAILED_ATTEMPTS:
            cls.locked_until = time.monotonic() + cls.LOCK_SECONDS
            cls.failed_attempts = 0
            return {
                "is_valid": False,
                "is_locked": True,
                "remaining_seconds": cls.LOCK_SECONDS,
                "message": f"尝试次数过多，请 {cls.LOCK_SECONDS} 秒后再试",
            }

        remaining_attempts = cls.MAX_FAILED_ATTEMPTS - cls.failed_attempts
        return {
            "is_valid": False,
            "is_locked": False,
            "remaining_seconds": 0,
            "message": f"密码错误，还可尝试 {remaining_attempts} 次",
        }

    @classmethod
    def set_password(
        cls,
        config_data: Dict[str, Any],
        new_password: str,
        confirm_password: str,
        current_password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """设置或修改管理密码，成功后立即保存配置。"""
        logger = get_logger(__name__)
        if cls.is_tampered(config_data):
            return {"ok": False, "code": 409, "message": TAMPER_MESSAGE}
        if cls.has_password(config_data):
            if not current_password:
                return {"ok": False, "code": 401, "message": "请输入当前密码"}
            verify_result = cls.verify(config_data, current_password)
            if not verify_result["is_valid"]:
                return {
                    "ok": False,
                    "code": 423 if verify_result["is_locked"] else 401,
                    "message": verify_result["message"],
                }

        if new_password != confirm_password:
            return {"ok": False, "code": 400, "message": "两次输入的密码不一致"}

        password_error = validate_password(new_password)
        if password_error is not None:
            return {"ok": False, "code": 400, "message": password_error}

        security_record = hash_password(new_password)
        security_record["configured"] = True
        SecurityStore.save_security(security_record)
        config_data["security"] = security_record
        save_config(config_data)
        cls.reset_attempts()
        logger.info("管理密码已更新")
        return {"ok": True, "code": 200, "message": "密码已保存"}


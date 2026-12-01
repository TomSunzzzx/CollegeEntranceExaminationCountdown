"""使用 Windows DPAPI 保护管理密码记录。"""

from __future__ import annotations

import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ...app import config as app_config
from ..log_util.logger import get_logger

CRYPTPROTECT_UI_FORBIDDEN = 0x00000001
DPAPI_DESCRIPTION = "GaoKaoCountdownSecurity"
TAMPER_MESSAGE = "安全配置已损坏，请恢复 security.dat.bak，或运行 main.py --reset-security 重置密码"


class DataBlob(ctypes.Structure):
    """DPAPI 数据块。"""

    _fields_ = [
        ("size", wintypes.DWORD),
        ("data", ctypes.POINTER(ctypes.c_char)),
    ]


def protect_bytes(data: bytes) -> bytes:
    """使用当前 Windows 用户 DPAPI 加密数据。"""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buffer = ctypes.create_string_buffer(data)
    input_blob = DataBlob(
        len(data),
        ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)),
    )
    output_blob = DataBlob()
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    if not crypt32.CryptProtectData(
        ctypes.byref(input_blob),
        DPAPI_DESCRIPTION,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(output_blob),
    ):
        raise OSError("DPAPI 加密失败")
    try:
        return ctypes.string_at(output_blob.data, output_blob.size)
    finally:
        kernel32.LocalFree(output_blob.data)


def unprotect_bytes(data: bytes) -> bytes:
    """使用当前 Windows 用户 DPAPI 解密数据。"""
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buffer = ctypes.create_string_buffer(data)
    input_blob = DataBlob(
        len(data),
        ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)),
    )
    output_blob = DataBlob()
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DataBlob),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    if not crypt32.CryptUnprotectData(
        ctypes.byref(input_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(output_blob),
    ):
        raise OSError("DPAPI 解密失败")
    try:
        return ctypes.string_at(output_blob.data, output_blob.size)
    finally:
        kernel32.LocalFree(output_blob.data)


class SecurityStore:
    """密码记录的加密存储、备份与损坏检测。"""

    @classmethod
    def read_file(cls, file_path: Path) -> Optional[Dict[str, Any]]:
        """读取并校验单个安全记录文件。"""
        logger = get_logger(__name__)
        if not file_path.exists():
            return None
        try:
            raw_data = unprotect_bytes(file_path.read_bytes())
            record = json.loads(raw_data.decode("utf-8"))
            if not isinstance(record, dict):
                raise ValueError("安全记录格式错误")
            if not record.get("hash") or not record.get("salt"):
                raise ValueError("安全记录缺少哈希")
            record["configured"] = True
            return record
        except Exception as error:
            logger.warning("安全记录读取失败[%s]：%s", file_path.name, error)
            return None

    @classmethod
    def write_file(cls, file_path: Path, record: Dict[str, Any]) -> None:
        """加密并原子写入安全记录。"""
        protected_data = protect_bytes(
            json.dumps(record, ensure_ascii=False).encode("utf-8")
        )
        file_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = file_path.with_suffix(f"{file_path.suffix}.tmp")
        try:
            temp_path.write_bytes(protected_data)
            os.replace(temp_path, file_path)
        finally:
            if temp_path.exists():
                temp_path.unlink()

    @classmethod
    def save_security(cls, record: Dict[str, Any]) -> None:
        """保存安全记录并维护备份。"""
        record_to_save = dict(record)
        record_to_save["configured"] = True
        if app_config.SECURITY_FILE.exists():
            try:
                app_config.SECURITY_BACKUP_FILE.write_bytes(
                    app_config.SECURITY_FILE.read_bytes()
                )
            except OSError as error:
                get_logger(__name__).warning("安全记录备份失败：%s", error)
        cls.write_file(app_config.SECURITY_FILE, record_to_save)
        if not app_config.SECURITY_BACKUP_FILE.exists():
            try:
                app_config.SECURITY_BACKUP_FILE.write_bytes(
                    app_config.SECURITY_FILE.read_bytes()
                )
            except OSError as error:
                get_logger(__name__).warning("安全记录初始备份失败：%s", error)

    @classmethod
    def create_tampered_record(cls, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """生成损坏状态记录。"""
        return {
            "configured": True,
            "tampered": True,
            "updated_at": str(metadata.get("updated_at", "")),
        }

    @classmethod
    def load_security(cls, config_data: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        """加载安全记录，损坏时尝试备份，失败后进入锁定状态。"""
        logger = get_logger(__name__)
        raw_security = config_data.get("security")
        metadata = raw_security if isinstance(raw_security, dict) else {}
        current_record = cls.read_file(app_config.SECURITY_FILE)
        if current_record is not None:
            backup_record = cls.read_file(app_config.SECURITY_BACKUP_FILE)
            if backup_record is None:
                try:
                    app_config.SECURITY_BACKUP_FILE.write_bytes(
                        app_config.SECURITY_FILE.read_bytes()
                    )
                except OSError as error:
                    logger.warning("补建安全记录备份失败：%s", error)
            metadata_changed = (
                not metadata.get("configured")
                or bool(metadata.get("hash"))
                or bool(metadata.get("salt"))
                or str(metadata.get("updated_at", "")) != str(current_record.get("updated_at", ""))
            )
            return current_record, metadata_changed

        backup_record = cls.read_file(app_config.SECURITY_BACKUP_FILE)
        if backup_record is not None:
            try:
                app_config.SECURITY_FILE.write_bytes(
                    app_config.SECURITY_BACKUP_FILE.read_bytes()
                )
            except OSError as error:
                logger.warning("从备份恢复安全记录失败：%s", error)
            logger.warning("安全记录缺失或损坏，已从备份恢复")
            return backup_record, True

        if metadata.get("configured") or metadata.get("hash") or metadata.get("salt"):
            logger.error(TAMPER_MESSAGE)
            return cls.create_tampered_record(metadata), True
        return {"configured": False, "updated_at": ""}, False

    @classmethod
    def import_legacy_security(cls, config_data: Dict[str, Any]) -> bool:
        """一次性迁移旧版明文哈希记录。"""
        raw_security = config_data.get("security")
        if not isinstance(raw_security, dict):
            return False
        if not raw_security.get("hash") or not raw_security.get("salt"):
            return False
        record = {
            "algorithm": str(raw_security.get("algorithm", "pbkdf2_hmac_sha256")),
            "iterations": int(raw_security.get("iterations", 260000)),
            "salt": str(raw_security.get("salt", "")),
            "hash": str(raw_security.get("hash", "")),
            "updated_at": str(raw_security.get("updated_at", "")),
            "configured": True,
        }
        cls.save_security(record)
        return True

    @classmethod
    def reset_security(cls) -> None:
        """删除安全记录与备份。"""
        for file_path in (app_config.SECURITY_FILE, app_config.SECURITY_BACKUP_FILE):
            try:
                if file_path.exists():
                    file_path.unlink()
            except OSError as error:
                get_logger(__name__).warning("删除安全记录失败[%s]：%s", file_path.name, error)

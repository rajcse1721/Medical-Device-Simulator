"""Offline signed-license validation for DeviceConnect Simulator."""

import base64
import hashlib
import json
import os
import platform
import sys
from datetime import date
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


APP_NAME = "DeviceConnectSimulator"


def application_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def resource_path(relative_path: str) -> Path:
    """Locate bundled read-only assets in source runs and PyInstaller builds."""
    root = Path(getattr(sys, "_MEIPASS", application_dir()))
    return root / relative_path


def license_store_path(create: bool = False) -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    folder = base / APP_NAME
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return folder / "license.dcl"


def device_id() -> str:
    """Return a privacy-preserving identifier used only for optional license binding."""
    machine_guid = ""
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                machine_guid = winreg.QueryValueEx(key, "MachineGuid")[0]
        except OSError:
            pass
    source = machine_guid or f"{platform.node()}|{platform.system()}|{platform.machine()}"
    return hashlib.sha256(source.encode("utf-8")).hexdigest()[:20].upper()


def _canonical_payload(license_data: dict) -> bytes:
    data = {key: value for key, value in license_data.items() if key != "signature"}
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _public_key() -> Ed25519PublicKey:
    path = resource_path("assets/license_public_key.pem")
    with open(path, "rb") as handle:
        return serialization.load_pem_public_key(handle.read())


def validate_license_file(path: str | Path) -> tuple[bool, str, dict | None]:
    """Verify signature, expiry and optional device binding without network access."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            license_data = json.load(handle)
        signature = base64.b64decode(license_data["signature"], validate=True)
        _public_key().verify(signature, _canonical_payload(license_data))
        expiry = date.fromisoformat(license_data["expires_on"])
        if expiry < date.today():
            return False, f"License expired on {expiry.isoformat()}.", None
        allowed_devices = license_data.get("device_ids", [])
        if allowed_devices and device_id() not in allowed_devices:
            return False, "This license is not issued for this PC.", None
        return True, "License is valid.", license_data
    except FileNotFoundError:
        return False, "License file was not found.", None
    except (KeyError, TypeError, ValueError, json.JSONDecodeError, InvalidSignature):
        return False, "License is invalid or has been changed.", None
    except Exception as exc:
        return False, f"Could not verify license: {exc}", None


def current_license() -> tuple[bool, str, dict | None]:
    return validate_license_file(license_store_path())


def activate_license(source_path: str | Path) -> tuple[bool, str, dict | None]:
    valid, message, license_data = validate_license_file(source_path)
    if not valid:
        return valid, message, license_data
    with open(source_path, "rb") as source, open(license_store_path(create=True), "wb") as target:
        target.write(source.read())
    return True, "License activated successfully.", license_data

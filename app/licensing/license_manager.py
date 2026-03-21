import base64
import json
import os
import sys
import time
from enum import Enum
from math import ceil
from typing import Any

from ..utils.app_paths import get_user_data_dir
from ..utils.logger import logger
from .device_fingerprint import get_device_code

try:
    from cryptography.hazmat.primitives.serialization import load_pem_public_key as _load_pem_public_key
except Exception:
    _load_pem_public_key = None

APP_ID = "voxcap"
TRIAL_DAYS = max(0, int(os.getenv("VOXCAP_TRIAL_DAYS", "0")))
TRIAL_ENABLED = TRIAL_DAYS > 0
CLOCK_SKEW_SECONDS = 24 * 60 * 60
LICENSE_FILENAME = "license.json"
STATE_FILENAME = "license_state.json"

# Public keys trusted by the client to validate licenses.
# Keep this list small and rotate deliberately, otherwise it becomes an attack surface.
#
# Historical note: the project has used more than one signing key during development.
# We accept both here to avoid breaking existing customers while we converge on one.
EMBEDDED_PUBLIC_KEYS_PEM: tuple[str, ...] = (
    """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEALFBl4EO/2XZM5w+9R5u9FJWOPC7ABH3wzivwCjNMLSg=
-----END PUBLIC KEY-----""".strip(),
    """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEARBMDC/vnpUjM0Bh8MqTnHV70E2GjFbPCX0zqeiWuV/Y=
-----END PUBLIC KEY-----""".strip(),
)

# Dev override: allow testing with a custom key in non-frozen runs.
_DEV_PUBLIC_KEY_PEM = os.getenv("VOXCAP_LICENSE_PUBLIC_KEY", "").strip()


class LicenseStatus(str, Enum):
    ACTIVE = "active"
    TRIAL = "trial"
    EXPIRED = "expired"
    INVALID = "invalid"
    CLOCK_TAMPER = "clock_tamper"
    NONE = "none"


class LicenseManager:
    def __init__(self, app_name: str = "VoxCap"):
        self.app_name = app_name
        self.data_dir = get_user_data_dir(app_name)
        self.license_path = os.path.join(self.data_dir, LICENSE_FILENAME)
        self.state_path = os.path.join(self.data_dir, STATE_FILENAME)

        self.device_code = get_device_code()

        self.status = LicenseStatus.NONE
        self.can_record = False
        self.is_trial = False
        self.trial_days_left = None
        self.expires_at = None
        self.license_payload = None
        self.reason = None

    @staticmethod
    def _canonical_json(payload: dict[str, Any]) -> bytes:
        return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    @staticmethod
    def _b64decode(data: str) -> bytes:
        padding = "=" * (-len(data) % 4)
        return base64.urlsafe_b64decode(data + padding)

    def _load_state(self) -> dict[str, Any]:
        if not os.path.exists(self.state_path):
            return {}
        try:
            with open(self.state_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.warning(f"Failed to load license state: {exc}")
            return {}

    def _save_state(self, state: dict[str, Any]) -> None:
        try:
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
        except Exception as exc:
            logger.warning(f"Failed to save license state: {exc}")

    def load_license(self) -> dict[str, Any] | None:
        if not os.path.exists(self.license_path):
            return None
        try:
            with open(self.license_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            logger.warning(f"Failed to load license file: {exc}")
            return None

    def save_license(self, license_data: dict[str, Any]) -> None:
        with open(self.license_path, "w", encoding="utf-8") as f:
            json.dump(license_data, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _parse_license_blob(license_blob: str) -> dict[str, Any] | None:
        text = (license_blob or "").strip()
        if not text:
            return None

        if text.startswith("{"):
            return json.loads(text)

        text = "".join(text.split())
        decoded = LicenseManager._b64decode(text)
        return json.loads(decoded.decode("utf-8"))

    def _load_public_key(self):
        # Backward compatible: keep the old API, return the first key.
        keys = self._load_public_keys()
        return keys[0]

    def _load_public_keys(self):
        if _load_pem_public_key is None:
            raise ValueError("crypto_missing")

        candidates: list[str] = []

        # Only allow the env override in dev runs (non-frozen), so end users cannot bypass licensing.
        if not getattr(sys, "frozen", False) and _DEV_PUBLIC_KEY_PEM:
            candidates.append(_DEV_PUBLIC_KEY_PEM)

        candidates.extend(list(EMBEDDED_PUBLIC_KEYS_PEM))

        parsed = []
        for pem in candidates:
            pem = (pem or "").strip()
            if not pem:
                continue
            try:
                parsed.append(_load_pem_public_key(pem.encode("utf-8")))
            except Exception as exc:
                logger.warning(f"Failed to parse public key PEM: {exc}")

        if not parsed:
            raise ValueError("public_key_missing")

        return parsed

    def verify_license_data(self, license_data: dict[str, Any], now: int | None = None) -> tuple[bool, str, dict[str, Any] | None]:
        now = now or int(time.time())
        payload = license_data.get("payload")
        signature = license_data.get("signature")

        if not payload or not signature or not isinstance(payload, dict):
            return False, "invalid_format", None

        try:
            signature_bytes = self._b64decode(signature)
            verified = False
            for public_key in self._load_public_keys():
                try:
                    public_key.verify(signature_bytes, self._canonical_json(payload))
                    verified = True
                    break
                except Exception:
                    continue
            if not verified:
                raise ValueError("signature_invalid")
        except ValueError as exc:
            return False, str(exc), payload
        except Exception:
            return False, "signature_invalid", payload

        # Backward/forward compatible: accept app_id in a case-insensitive way.
        # Historical generators used both "VoxCap" and "voxcap".
        app_id = payload.get("app_id")
        if not isinstance(app_id, str) or app_id.strip().lower() != APP_ID.lower():
            return False, "app_id_mismatch", payload

        if payload.get("device") != self.device_code:
            return False, "device_mismatch", payload

        expires_at = payload.get("expires_at")
        if not isinstance(expires_at, int):
            return False, "missing_expiry", payload

        if now > expires_at:
            return False, "expired", payload

        return True, "ok", payload

    def activate(self, license_blob: str) -> tuple[bool, str]:
        try:
            data = self._parse_license_blob(license_blob)
        except Exception as exc:
            logger.warning(f"License activation parse failed: {exc}")
            return False, "invalid_format"

        if not data:
            return False, "invalid_format"

        ok, reason, payload = self.verify_license_data(data)
        if not ok:
            self.reason = reason
            self.license_payload = payload
            logger.warning(
                "License activation failed: reason={}, payload_app_id={}, payload_device={}",
                reason,
                (payload or {}).get("app_id") if isinstance(payload, dict) else None,
                (payload or {}).get("device") if isinstance(payload, dict) else None,
            )
            return False, reason

        self.save_license(data)
        self.refresh_state()
        logger.success("License activated successfully")
        return True, "ok"

    def refresh_state(self) -> None:
        now = int(time.time())
        state = self._load_state()

        last_seen = state.get("last_seen_at")
        if isinstance(last_seen, int) and now + CLOCK_SKEW_SECONDS < last_seen:
            self.status = LicenseStatus.CLOCK_TAMPER
            self.can_record = False
            self.is_trial = False
            self.reason = "clock_tamper"
            return

        state["last_seen_at"] = now
        if TRIAL_ENABLED and "trial_start_at" not in state:
            state["trial_start_at"] = now
        self._save_state(state)

        license_data = self.load_license()
        if license_data:
            ok, reason, payload = self.verify_license_data(license_data, now=now)
            self.license_payload = payload
            self.reason = reason if not ok else None
            if ok:
                self.status = LicenseStatus.ACTIVE
                self.can_record = True
                self.is_trial = False
                self.expires_at = payload.get("expires_at")
                return
            self.status = LicenseStatus.EXPIRED if reason == "expired" else LicenseStatus.INVALID
            self.can_record = False
            self.is_trial = False
            self.expires_at = payload.get("expires_at") if payload else None
            return

        if not TRIAL_ENABLED:
            self.status = LicenseStatus.NONE
            self.can_record = False
            self.is_trial = False
            self.trial_days_left = None
            return

        trial_start = int(state.get("trial_start_at", now))
        trial_end = trial_start + TRIAL_DAYS * 24 * 60 * 60
        remaining_seconds = max(0, trial_end - now)
        self.trial_days_left = int(ceil(remaining_seconds / (24 * 60 * 60)))

        if now < trial_end:
            self.status = LicenseStatus.TRIAL
            self.can_record = True
            self.is_trial = True
            return

        self.status = LicenseStatus.EXPIRED
        self.can_record = False
        self.is_trial = True

    def get_status_summary(self, language: dict[str, str]) -> dict[str, Any]:
        status_text = language.get("status_none", "Not activated")
        detail_text = ""

        if self.status == LicenseStatus.ACTIVE:
            status_text = language.get("status_active", "Active")
            if self.expires_at:
                date_str = time.strftime("%Y-%m-%d", time.localtime(self.expires_at))
                detail_text = language.get("expires_at", "Expires at {date}").format(date=date_str)
        elif self.status == LicenseStatus.TRIAL:
            status_text = language.get("status_trial", "Trial")
            if self.trial_days_left is not None:
                detail_text = language.get("trial_days_left", "Trial days left: {days}").format(
                    days=self.trial_days_left
                )
        elif self.status == LicenseStatus.EXPIRED:
            status_text = (
                language.get("status_trial_expired", "Trial expired")
                if self.is_trial
                else language.get("status_expired", "Expired")
            )
            if self.expires_at and not self.is_trial:
                date_str = time.strftime("%Y-%m-%d", time.localtime(self.expires_at))
                detail_text = language.get("expires_at", "Expires at {date}").format(date=date_str)
        elif self.status == LicenseStatus.INVALID:
            status_text = language.get("status_invalid", "Invalid")
        elif self.status == LicenseStatus.CLOCK_TAMPER:
            status_text = language.get("status_clock_tamper", "Time error")

        return {
            "status": self.status,
            "status_text": status_text,
            "detail_text": detail_text,
            "can_record": self.can_record,
        }

    def get_block_message(self, language: dict[str, str]) -> str:
        if self.status == LicenseStatus.CLOCK_TAMPER:
            return language.get("block_time_error", "System time error.")
        if self.status == LicenseStatus.INVALID:
            return language.get("block_license_invalid", "License invalid.")
        if self.status == LicenseStatus.EXPIRED:
            if self.is_trial:
                return language.get("block_trial_expired", "Trial expired.")
            return language.get("block_license_expired", "License expired.")
        return language.get("block_not_activated", "Please activate.")

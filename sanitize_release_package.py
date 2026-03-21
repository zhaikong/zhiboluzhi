"""
Sanitize a packaged VoxCap release directory before customer delivery.

This script removes machine-specific paths, clears sample data and logs,
and resets runtime-generated configuration so release artifacts are safe to ship.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


SETTINGS_RESET_TO_EMPTY = {
    "live_save_path",
    "download_dir",
    "proxy_address",
    "custom_script_command",
    "custom_notification_title",
    "custom_stream_start_content",
    "custom_stream_end_content",
    "serverchan_sendkey",
    "dingtalk_webhook_url",
    "dingtalk_at_objects",
    "wechat_webhook_url",
    "feishu_webhook_url",
    "bark_webhook_url",
    "ntfy_server_url",
    "ntfy_email",
    "ntfy_action_url",
    "telegram_api_token",
    "telegram_chat_id",
    "email_username",
    "email_password",
    "sender_email",
    "sender_name",
    "recipient_email",
}

SETTINGS_FORCED_VALUES = {
    "last_route": "/home",
}

JSON_FILES_TO_RESET = {
    "accounts.json": {},
    "cookies.json": {},
    "web_auth.json": {},
    "web_sessions.json": {},
    "recordings.json": [],
    "recording_runtime_state.json": {
        "updated_at": None,
        "recordings": {},
        "storage": {},
    },
}

DIRECTORIES_TO_EMPTY = (
    "downloads",
    "logs",
    "tools/logs",
)


def _load_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _save_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=4)
        file.write("\n")


def _empty_directory(directory: Path) -> int:
    if not directory.exists():
        directory.mkdir(parents=True, exist_ok=True)
        return 0

    removed_count = 0
    for child in directory.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
        removed_count += 1
    return removed_count


def _sanitize_settings_file(path: Path) -> bool:
    if not path.exists():
        return False

    settings = _load_json(path)
    changed = False

    for key in SETTINGS_RESET_TO_EMPTY:
        if settings.get(key):
            settings[key] = ""
            changed = True

    for key, value in SETTINGS_FORCED_VALUES.items():
        if settings.get(key) != value:
            settings[key] = value
            changed = True

    if changed:
        _save_json(path, settings)

    return changed


def _clear_json_file(path: Path, empty_value) -> bool:
    if not path.exists():
        return False

    current_value = _load_json(path)
    if current_value == empty_value:
        return False

    _save_json(path, empty_value)
    return True


def _find_config_dir(release_dir: Path) -> Path:
    internal_config_dir = release_dir / "_internal" / "config"
    if internal_config_dir.exists():
        return internal_config_dir
    return release_dir / "config"


def sanitize_release_directory(release_dir: Path) -> dict[str, int]:
    release_dir = release_dir.resolve()
    if not release_dir.exists():
        raise FileNotFoundError(f"Release directory not found: {release_dir}")
    if not release_dir.is_dir():
        raise NotADirectoryError(f"Release target must be a directory: {release_dir}")

    config_dir = _find_config_dir(release_dir)
    if not config_dir.exists():
        raise FileNotFoundError(f"Config directory not found in release: {config_dir}")

    summary = {
        "settings_files_sanitized": 0,
        "json_files_cleared": 0,
        "directories_emptied": 0,
        "entries_removed": 0,
    }

    for filename in ("default_settings.json", "user_settings.json"):
        if _sanitize_settings_file(config_dir / filename):
            summary["settings_files_sanitized"] += 1

    for filename, empty_value in JSON_FILES_TO_RESET.items():
        if _clear_json_file(config_dir / filename, empty_value):
            summary["json_files_cleared"] += 1

    for relative_dir in DIRECTORIES_TO_EMPTY:
        target_dir = release_dir / relative_dir
        removed_count = _empty_directory(target_dir)
        summary["entries_removed"] += removed_count
        summary["directories_emptied"] += 1

    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sanitize a packaged VoxCap release directory for customer delivery."
    )
    parser.add_argument(
        "release_dir",
        nargs="?",
        default="dist/Win版/VoxCap",
        help="Path to the packaged release directory (default: dist/Win版/VoxCap)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    release_dir = Path(args.release_dir)

    try:
        summary = sanitize_release_directory(release_dir)
    except Exception as exc:
        print(f"[ERROR] Release sanitization failed: {exc}")
        return 1

    print("=" * 50)
    print("Release sanitization completed")
    print("=" * 50)
    print(f"Target: {release_dir.resolve()}")
    print(f"Settings files sanitized: {summary['settings_files_sanitized']}")
    print(f"JSON files cleared: {summary['json_files_cleared']}")
    print(f"Directories emptied: {summary['directories_emptied']}")
    print(f"Entries removed: {summary['entries_removed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

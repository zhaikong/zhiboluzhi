#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Test configuration files for VoxCap external audio merge feature."""

import json
import sys
import os

def test_language_files():
    """Test language files for required keys."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    required_keys = [
        'external_audio_merge',
        'external_audio_merge_description',
        'external_audio_merge_enabled',
        'external_audio_merge_enabled_tip',
        'audio_output_directory',
        'audio_output_directory_tip',
        'audio_file_extension',
        'audio_file_extension_tip',
        'timestamp_tolerance',
        'timestamp_tolerance_tip'
    ]

    # Test Chinese
    with open(os.path.join(base_dir, 'locales', 'zh_CN.json'), encoding='utf-8') as f:
        zh = json.load(f)

    # Test English
    with open(os.path.join(base_dir, 'locales', 'en.json'), encoding='utf-8') as f:
        en = json.load(f)

    print("Testing language files...")
    all_ok = True

    for key in required_keys:
        zh_ok = key in zh.get('settings_page', {})
        en_ok = key in en.get('settings_page', {})
        status = "OK" if zh_ok and en_ok else "FAIL"
        if not (zh_ok and en_ok):
            all_ok = False
        print(f"  {key}: {status}")

    if all_ok:
        print("\n[OK] All language keys present")
    else:
        print("\n[ERROR] Some language keys missing")
        sys.exit(1)

def test_python_syntax():
    """Test Python file syntax."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    import py_compile

    settings_view = os.path.join(base_dir, 'app', 'ui', 'views', 'settings_view.py')

    print("\nTesting Python syntax...")
    try:
        py_compile.compile(settings_view, doraise=True)
        print("[OK] settings_view.py syntax valid")
    except py_compile.PyCompileError as e:
        print(f"[ERROR] Syntax error in settings_view.py: {e}")
        sys.exit(1)

def main():
    print("=" * 50)
    print("VoxCap Configuration Test")
    print("=" * 50)
    print()

    test_language_files()
    test_python_syntax()

    print()
    print("=" * 50)
    print("All tests passed!")
    print("=" * 50)

if __name__ == "__main__":
    main()

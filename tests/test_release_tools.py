import hashlib
import json


def test_build_uses_absolute_entrypoint_and_separates_output(tmp_path):
    from build_nuitka import build_command, ROOT
    cmd = build_command(tmp_path)
    assert str(ROOT/'main.py') in cmd
    assert f'--output-dir={tmp_path.resolve()}' in cmd
    assert '--enable-plugin=pyqt6' in cmd
    assert '--noinclude-custom-mode=scipy:bytecode' in cmd
    assert not any('plugin=matplotlib' in arg or 'data-dir=' in arg and '=assets' not in arg for arg in cmd)
    assert any('ui.trajectory_editor' in arg for arg in cmd)


def test_release_verifier_detects_replaced_executable(tmp_path):
    from scripts.verify_release import verify_manifest
    exe = tmp_path/'ParaCalculator.exe'
    exe.write_bytes(b'original')
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'exe':exe.name, 'sha256':hashlib.sha256(b'original').hexdigest()}))
    assert verify_manifest(manifest) == []
    exe.write_bytes(b'replaced')
    assert verify_manifest(manifest) == ['executable checksum mismatch']


def test_release_verifier_rejects_escaped_executable_path(tmp_path):
    from scripts.verify_release import verify_manifest
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'exe':'../outside.exe', 'sha256':'0'}))
    assert verify_manifest(manifest) == ['executable path escapes release directory']


def test_compiler_cache_and_temporary_objects_share_output_volume(tmp_path):
    from build_nuitka import build_environment
    from pathlib import Path
    env = build_environment(tmp_path)
    for name in ('NUITKA_CACHE_DIR', 'CLCACHE_DIR', 'TEMP', 'TMP'):
        assert Path(env[name]).is_relative_to(tmp_path.resolve())
        assert Path(env[name]).is_dir()

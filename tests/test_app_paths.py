def test_paths_seed_only_user_settings_and_keep_existing_files(tmp_path):
    from core.app_paths import resolve_data_dir
    exe, root, roaming = (tmp_path/name for name in ['bin','source','roaming'])
    seed = root/'data'
    seed.mkdir(parents=True)
    (seed/'settings.json').write_text('{"sensitivity": 0.345}')
    (seed/'profiles.json').write_text('{"preserved": true}')
    (seed/'extra_cache.json').write_text('ignored cache')
    (seed/'notes.txt').write_text('ignored notes')
    result = resolve_data_dir(exe, root, roaming)
    assert result == roaming/'ParaCalculator/data'
    assert (result/'profiles.json').read_text() == '{"preserved": true}'
    assert not (result/'extra_cache.json').exists() and not (result/'notes.txt').exists()
    (result/'settings.json').write_text('existing')
    assert resolve_data_dir(exe, root, roaming) == result
    assert (result/'settings.json').read_text() == 'existing'


def test_portable_flag_uses_executable_data_root(tmp_path):
    from core.app_paths import resolve_data_dir
    (tmp_path/'.portable').touch()
    assert resolve_data_dir(tmp_path, tmp_path/'source', tmp_path/'roaming') == tmp_path/'data'


def test_onefile_launcher_root_is_independent_of_embedded_runtime(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    launcher = tmp_path/'portable/ParaCalculator.exe'
    monkeypatch.setattr(sys, 'argv', [str(launcher)])
    monkeypatch.setattr(sys, 'executable', str(tmp_path/'unpacked/runtime.exe'))
    monkeypatch.setattr(sys, '__compiled__', False, raising=False)
    source = Path(__file__).resolve().parents[1]/'main.py'
    # runpy temporarily replaces argv[0]; a real launcher preserves its own argv.
    bootstrap = {'__compiled__':True, '__file__':str(source), '__name__':'portable_bootstrap'}
    exec(compile(source.read_text(encoding='utf-8'),str(source),'exec'),bootstrap)
    assert bootstrap['EXE_DIR'] == launcher.parent

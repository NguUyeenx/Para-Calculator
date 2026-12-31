"""Build an auditable Para Calculator executable with Nuitka/MSVC."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from core.version import VERSION

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT / 'artifacts/release'
PRESERVED_RELEASES = (ROOT / 'dist',)


def check_output(output_dir):
    output = Path(output_dir).resolve()
    if any(output.is_relative_to(path.resolve()) for path in PRESERVED_RELEASES):
        raise ValueError('Use a new candidate directory; previous releases must be preserved')
    return output


def build_environment(output_dir):
    output = Path(output_dir).resolve()
    cache, objects, temporary = output / 'cache', output / 'cache/clcache', output / 'tmp'
    for path in (cache, objects, temporary):
        path.mkdir(parents=True, exist_ok=True)
    return dict(os.environ, PreferredToolArchitecture='x64', NUITKA_CACHE_DIR=str(cache),
                CLCACHE_DIR=str(objects), TEMP=str(temporary), TMP=str(temporary))


def build_command(output_dir: Path, *, source_root=ROOT):
    output = Path(output_dir).resolve()
    source_root = Path(source_root).resolve()
    return [sys.executable, '-m', 'nuitka', '--onefile', '--windows-console-mode=disable',
        '--enable-plugin=pyqt6', '--msvc=latest', '--jobs=2',
        f'--windows-icon-from-ico={ROOT / "assets/icon.ico"}',
        '--windows-company-name=Para Team', '--windows-product-name=Para Calculator',
        f'--windows-file-version={VERSION}.0', f'--windows-product-version={VERSION}.0',
        '--windows-file-description=Para Calculator Open Source',
        '--noinclude-custom-mode=scipy:bytecode',
        '--nofollow-import-to=matplotlib,pytest,core.minimap_pose,core.minimap_pose_monitor,ui.trajectory_editor',
        f'--include-data-dir={source_root / "assets"}=assets',
        f'--output-dir={output}', '--output-filename=ParaCalculator.exe',
        f'--report={output / "compilation-report.xml"}', '--assume-yes-for-downloads', str(source_root / 'main.py')]


def build(output_dir=DEFAULT_OUTPUT):
    from scripts.verify_protected_sources import verify
    changed = verify(ROOT)
    if changed:
        raise RuntimeError('Protected mathematical sources changed: ' + ', '.join(changed))
    output = check_output(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    env = build_environment(output)
    subprocess.run(build_command(output, source_root=ROOT), cwd=ROOT, env=env, check=True)
    exe = output / 'ParaCalculator.exe'
    source = [ROOT / 'main.py', *sorted((ROOT / 'core').rglob('*.py')), *sorted((ROOT / 'ui').rglob('*.py'))]
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    packages = ['PyQt6', 'PyQt6-Qt6', 'numpy', 'scipy', 'pywin32', 'Nuitka']
    manifest = {
        'version': VERSION,
        'exe': exe.name,
        'sha256': hashlib.sha256(exe.read_bytes()).hexdigest(),
        'bytes': exe.stat().st_size,
        'source_commit': commit,
        'source_dirty': bool(dirty),
        'python': platform.python_version(),
        'platform': platform.platform(),
        'dependencies': {name: importlib.metadata.version(name) for name in packages},
        'compiler': 'MSVC x64 (details in compilation-report.xml)',
        'source_sha256': {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in source},
        'command': build_command(output, source_root=ROOT),
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'Candidate: {exe}\nSHA256: {manifest["sha256"]}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.dry_run:
        print(json.dumps(build_command(args.output_dir), indent=2))
    else:
        build(args.output_dir)

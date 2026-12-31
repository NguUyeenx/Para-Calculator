"""Explicit application paths for AppData and portable data directories."""
import os
from pathlib import Path
import shutil

USER_DATA_FILES = ('settings.json', 'profiles.json', 'survey.json',
                   'config.json', 'maps.json', 'trajectories.json')


def resolve_data_dir(exe_dir: Path, root: Path, appdata: Path | None = None) -> Path:
    exe_dir, root = Path(exe_dir), Path(root)
    local = exe_dir/'data'
    if (exe_dir/'.portable').exists() or (local/'.portable').exists():
        local.mkdir(parents=True, exist_ok=True)
        return local
    roaming = Path(appdata) if appdata is not None else Path(os.environ.get('APPDATA', str(Path.home())))
    target = roaming/'ParaCalculator/data'
    target.mkdir(parents=True, exist_ok=True)
    if not (target/'settings.json').exists():
        for source in (local, root/'data'):
            if source.resolve() == target.resolve() or not (source/'settings.json').is_file():
                continue
            for name in USER_DATA_FILES:
                src, dst = source/name, target/name
                if src.is_file() and not dst.exists():
                    shutil.copy2(src, dst)
            break
    return target

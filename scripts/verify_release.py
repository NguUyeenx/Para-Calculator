"""Verify an EXE candidate in isolated data roots, including process-local DPI."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import time


def verify_manifest(path):
    path = Path(path).resolve()
    manifest = json.loads(path.read_text(encoding='utf-8'))
    exe = (path.parent/manifest['exe']).resolve()
    if exe.parent != path.parent:
        return ['executable path escapes release directory']
    if not exe.is_file() or hashlib.sha256(exe.read_bytes()).hexdigest() != manifest['sha256']:
        return ['executable checksum mismatch']
    return []


def verify_release(path):
    path = Path(path).resolve()
    errors = verify_manifest(path)
    if errors:
        raise RuntimeError('; '.join(errors))
    manifest = json.loads(path.read_text(encoding='utf-8'))
    exe = path.parent/manifest['exe']
    root = path.parent/'checks'/time.strftime('%Y%m%d-%H%M%S')
    reports = []
    for scale in ('1','1.5','2'):
        work = root/('dpi-'+scale)
        work.mkdir(parents=True)
        env = dict(os.environ, APPDATA=str(work/'roaming'), QT_SCALE_FACTOR=scale, QT_QPA_PLATFORM='windows')
        for command in ([str(exe),'--check-data','--data-dir',str(work/'data')],
                        [str(exe),'--data-dir',str(work/'data'),'--smoke-test','5','--screenshots',str(work/'screenshots')]):
            start = time.perf_counter()
            run = subprocess.run(command, env=env, cwd=work, capture_output=True, text=True, timeout=90)
            reports.append({'scale':scale,'command':command[1:],'exit_code':run.returncode,
                            'elapsed_seconds':time.perf_counter()-start, 'stderr':run.stderr[-3000:],
                            'stdout':run.stdout[-3000:]})
            (root/'verification.json').write_text(json.dumps(reports,indent=2)+'\n',encoding='utf-8')
            if run.returncode:
                raise RuntimeError(f'Candidate check failed: {reports[-1]}')
        for image in ('survey','alignment','spike','appearance','overlay'):
            if not (work/'screenshots'/f'{image}.png').is_file():
                raise RuntimeError(f'Missing {scale} preview: {image}')
    portable = root/'portable'
    portable.mkdir()
    portable_exe = portable/exe.name
    shutil.copy2(exe, portable_exe)
    (portable/'.portable').touch()
    env = dict(os.environ, APPDATA=str(portable/'roaming'))
    run = subprocess.run([str(portable_exe),'--check-data'], cwd=portable, env=env,
                         capture_output=True, text=True, timeout=60)
    if run.returncode or not (portable/'data/settings.json').is_file() or (portable/'roaming/ParaCalculator/data').exists():
        raise RuntimeError('Portable candidate did not use its own data root')
    reports.append({'portable':True,'exit_code':run.returncode,'data_root':'portable/data'})
    (root/'verification.json').write_text(json.dumps(reports, indent=2)+'\n', encoding='utf-8')
    print(root)
    return root


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    verify_release(args.manifest)

"""Verify the immutable mathematical sources against the captured baseline."""
import hashlib
import json
from pathlib import Path


def verify(root: Path) -> list[str]:
    baseline = json.loads((root/'tests/fixtures/prediction-baseline.json').read_text(encoding='utf-8'))
    return [name for name, digest in baseline['protected_sha256'].items()
            if not (root/name).is_file() or hashlib.sha256((root/name).read_bytes()).hexdigest() != digest]


if __name__ == '__main__':
    changed = verify(Path(__file__).resolve().parents[1])
    print('Protected sources unchanged' if not changed else 'Changed: ' + ', '.join(changed))
    raise SystemExit(bool(changed))
